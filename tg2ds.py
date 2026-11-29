#!/usr/bin/env python3
"""
tg2ds.py — Telegram -> Discord media forwarder with GUI (Moonlight theme).
Requirements: telethon, aiohttp, pillow
pip install telethon aiohttp pillow
"""

import argparse
import asyncio
import json
import os
import queue
import shutil
import sys
import threading
import time
import tkinter as tk
import traceback
from datetime import datetime
from tkinter import scrolledtext

import aiohttp
from telethon import TelegramClient, events
from telethon.errors import FloodWaitError
from telethon.tl.types import MessageMediaDocument, MessageMediaPhoto

__version__ = "1.0.0"

# --------------------
# Paths
# --------------------
# config.json, progress.json, session_name.session and temp_media live next to the
# application, not next to the current working directory. See design.md, decision 2.
def app_dir():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))

def resource_path(name):
    # PyInstaller unpacks read-only resources into sys._MEIPASS.
    base = getattr(sys, '_MEIPASS', None) or app_dir()
    return os.path.join(base, name)

def app_path(name):
    return os.path.join(app_dir(), name)

# --------------------
# Helpers
# --------------------
def safe_int(value, default=None):
    if isinstance(value, bool):
        return default
    try:
        return int(value)
    except Exception:
        return default

def ensure_dir(path):
    if not os.path.exists(path):
        os.makedirs(path, exist_ok=True)

def mask_secret(text, *secrets):
    """Replace secret substrings (webhook, api_hash) before text reaches a log."""
    text = str(text)
    for secret in secrets:
        if secret and len(str(secret)) > 6:
            text = text.replace(str(secret), str(secret)[:4] + "****")
    return text

class ConfigError(Exception):
    """Configuration problem that the user has to fix."""

    def __init__(self, problems):
        self.problems = problems
        super().__init__("; ".join(problems))

# --------------------
# Default files
# --------------------
DEFAULT_CONFIG = {
    "telegram": {
        "api_id": 0,
        "api_hash": "YOUR_API_HASH",
        "channel_url": "https://t.me/channel_name"
    },
    "discord": {
        "webhook_url": "YOUR_DISCORD_WEBHOOK_URL"
    },
    "settings": {
        "max_file_size_mb": 10,
        "check_interval_seconds": 60,
        "download_timeout_seconds": 30,
        "discord_timeout_seconds": 30,
        "download_retries": 2,
        "send_retries": 2,
        "retry_backoff_seconds": 2,
        "mark_failed_as_processed": True
    }
}

DEFAULT_THEME = {
    "bg": "#0f1020",
    "bg_secondary": "#17172b",
    "accent": "#1f1730",
    "highlight": "#f472b6",    # pink-purple highlight
    "text": "#e6e6f0",
    "text_dim": "#9aa0b2",
    "success": "#2dd4bf",
    "warning": "#f59e0b",
    "error": "#ef4444",
    "panel_radius": 10
}

# settings key -> (default, minimum). Missing or out-of-range values fall back to default.
SETTINGS_SPEC = {
    "max_file_size_mb": (10, 1),
    "check_interval_seconds": (60, 1),
    "download_timeout_seconds": (30, 1),
    "discord_timeout_seconds": (30, 1),
    "download_retries": (2, 1),
    "send_retries": (2, 1),
    "retry_backoff_seconds": (2, 0),
}

TRUE_STRINGS = ("1", "true", "yes", "on", "да")

# Never block a download on a single Telegram rate limit for longer than this.
MAX_FLOOD_WAIT_SECONDS = 3600

def coerce_bool(value, default=True):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        text = value.strip().lower()
        if text in TRUE_STRINGS:
            return True
        if text in ("0", "false", "no", "off", "нет"):
            return False
    return default

def normalize_settings(raw, warn):
    """Return settings with ints coerced; invalid values fall back with a warning."""
    settings = {}
    for key, (default, minimum) in SETTINGS_SPEC.items():
        number = safe_int(raw.get(key, default))
        if number is None or number < minimum:
            if key in raw:
                warn(f"settings.{key}={raw[key]!r} is not a valid number >= {minimum}, "
                     f"using {default}")
            number = default
        settings[key] = number
    settings["mark_failed_as_processed"] = coerce_bool(
        raw.get("mark_failed_as_processed", True))
    return settings

def validate_config(cfg):
    """Return a list of human-readable problems with the required config fields."""
    problems = []
    telegram = cfg.get("telegram")
    discord = cfg.get("discord")
    if not isinstance(telegram, dict):
        problems.append("missing section 'telegram'")
    if not isinstance(discord, dict):
        problems.append("missing section 'discord'")
    if isinstance(telegram, dict):
        api_id = safe_int(telegram.get("api_id"))
        if api_id is None or api_id <= 0:
            problems.append("telegram.api_id must be a positive integer "
                            f"(number, no quotes), got {telegram.get('api_id')!r}")
        api_hash = telegram.get("api_hash")
        if not isinstance(api_hash, str) or len(api_hash.strip()) < 8:
            problems.append("telegram.api_hash must be a non-empty string from my.telegram.org")
        channel = telegram.get("channel_url")
        if not isinstance(channel, str) or not channel.strip():
            problems.append("telegram.channel_url must be a channel username or link")
    if isinstance(discord, dict):
        webhook = discord.get("webhook_url")
        if not isinstance(webhook, str) or not webhook.strip().startswith("https://"):
            problems.append("discord.webhook_url must be a full https:// webhook URL")
    return problems

# --------------------
# Statistics
# --------------------
class Statistics:
    def __init__(self):
        self.total_sent = 0
        self.total_suitable = 0
        self.total_skipped_size = 0
        self.total_skipped_error = 0
        self.total_skipped_duplicate = 0

    def to_dict(self):
        return {
            'sent': self.total_sent,
            'suitable': self.total_suitable,
            'skipped_size': self.total_skipped_size,
            'skipped_error': self.total_skipped_error,
            'skipped_duplicate': self.total_skipped_duplicate
        }

# --------------------
# GUI (Moonlight)
# --------------------
class MoonlightGUI:
    def __init__(self, root, bot, theme_path=None):
        self.root = root
        self.bot = bot
        self.root.title("TG → Discord Media Forwarder — Moonlight")
        self.theme_path = theme_path or resource_path('moonlight_theme.json')
        self.colors = DEFAULT_THEME.copy()
        self._queue = queue.Queue()
        self.load_theme()
        self.build_ui()
        self._pump()

    def load_theme(self):
        path = self.theme_path
        if not os.path.exists(path):
            # frozen build: bundled theme is read-only in _MEIPASS, keep user copy beside the app
            path = app_path('moonlight_theme.json')
            self.theme_path = path
            if not os.path.exists(path):
                with open(path, 'w', encoding='utf-8') as f:
                    json.dump(self.colors, f, indent=2, ensure_ascii=False)
                return
        try:
            with open(path, encoding='utf-8-sig') as f:
                loaded = json.load(f)
            # overlay: accept missing keys
            for key in DEFAULT_THEME:
                if key in loaded:
                    self.colors[key] = loaded[key]
        except Exception as e:
            print("Failed to load theme, using defaults:", e)

    def build_ui(self):
        root = self.root
        c = self.colors
        root.configure(bg=c['bg'])
        root.geometry("960x720")
        root.resizable(False, False)

        header = tk.Frame(root, bg=c['bg_secondary'], height=80)
        header.pack(fill=tk.X, padx=12, pady=12)
        header.pack_propagate(False)
        title = tk.Label(header, text="📱 Telegram → Discord", font=("Segoe UI", 20, "bold"),
                         bg=c['bg_secondary'], fg=c['highlight'])
        title.pack(pady=16, padx=10, anchor='w')

        # status row
        status_frame = tk.Frame(root, bg=c['bg'])
        status_frame.pack(fill=tk.X, padx=12, pady=(0,6))
        self.status_label = tk.Label(status_frame, text="⚫ Остановлен", font=("Segoe UI", 11, "bold"),
                                     bg=c['bg'], fg=c['text_dim'])
        self.status_label.pack(side=tk.LEFT, padx=(8,0))

        # controls
        control_frame = tk.Frame(status_frame, bg=c['bg'])
        control_frame.pack(side=tk.RIGHT, padx=8)
        btn_style = {'font': ("Segoe UI", 10, "bold"), 'bd': 0, 'relief': tk.FLAT, 'cursor': 'hand2'}

        self.btn_start = tk.Button(control_frame, text="▶ Старт", bg=c['highlight'], fg='#111', width=12,
                                   command=self.bot.start_bot, **btn_style)
        self.btn_start.pack(side=tk.LEFT, padx=4)
        self.btn_stop = tk.Button(control_frame, text="⏸ Стоп", bg=c['error'], fg='#fff', width=12,
                                  command=self.bot.stop_bot, state=tk.DISABLED, **btn_style)
        self.btn_stop.pack(side=tk.LEFT, padx=4)
        self.btn_restart = tk.Button(control_frame, text="🔄 Перезапустить", bg=c['warning'], fg='#111', width=14,
                                     command=self.bot.restart_bot, **btn_style)
        self.btn_restart.pack(side=tk.LEFT, padx=4)

        # main content
        content = tk.Frame(root, bg=c['bg'])
        content.pack(fill=tk.BOTH, expand=True, padx=12, pady=8)

        left = tk.Frame(content, bg=c['bg'], width=640)
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        right = tk.Frame(content, bg=c['bg_secondary'], width=300)
        right.pack(side=tk.RIGHT, fill=tk.Y)

        # current media panel
        cur_panel = tk.Frame(left, bg=c['bg_secondary'], height=60)
        cur_panel.pack(fill=tk.X, padx=8, pady=(0,8))
        tk.Label(cur_panel, text="Текущее медиа:", bg=c['bg_secondary'], fg=c['text'], font=("Segoe UI", 10, "bold")).pack(anchor='w', padx=8, pady=(8,0))
        self.current_media_label = tk.Label(cur_panel, text="—", bg=c['bg_secondary'], fg=c['highlight'], anchor='w', justify='left', wraplength=600)
        self.current_media_label.pack(fill=tk.X, padx=8, pady=(2,8))

        # log panel
        log_label = tk.Label(left, text="📝 Лог событий", bg=c['bg'], fg=c['text'], font=("Segoe UI", 12, "bold"))
        log_label.pack(anchor='w', padx=8)
        self.log_text = scrolledtext.ScrolledText(left, height=24, bg=c['bg_secondary'], fg=c['text'],
                                                  insertbackground=c['highlight'], font=("Consolas", 10), relief=tk.FLAT)
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=8, pady=(4,8))

        # right stat panel
        tk.Label(right, text="📊 Статистика", bg=c['bg_secondary'], fg=c['text'], font=("Segoe UI", 12, "bold")).pack(anchor='nw', padx=10, pady=(8,6))
        stats_frame = tk.Frame(right, bg=c['bg_secondary'])
        stats_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

        self.stat_labels = {}
        items = [
            ('sent', '✅ Отправлено', c['success']),
            ('suitable', '📦 Пригодно', c['highlight']),
            ('skipped_duplicate', '🔄 Дубликаты', c['text_dim']),
            ('skipped_size', '⚠️ Большой размер', c['warning']),
            ('skipped_error', '❌ Ошибки', c['error']),
        ]
        for key, label_text, color in items:
            f = tk.Frame(stats_frame, bg=c['bg_secondary'])
            f.pack(fill=tk.X, padx=6, pady=6)
            tk.Label(f, text=label_text + ":", bg=c['bg_secondary'], fg=c['text_dim'], font=("Segoe UI", 9)).pack(side=tk.LEFT)
            lbl = tk.Label(f, text="0", bg=c['bg_secondary'], fg=color, font=("Segoe UI", 12, "bold"))
            lbl.pack(side=tk.RIGHT)
            self.stat_labels[key] = lbl

    # UI methods used by bot: they only enqueue. Tk widgets are touched in _pump,
    # which runs in the main thread, because tkinter is not thread-safe.
    def update_status(self, status, color_key='text_dim'):
        self._queue.put(('status', (status, color_key), {}))

    def update_current_media(self, text):
        self._queue.put(('current_media', (text,), {}))

    def update_stats(self, stats_dict):
        self._queue.put(('stats', (dict(stats_dict),), {}))

    def log(self, message, level='info'):
        self._queue.put(('log', (message, level), {}))

    def enable_controls(self, start=True, stop=True, restart=True):
        self._queue.put(('controls', (start, stop, restart), {}))

    def _pump(self):
        """Apply queued updates in the Tk main thread."""
        while True:
            try:
                kind, args, kwargs = self._queue.get_nowait()
            except queue.Empty:
                break
            handler = getattr(self, "_apply_" + kind, None)
            if handler is None:
                continue
            try:
                handler(*args, **kwargs)
            except Exception as e:
                print(f"[GUI] {kind} failed: {e}")
        try:
            self.root.after(100, self._pump)
        except tk.TclError:
            pass

    def _apply_status(self, status, color_key='text_dim'):
        col = self.colors.get(color_key, self.colors['text_dim'])
        self.status_label.config(text=status, fg=col)

    def _apply_current_media(self, text):
        self.current_media_label.config(text=text)

    def _apply_stats(self, stats_dict):
        for key, value in stats_dict.items():
            if key in self.stat_labels:
                self.stat_labels[key].config(text=str(value))

    def _apply_log(self, message, level='info'):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)

    def _apply_controls(self, start=True, stop=True, restart=True):
        self.btn_start.config(state=tk.NORMAL if start else tk.DISABLED)
        self.btn_stop.config(state=tk.NORMAL if stop else tk.DISABLED)
        self.btn_restart.config(state=tk.NORMAL if restart else tk.DISABLED)

# --------------------
# Bot Controller
# --------------------
class BotController:
    def __init__(self, config_path=None):
        self.gui = None
        self.running = False
        self.loop = None
        self.thread = None
        self.stats = Statistics()
        self.processed_messages = set()

        self.config_path = config_path or app_path('config.json')
        self.progress_file = app_path('progress.json')
        self.temp_folder = app_path('temp_media')
        self.session_path = app_path('session_name')
        ensure_dir(self.temp_folder)
        self.config = {}
        self.load_config()
        self.clean_temp_folder()
        self.processed_messages = self.load_progress()

        # Telethon client
        api_id = safe_int(self.config['telegram'].get('api_id'))
        api_hash = self.config['telegram'].get('api_hash')
        self.client = TelegramClient(self.session_path, api_id, api_hash)

    def set_gui(self, gui):
        self.gui = gui

    def load_config(self):
        """Load config.json: create a template when missing, raise ConfigError when invalid."""
        if not os.path.exists(self.config_path):
            example = resource_path('config.example.json')
            source = example if os.path.exists(example) else DEFAULT_CONFIG
            if example == source:
                shutil.copyfile(example, self.config_path)
            else:
                with open(self.config_path, 'w', encoding='utf-8') as f:
                    json.dump(DEFAULT_CONFIG, f, indent=2, ensure_ascii=False)
            print(f"Создан шаблон {self.config_path}. Заполни api_id, api_hash, "
                  f"channel_url и webhook_url, затем запусти снова.")
            raise SystemExit(0)

        try:
            with open(self.config_path, encoding='utf-8-sig') as f:
                cfg = json.load(f)
        except (OSError, ValueError) as e:
            raise ConfigError([f"не удалось прочитать {self.config_path}: {e}"]) from e

        if not isinstance(cfg, dict):
            raise ConfigError([f"{self.config_path}: ожидался JSON-объект верхнего уровня"])

        problems = validate_config(cfg)
        if problems:
            raise ConfigError(problems)

        cfg['telegram'] = dict(cfg['telegram'])
        cfg['telegram']['api_id'] = safe_int(cfg['telegram'].get('api_id'))
        cfg['settings'] = normalize_settings(cfg.get('settings') or {},
                                            lambda m: print(f"[WARNING] {m}"))
        self.config = cfg

    # robust progress load/save
    def clean_temp_folder(self):
        """Drop leftovers from a previous run (crashed download, killed process)."""
        removed = 0
        try:
            names = [n for n in os.listdir(self.temp_folder)
                     if os.path.isfile(os.path.join(self.temp_folder, n))]
        except OSError as e:
            self._log_local(f"Failed to inspect temp_media: {e}", 'warning')
            return 0
        for name in names:
            try:
                os.remove(os.path.join(self.temp_folder, name))
                removed += 1
            except OSError:
                pass
        if removed:
            self._log_local(f"Removed {removed} leftover temp file(s)", 'warning')
        return removed

    def load_progress(self):
        if os.path.exists(self.progress_file):
            try:
                with open(self.progress_file, encoding='utf-8-sig') as f:
                    data = json.load(f)
                if isinstance(data, list):
                    return set(data)
                else:
                    self._log_local("progress.json has wrong format, starting fresh", 'warning')
                    return set()
            except json.JSONDecodeError:
                try:
                    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                    bad = f"{self.progress_file}.corrupt.{ts}"
                    os.replace(self.progress_file, bad)
                    self._log_local(f"progress.json corrupted, moved to {bad}", 'error')
                except Exception as ex:
                    self._log_local(f"Failed to backup corrupted progress.json: {ex}", 'error')
                return set()
            except Exception as e:
                self._log_local(f"Error loading progress.json: {e}", 'error')
                return set()
        return set()

    def save_progress(self):
        tmp = self.progress_file + '.tmp'
        try:
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(list(self.processed_messages), f, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.progress_file)
        except Exception as e:
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except Exception:
                pass
            self._log_local(f"Failed to save progress: {e}", 'error')

    # small helper to log to gui or console
    def _log_local(self, msg, level='info'):
        if self.gui:
            try:
                self.gui.log(msg, level)
            except Exception:
                print(msg)
        else:
            print(f"[{level.upper()}] {msg}")

    def _notify_stats(self):
        if self.gui:
            self.gui.update_stats(self.stats.to_dict())

    def _safe_error(self, error):
        telegram = self.config.get('telegram') or {}
        discord = self.config.get('discord') or {}
        return mask_secret(error, telegram.get('api_hash'), discord.get('webhook_url'))

    def _mark_processed(self, message_id):
        self.processed_messages.add(message_id)
        self.save_progress()

    def _temp_snapshot(self):
        try:
            return set(os.listdir(self.temp_folder))
        except OSError:
            return set()

    def _remove_new_temp_files(self, before):
        """Delete files this attempt created (partial downloads left by a timeout)."""
        for name in self._temp_snapshot() - before:
            try:
                os.remove(os.path.join(self.temp_folder, name))
            except OSError:
                pass

    @staticmethod
    def _message_media_size(message):
        try:
            if getattr(message.media, 'document', None) is not None:
                return getattr(message.media.document, 'size', None)
            if getattr(message.media, 'photo', None) is not None:
                return max((getattr(s, 'size', 0) for s in message.media.photo.sizes),
                           default=0)
        except Exception:
            pass
        return None

    # download with retries, timeout and FloodWait handling
    async def download_media(self, message):
        settings = self.config['settings']
        max_size = settings['max_file_size_mb'] * 1024 * 1024
        file_size = self._message_media_size(message)

        if file_size is not None and file_size > max_size:
            self.stats.total_skipped_size += 1
            self._log_local(f"Skipping large file ({file_size/1024/1024:.2f} MB)", 'warning')
            self._notify_stats()
            # status 'size' keeps the message out of progress.json: raising the limit must retry it
            return None, 'size'

        tries = settings['download_retries']
        timeout = settings['download_timeout_seconds']
        backoff = settings['retry_backoff_seconds']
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
                    return file_path, 'ok'
                raise RuntimeError("download returned no file")
            except FloodWaitError as e:
                # Telegram rate limit: wait it out, it is not a failed attempt
                wait = max(1, int(getattr(e, 'seconds', 1) or 1))
                if waited + wait > MAX_FLOOD_WAIT_SECONDS:
                    last_error = e
                    self._log_local(f"FloodWait {wait}s is too long, giving up on this message",
                                    'error')
                    break
                waited += wait
                attempt -= 1
                self._log_local(f"Telegram FloodWait: waiting {wait}s", 'warning')
                await asyncio.sleep(wait + 1)
                continue
            except asyncio.TimeoutError:
                self._remove_new_temp_files(before)
                last_error = f"timeout after {timeout}s"
                self._log_local(f"Timeout downloading (attempt {attempt}/{tries})", 'error')
            except Exception as e:
                self._remove_new_temp_files(before)
                last_error = e
                self._log_local(f"Error downloading (attempt {attempt}/{tries}): "
                                f"{self._safe_error(e)}", 'error')
            if attempt < tries:
                await asyncio.sleep(backoff * attempt)

        if last_error is not None:
            self._log_local(f"Download failed, giving up: {self._safe_error(last_error)}",
                            'error')
        return None, 'error'

    @staticmethod
    def _read_file(path):
        with open(path, 'rb') as f:
            return f.read()

    @staticmethod
    def _retry_after(response, body):
        seconds = safe_int(response.headers.get('Retry-After'))
        if seconds is None:
            try:
                seconds = safe_int(json.loads(body).get('retry_after'))
            except Exception:
                seconds = None
        return seconds if seconds and seconds > 0 else 5

    async def send_to_discord(self, file_path):
        settings = self.config['settings']
        webhook = self.config['discord'].get('webhook_url')
        if not webhook or not str(webhook).strip():
            self._log_local("Discord webhook_url is not configured", 'error')
            return 'config'

        tries = settings['send_retries']
        timeout = aiohttp.ClientTimeout(total=settings['discord_timeout_seconds'])
        backoff = settings['retry_backoff_seconds']
        # max_file_size_mb caps the file, so reading it here is bounded and keeps the loop free
        data = await asyncio.to_thread(self._read_file, file_path)
        filename = os.path.basename(file_path)

        for attempt in range(1, tries + 1):
            pause = None
            try:
                form = aiohttp.FormData()
                form.add_field('file', data, filename=filename)
                async with aiohttp.ClientSession(timeout=timeout) as session, \
                        session.post(webhook, data=form) as resp:
                    body = await resp.text()
                    if resp.status in (200, 204):
                        return 'ok'
                    if resp.status == 429:
                        pause = self._retry_after(resp, body)
                        self._log_local(f"Discord rate limit: waiting {pause}s", 'warning')
                    else:
                        self._log_local(f"Discord returned {resp.status}: {body[:300]}",
                                        'error')
            except asyncio.TimeoutError:
                self._log_local(f"Timeout sending to Discord (attempt {attempt}/{tries})", 'error')
            except Exception as e:
                self._log_local(f"Error sending to Discord (attempt {attempt}/{tries}): "
                                f"{self._safe_error(e)}", 'error')
            if attempt < tries:
                await asyncio.sleep(pause or backoff * attempt)

        return 'error'

    def delete_temp_file(self, file_path):
        try:
            if file_path and os.path.exists(file_path):
                os.remove(file_path)
                return True
        except Exception as e:
            self._log_local(f"Failed to delete temp file {file_path}: {e}", 'warning')
        return False

    async def process_message(self, message):
        message_id = f"{getattr(message, 'chat_id', 'unknown')}_{getattr(message, 'id', 'unknown')}"
        if message_id in self.processed_messages:
            self.stats.total_skipped_duplicate += 1
            self._notify_stats()
            return

        if not getattr(message, 'media', None):
            return

        if not isinstance(message.media, (MessageMediaPhoto, MessageMediaDocument)):
            # sometimes other media types exist; skip
            return

        # filter mime types for documents
        if isinstance(message.media, MessageMediaDocument) and getattr(message.media.document, 'mime_type', ''):
            mt = message.media.document.mime_type
            if not mt.startswith(('image/', 'video/', 'application/octet-stream')):
                return

        # stats
        self.stats.total_suitable += 1
        info = f"ID:{getattr(message, 'id', '?')}"
        try:
            if hasattr(message.media, 'document') and message.media.document:
                size_mb = message.media.document.size / 1024 / 1024
                info += f" | {size_mb:.2f}MB"
        except Exception:
            pass
        if self.gui:
            self.gui.update_current_media(info)
        self._log_local(f"📥 Processing: {info}", 'info')
        self._notify_stats()

        file_path, status = await self.download_media(message)
        if status == 'size':
            # not a failure: the message stays out of progress and is retried after a limit raise
            return
        if not file_path:
            self.stats.total_skipped_error += 1
            self._notify_stats()
            if self.config['settings']['mark_failed_as_processed']:
                self._mark_processed(message_id)
            self._log_local(f"⏭️ Skipped (download failed): {message_id}", 'warning')
            return

        result = await self.send_to_discord(file_path)
        self.delete_temp_file(file_path)

        if result == 'ok':
            self.stats.total_sent += 1
            self._mark_processed(message_id)
            self._notify_stats()
            self._log_local(f"✅ Sent: {os.path.basename(file_path)}", 'success')
            return

        if result == 'config':
            # nothing can be delivered until the config is fixed, so keep the message retryable
            self._log_local("❌ Отправка невозможна: проверь discord.webhook_url в config.json",
                            'error')
            return

        self.stats.total_skipped_error += 1
        self._notify_stats()
        self._log_local(f"❌ Failed to send: {os.path.basename(file_path)}", 'error')
        if self.config['settings']['mark_failed_as_processed']:
            self._mark_processed(message_id)
            self._log_local(f"⏭️ Skipped (send failed): {message_id}", 'warning')

    async def scan_history(self, channel):
        """Walk channel history; on FloodWait wait and resume (already processed IDs are skipped)."""
        count = 0
        while self.running:
            try:
                async for message in self.client.iter_messages(channel, limit=None, reverse=True):
                    if not self.running:
                        break
                    await self.process_message(message)
                    count += 1
                    if count % 10 == 0:
                        self._log_local(f"📊 Обработано: {count}", 'info')
                return count
            except FloodWaitError as e:
                wait = max(1, int(getattr(e, 'seconds', 1) or 1))
                self._log_local(f"Telegram FloodWait: ждём {wait} с и продолжаем сканирование",
                                'warning')
                await asyncio.sleep(wait + 1)
        return count

    async def run_bot(self):
        try:
            await self.client.start()
            self._log_local("✅ Подключено к Telegram", 'success')

            channel_url = self.config['telegram'].get('channel_url')
            channel = await self.client.get_entity(channel_url)
            title = getattr(channel, 'title', channel_url)
            self._log_local(f"✅ Канал найден: {title}", 'success')

            # Subscribe before scanning: posts published during a long scan must not be lost.
            @self.client.on(events.NewMessage(chats=channel))
            async def handler(event):
                if self.running:
                    await self.process_message(event.message)

            self._log_local("🔍 Сканирование истории...", 'info')
            count = await self.scan_history(channel)
            self._log_local(f"✅ История обработана: {count} сообщений", 'success')

            self._log_local("👀 Ожидание новых сообщений...", 'info')
            interval = self.config['settings']['check_interval_seconds']
            waited = 0
            while self.running:
                await asyncio.sleep(1)
                waited += 1
                if waited >= interval:
                    self._log_local(f"👀 Слежу за каналом ({waited} с)", 'info')
                    waited = 0

        except Exception as e:
            self._log_local(f"❌ Критическая ошибка: {self._safe_error(e)}", 'error')
            if self.gui:
                self.gui.update_status("❌ Ошибка", 'error')
                self.gui.enable_controls(start=True, stop=False, restart=True)
            print(mask_secret(traceback.format_exc(),
                              (self.config.get('telegram') or {}).get('api_hash'),
                              (self.config.get('discord') or {}).get('webhook_url')),
                  file=sys.stderr)
        finally:
            try:
                await self.client.disconnect()
            except Exception:
                pass

    def start_bot(self):
        if self.thread and self.thread.is_alive():
            self._log_local("Бот уже работает, повторный запуск не требуется", 'warning')
            return False
        self.running = True
        if self.gui:
            self.gui.update_status("🟢 Работает", 'success')
            self.gui.enable_controls(start=False, stop=True, restart=False)
        self._log_local("🚀 Запуск бота...", 'info')

        def run_loop():
            loop = asyncio.new_event_loop()
            self.loop = loop
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(self.run_bot())
            finally:
                try:
                    loop.run_until_complete(loop.shutdown_asyncgens())
                except Exception:
                    pass
                loop.close()
                self.loop = None

        self.thread = threading.Thread(target=run_loop, daemon=True)
        self.thread.start()
        return True

    def stop_bot(self, wait=False, timeout=None):
        if not self.running and not (self.thread and self.thread.is_alive()):
            return
        self.running = False
        if self.gui:
            self.gui.update_status("⚫ Остановлен", 'text_dim')
            self.gui.enable_controls(start=True, stop=False, restart=True)
            self.gui.update_current_media("—")
        self._log_local("⏸ Бот остановлен", 'warning')
        if wait and self.thread and self.thread.is_alive():
            if timeout is None:
                timeout = self.config['settings']['check_interval_seconds'] + 5
            self.thread.join(timeout=timeout)

    def restart_bot(self):
        self._log_local("🔄 Перезапуск...", 'info')
        self.stop_bot(wait=True, timeout=15)
        if self.thread and self.thread.is_alive():
            # never start a second loop on top of a live one
            self._log_local("❌ Предыдущий цикл не завершился, перезапуск отменён", 'error')
            if self.gui:
                self.gui.update_status("❌ Ошибка остановки", 'error')
                self.gui.enable_controls(start=True, stop=False, restart=True)
            return False
        return self.start_bot()

# --------------------
# main
# --------------------
def main():
    parser = argparse.ArgumentParser(description="Telegram -> Discord media forwarder")
    parser.add_argument("-nogui", action="store_true", help="run without the GUI window")
    parser.add_argument("--config", default=None, help="path to config.json")
    parser.add_argument("--version", action="version", version=f"tg2ds {__version__}")
    args = parser.parse_args()

    try:
        bot = BotController(args.config)
    except ConfigError as e:
        print(f"Ошибка конфигурации ({args.config or app_path('config.json')}):",
              file=sys.stderr)
        for problem in e.problems:
            print(f"  - {problem}", file=sys.stderr)
        print("Исправь файл и запусти снова.", file=sys.stderr)
        return 2

    if args.nogui:
        class DummyGUI:
            def log(self, msg, level='info'):
                print(f"[LOG/{level}] {msg}")
            def update_status(self, *a, **k): pass
            def update_stats(self, *a, **k): pass
            def update_current_media(self, *a, **k): pass
            def enable_controls(self, *a, **k): pass

        bot.set_gui(DummyGUI())
        bot.start_bot()
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            bot.stop_bot()
            print("\nStopped by user")
        return 0

    root = tk.Tk()
    gui = MoonlightGUI(root, bot)
    bot.set_gui(gui)
    root.mainloop()
    return 0

if __name__ == '__main__':
    sys.exit(main())
