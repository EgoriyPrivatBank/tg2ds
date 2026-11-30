"""Telegram -> Discord forwarding core. No GUI imports allowed here."""

import asyncio
import json
import os
import time
import traceback

import aiohttp
from telethon import TelegramClient, events
from telethon.errors import FloodWaitError
from telethon.tl.types import MessageMediaDocument, MessageMediaPhoto

from .auth import AuthCancelled
from .config import mask_secret, safe_int
from .events import CurrentMedia, LastCheck, StatsUpdated, StatusChanged
from .paths import app_path, ensure_dir
from .statistics import Statistics

# Never block a single download on a Telegram rate limit for longer than this.
MAX_FLOOD_WAIT_SECONDS = 3600


class BotController:
    def __init__(self, config, bus, log, prompter):
        self.config = config
        self.bus = bus
        self.log = log
        self.prompter = prompter

        self.progress_file = app_path("progress.json")
        self.temp_folder = app_path("temp_media")
        self.session_path = app_path("session_name")
        ensure_dir(self.temp_folder)
        self.clean_temp_folder()

        self.processed_messages = self.load_progress()
        self.stats = Statistics()
        self.running = False
        self.client = None

    # ------------------------------------------------------------------ events
    def _status(self, state, detail=""):
        self.bus.emit(StatusChanged(state=state, detail=detail))

    def _stats(self):
        self.bus.emit(StatsUpdated(stats=self.stats.to_dict()))

    def _media(self, text):
        self.bus.emit(CurrentMedia(text=text))

    def _safe_error(self, error):
        telegram = self.config.get("telegram") or {}
        discord = self.config.get("discord") or {}
        return mask_secret(error, telegram.get("api_hash"), discord.get("webhook_url"))

    # ---------------------------------------------------------------- progress
    def clean_temp_folder(self):
        removed = 0
        try:
            names = [n for n in os.listdir(self.temp_folder)
                     if os.path.isfile(os.path.join(self.temp_folder, n))]
        except OSError as e:
            self.log.warning(f"Не удалось посмотреть temp_media: {e}")
            return 0
        for name in names:
            try:
                os.remove(os.path.join(self.temp_folder, name))
                removed += 1
            except OSError:
                pass
        if removed:
            self.log.warning(f"Удалено временных файлов с прошлого запуска: {removed}")
        return removed

    def load_progress(self):
        if not os.path.exists(self.progress_file):
            return set()
        try:
            with open(self.progress_file, encoding="utf-8-sig") as handle:
                data = json.load(handle)
        except json.JSONDecodeError:
            stamp = time.strftime("%Y%m%d_%H%M%S")
            bad = f"{self.progress_file}.corrupt.{stamp}"
            try:
                os.replace(self.progress_file, bad)
                self.log.error(f"progress.json повреждён, перемещён в {bad}")
            except OSError as e:
                self.log.error(f"Не удалось сохранить повреждённый progress.json: {e}")
            return set()
        except OSError as e:
            self.log.error(f"Не удалось прочитать progress.json: {e}")
            return set()
        if not isinstance(data, list):
            self.log.warning("progress.json неверного формата, начинаем с чистого")
            return set()
        return set(map(str, data))

    def save_progress(self):
        tmp = self.progress_file + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as handle:
                json.dump(list(self.processed_messages), handle, ensure_ascii=False)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp, self.progress_file)
        except OSError as e:
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except OSError:
                pass
            self.log.error(f"Не удалось сохранить прогресс: {e}")

    def _mark_processed(self, message_id):
        self.processed_messages.add(message_id)
        self.save_progress()

    # ------------------------------------------------------------------ helpers
    def _temp_snapshot(self):
        try:
            return set(os.listdir(self.temp_folder))
        except OSError:
            return set()

    def _remove_new_temp_files(self, before):
        for name in self._temp_snapshot() - before:
            try:
                os.remove(os.path.join(self.temp_folder, name))
            except OSError:
                pass

    @staticmethod
    def _message_media_size(message):
        try:
            if getattr(message.media, "document", None) is not None:
                return getattr(message.media.document, "size", None)
            if getattr(message.media, "photo", None) is not None:
                return max((getattr(s, "size", 0) for s in message.media.photo.sizes),
                           default=0)
        except Exception:
            pass
        return None

    @staticmethod
    def _read_file(path):
        with open(path, "rb") as handle:
            return handle.read()

    @staticmethod
    def _retry_after(response, body):
        seconds = safe_int(response.headers.get("Retry-After"))
        if seconds is None:
            try:
                seconds = safe_int(json.loads(body).get("retry_after"))
            except Exception:
                seconds = None
        return seconds if seconds and seconds > 0 else 5

    # ---------------------------------------------------------------- download
    async def download_media(self, message):
        settings = self.config["settings"]
        max_size = settings["max_file_size_mb"] * 1024 * 1024
        file_size = self._message_media_size(message)

        if file_size is not None and file_size > max_size:
            self.stats.total_skipped_size += 1
            self.log.warning(f"Пропущен файл больше лимита ({file_size / 1024 / 1024:.2f} MB)")
            self._stats()
            # status "size" keeps the message out of progress: raising the limit must retry it
            return None, "size"

        tries = settings["download_retries"]
        timeout = settings["download_timeout_seconds"]
        backoff = settings["retry_backoff_seconds"]
        attempt = 0
        waited = 0
        last_error = None

        while attempt < tries:
            attempt += 1
            before = self._temp_snapshot()
            try:
                file_path = await asyncio.wait_for(
                    message.download_media(self.temp_folder), timeout=timeout)
                if file_path and os.path.exists(file_path):
                    return file_path, "ok"
                raise RuntimeError("download returned no file")
            except FloodWaitError as e:
                wait = max(1, int(getattr(e, "seconds", 1) or 1))
                if waited + wait > MAX_FLOOD_WAIT_SECONDS:
                    last_error = e
                    self.log.error(f"FloodWait {wait} с слишком долгий, сообщение отложено")
                    break
                waited += wait
                attempt -= 1
                self.log.warning(f"Telegram FloodWait: ждём {wait} с")
                await asyncio.sleep(wait + 1)
                continue
            except asyncio.TimeoutError:
                self._remove_new_temp_files(before)
                last_error = f"timeout after {timeout}s"
                self.log.error(f"Таймаут скачивания (попытка {attempt}/{tries})")
            except Exception as e:
                self._remove_new_temp_files(before)
                last_error = e
                self.log.error(f"Ошибка скачивания (попытка {attempt}/{tries}): "
                               f"{self._safe_error(e)}")
            if attempt < tries:
                await asyncio.sleep(backoff * attempt)

        if last_error is not None:
            self.log.error(f"Скачивание не удалось: {self._safe_error(last_error)}")
        return None, "error"

    # -------------------------------------------------------------------- send
    async def send_to_discord(self, file_path):
        settings = self.config["settings"]
        webhook = self.config["discord"].get("webhook_url")
        if not webhook or not str(webhook).strip():
            self.log.error("Discord webhook_url не задан — отправка невозможна")
            return "config"

        tries = settings["send_retries"]
        timeout = aiohttp.ClientTimeout(total=settings["discord_timeout_seconds"])
        backoff = settings["retry_backoff_seconds"]
        data = await asyncio.to_thread(self._read_file, file_path)
        filename = os.path.basename(file_path)

        for attempt in range(1, tries + 1):
            pause = None
            try:
                form = aiohttp.FormData()
                form.add_field("file", data, filename=filename)
                async with aiohttp.ClientSession(timeout=timeout) as session, \
                        session.post(webhook, data=form) as resp:
                    body = await resp.text()
                    if resp.status in (200, 204):
                        return "ok"
                    if resp.status == 429:
                        pause = self._retry_after(resp, body)
                        self.log.warning(f"Discord ограничил частоту: ждём {pause} с")
                    else:
                        self.log.error(f"Discord вернул {resp.status}: {body[:300]}")
            except asyncio.TimeoutError:
                self.log.error(f"Таймаут отправки в Discord (попытка {attempt}/{tries})")
            except Exception as e:
                self.log.error(f"Ошибка отправки в Discord (попытка {attempt}/{tries}): "
                               f"{self._safe_error(e)}")
            if attempt < tries:
                await asyncio.sleep(pause or backoff * attempt)

        return "error"

    def delete_temp_file(self, file_path):
        try:
            if file_path and os.path.exists(file_path):
                os.remove(file_path)
                return True
        except OSError as e:
            self.log.warning(f"Не удалось удалить {file_path}: {e}")
        return False

    # ---------------------------------------------------------------- messages
    async def process_message(self, message):
        message_id = f"{getattr(message, 'chat_id', 'unknown')}_{getattr(message, 'id', 'unknown')}"
        if message_id in self.processed_messages:
            self.stats.total_skipped_duplicate += 1
            self._stats()
            return

        if not getattr(message, "media", None):
            return
        if not isinstance(message.media, (MessageMediaPhoto, MessageMediaDocument)):
            return
        if isinstance(message.media, MessageMediaDocument) and \
                getattr(message.media.document, "mime_type", ""):
            mime = message.media.document.mime_type
            if not mime.startswith(("image/", "video/", "application/octet-stream")):
                return

        self.stats.total_suitable += 1
        info = f"ID:{getattr(message, 'id', '?')}"
        try:
            if getattr(message.media, "document", None) is not None:
                size_mb = message.media.document.size / 1024 / 1024
                info += f" | {size_mb:.2f} MB"
        except Exception:
            pass
        self._media(info)
        self.log.info(f"Обрабатываю: {info}")
        self._stats()

        file_path, status = await self.download_media(message)
        if status == "size":
            return
        if not file_path:
            self.stats.total_skipped_error += 1
            self._stats()
            if self.config["settings"]["mark_failed_as_processed"]:
                self._mark_processed(message_id)
            self.log.warning(f"Пропущено (ошибка скачивания): {message_id}")
            return

        result = await self.send_to_discord(file_path)
        self.delete_temp_file(file_path)

        if result == "ok":
            self.stats.total_sent += 1
            self._mark_processed(message_id)
            self._stats()
            self.log.info(f"Отправлено: {os.path.basename(file_path)}")
            return

        if result == "config":
            self.log.error("Проверь discord.webhook_url в настройках")
            return

        self.stats.total_skipped_error += 1
        self._stats()
        self.log.error(f"Не удалось отправить: {os.path.basename(file_path)}")
        if self.config["settings"]["mark_failed_as_processed"]:
            self._mark_processed(message_id)
            self.log.warning(f"Пропущено (ошибка отправки): {message_id}")

    # -------------------------------------------------------------- auth/login
    async def _login(self, client):
        phone = await self.prompter.ask("phone", "Номер телефона в международном формате")

        async def ask_code():
            return await self.prompter.ask("code", "Код подтверждения из Telegram")

        async def ask_password():
            return await self.prompter.ask("password", "Пароль двухфакторной аутентификации")

        await client.start(phone=phone, code_callback=ask_code, password=ask_password)
        self.log.info("Вход выполнен, сессия сохранена рядом с приложением")

    # -------------------------------------------------------------------- loop
    async def scan_history(self, channel):
        count = 0
        while self.running:
            try:
                async for message in self.client.iter_messages(channel, limit=None, reverse=True):
                    if not self.running:
                        break
                    await self.process_message(message)
                    count += 1
                    if count % 10 == 0:
                        self.log.info(f"Обработано сообщений: {count}")
                return count
            except FloodWaitError as e:
                wait = max(1, int(getattr(e, "seconds", 1) or 1))
                self.log.warning(f"Telegram FloodWait: ждём {wait} с и продолжаем сканирование")
                await asyncio.sleep(wait + 1)
        return count

    async def run(self):
        self.running = True
        self._status("connecting")
        try:
            self.client = TelegramClient(self.session_path,
                                         safe_int(self.config["telegram"]["api_id"]),
                                         self.config["telegram"]["api_hash"])
            await self._login(self.client)
            self.log.info("Подключено к Telegram")

            channel_url = self.config["telegram"].get("channel_url")
            channel = await self.client.get_entity(channel_url)
            title = getattr(channel, "title", channel_url)
            self.log.info(f"Канал найден: {title}")
            self._status("running", title)

            # Subscribe before scanning: posts published during a long scan must not be lost.
            @self.client.on(events.NewMessage(chats=channel))
            async def handler(event):
                if self.running:
                    await self.process_message(event.message)

            self.log.info("Сканирование истории...")
            count = await self.scan_history(channel)
            self.log.info(f"История обработана: {count} сообщений")

            self.log.info("Слежу за новыми сообщениями")
            interval = self.config["settings"]["check_interval_seconds"]
            waited = 0
            while self.running:
                await asyncio.sleep(1)
                waited += 1
                if waited >= interval:
                    self.bus.emit(LastCheck(timestamp=time.time()))
                    waited = 0
        except AuthCancelled as e:
            self.log.warning(f"Вход не выполнен: {e}")
            self._status("stopped")
        except Exception as e:
            self.log.error(f"Критическая ошибка: {self._safe_error(e)}")
            self._status("error", self._safe_error(e))
            print(traceback.format_exc(), flush=True)
        finally:
            self.running = False
            if self.client is not None:
                try:
                    await self.client.disconnect()
                except Exception:
                    pass
            self._status("stopped")
