#!/usr/bin/env python3
"""
tg2ds.py — Telegram -> Discord media forwarder with GUI (Moonlight theme).
Requirements: telethon, aiohttp, pillow
pip install telethon aiohttp pillow
"""

import asyncio
import os
import json
import queue
import shutil
import sys
import time
import traceback
import threading
from datetime import datetime
from telethon import TelegramClient, events
from telethon.errors import FloodWaitError
from telethon.tl.types import MessageMediaPhoto, MessageMediaDocument
import aiohttp
import tkinter as tk
from tkinter import scrolledtext
import argparse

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
                            "(number, no quotes), got %r" % (telegram.get("api_id"),))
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
        self.load_theme()
        self.build_ui()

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
            with open(path, 'r', encoding='utf-8') as f:
                loaded = json.load(f)
            # overlay: accept missing keys
            for k, v in DEFAULT_THEME.items():
                if k in loaded:
                    self.colors[k] = loaded[k]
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

    # UI methods used by bot
    def update_status(self, status, color_key='text_dim'):
        col = self.colors.get(color_key, self.colors['text_dim'])
        try:
            self.status_label.config(text=status, fg=col)
        except Exception:
            pass

    def update_current_media(self, text):
        try:
            self.current_media_label.config(text=text)
        except Exception:
            pass

    def update_stats(self, stats_dict):
        for key, value in stats_dict.items():
            if key in self.stat_labels:
                try:
                    self.stat_labels[key].config(text=str(value))
                except Exception:
                    pass

    def log(self, message, level='info'):
        timestamp = datetime.now().strftime("%H:%M:%S")
        try:
            self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
            self.log_text.see(tk.END)
        except Exception:
            # fallback to console
            print(f"[{timestamp}] {message}")

    def enable_controls(self, start=True, stop=True, restart=True):
        try:
            self.btn_start.config(state=tk.NORMAL if start else tk.DISABLED)
            self.btn_stop.config(state=tk.NORMAL if stop else tk.DISABLED)
            self.btn_restart.config(state=tk.NORMAL if restart else tk.DISABLED)
        except Exception:
            pass

# --------------------
# Bot Controller
# --------------------
class BotController:
    def __init__(self, config_path=None):
        self.config_path = config_path or app_path('config.json')
        self.progress_file = app_path('progress.json')
        self.temp_folder = app_path('temp_media')
        self.session_path = app_path('session_name')
        ensure_dir(self.temp_folder)
        self.config = {}
        self.load_config()
        self.clean_temp_folder()
        self.processed_messages = self.load_progress()
        self.stats = Statistics()

        # Telethon client
        api_id = safe_int(self.config['telegram'].get('api_id'))
        api_hash = self.config['telegram'].get('api_hash')
        self.client = TelegramClient(self.session_path, api_id, api_hash)

        self.running = False
        self.loop = None
        self.thread = None
        self.gui = None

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
            with open(self.config_path, 'r', encoding='utf-8') as f:
                cfg = json.load(f)
        except (OSError, ValueError) as e:
            raise ConfigError([f"не удалось прочитать {self.config_path}: {e}"])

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
                with open(self.progress_file, 'r', encoding='utf-8') as f:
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

    # download with retries and timeout
    async def download_media(self, message):
        settings = self.config['settings']
        max_size = settings['max_file_size_mb'] * 1024 * 1024
        # determine size
        try:
            if hasattr(message.media, 'document') and message.media.document is not None:
                file_size = getattr(message.media.document, 'size', None)
            elif hasattr(message.media, 'photo') and message.media.photo is not None:
                file_size = max((getattr(s, 'size', 0) for s in message.media.photo.sizes), default=0)
            else:
                file_size = None
        except Exception:
            file_size = None

        if file_size is not None and max_size is not None and file_size > max_size:
            self.stats.total_skipped_size += 1
            self._log_local(f"Skipping large file ({file_size/1024/1024:.2f} MB)", 'warning')
            if self.gui:
                self.gui.update_stats(self.stats.to_dict())
            return None

        tries = settings.get('download_retries', 2)
        to = settings.get('download_timeout_seconds', 30)
        for attempt in range(1, tries + 1):
            try:
                coro = message.download_media(self.temp_folder)
                file_path = await asyncio.wait_for(coro, timeout=to)
                if file_path and os.path.exists(file_path):
                    return file_path
                else:
                    raise RuntimeError("download returned no file")
            except asyncio.TimeoutError:
                self.stats.total_skipped_error += 1
                self._log_local(f"Timeout downloading (attempt {attempt}/{tries})", 'error')
            except Exception as e:
                self.stats.total_skipped_error += 1
                self._log_local(f"Error downloading (attempt {attempt}/{tries}): {e}", 'error')
            # backoff
            await asyncio.sleep(settings.get('retry_backoff_seconds', 2) * attempt)

        return None

    async def send_to_discord(self, file_path):
        settings = self.config['settings']
        webhook = self.config['discord'].get('webhook_url')
        if not webhook:
            self._log_local("Discord webhook_url not configured", 'error')
            return False

        tries = settings.get('send_retries', 2)
        timeout = aiohttp.ClientTimeout(total=settings.get('discord_timeout_seconds', 30))
        for attempt in range(1, tries + 1):
            try:
                async with aiohttp.ClientSession(timeout=timeout) as session:
                    with open(file_path, 'rb') as f:
                        form = aiohttp.FormData()
                        form.add_field('file', f, filename=os.path.basename(file_path))
                        async with session.post(webhook, data=form) as resp:
                            text = await resp.text()
                            if resp.status in (200, 204):
                                return True
                            else:
                                self._log_local(f"Discord returned {resp.status}: {text[:300]}", 'error')
            except asyncio.TimeoutError:
                self._log_local(f"Timeout sending to Discord (attempt {attempt}/{tries})", 'error')
            except Exception as e:
                self._log_local(f"Error sending to Discord (attempt {attempt}/{tries}): {e}", 'error')
            await asyncio.sleep(settings.get('retry_backoff_seconds', 2) * attempt)

        return False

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
            if self.gui:
                self.gui.update_stats(self.stats.to_dict())
            return

        if not getattr(message, 'media', None):
            return

        if not isinstance(message.media, (MessageMediaPhoto, MessageMediaDocument)):
            # sometimes other media types exist; skip
            return

        # filter mime types for documents
        if isinstance(message.media, MessageMediaDocument) and getattr(message.media.document, 'mime_type', ''):
            mt = message.media.document.mime_type
            if not (mt.startswith('image/') or mt.startswith('video/') or mt.startswith('application/octet-stream')):
                return

        # stats
        self.stats.total_suitable += 1
        if self.gui:
            info = f"ID:{getattr(message, 'id', '?')}"
            try:
                if hasattr(message.media, 'document') and message.media.document:
                    size_mb = message.media.document.size / 1024 / 1024
                    info += f" | {size_mb:.2f}MB"
            except Exception:
                pass
            self.gui.update_current_media(info)
            self.gui.log(f"📥 Processing: {info}", 'info')
            self.gui.update_stats(self.stats.to_dict())

        file_path = await self.download_media(message)
        if not file_path:
            if self.config['settings'].get('mark_failed_as_processed', True):
                self.processed_messages.add(message_id)
                self.save_progress()
                self._log_local(f"Skipped message {message_id} (download failed)", 'warning')
                if self.gui:
                    self.gui.log(f"⏭️ Skipped (download): {message_id}", 'warning')
            return

        sent = await self.send_to_discord(file_path)
        if sent:
            self.stats.total_sent += 1
            self.delete_temp_file(file_path)
            self.processed_messages.add(message_id)
            self.save_progress()
            self._log_local(f"Sent {os.path.basename(file_path)}", 'info')
            if self.gui:
                self.gui.log(f"✅ Sent: {os.path.basename(file_path)}", 'success')
                self.gui.update_stats(self.stats.to_dict())
        else:
            self.stats.total_skipped_error += 1
            self._log_local(f"Failed to send {file_path}", 'error')
            self.delete_temp_file(file_path)
            if self.config['settings'].get('mark_failed_as_processed', True):
                self.processed_messages.add(message_id)
                self.save_progress()
                if self.gui:
                    self.gui.log(f"⏭️ Skipped (send failed): {message_id}", 'warning')

    async def run_bot(self):
        try:
            await self.client.start()
            self._log_local("Connected to Telegram", 'success')
            if self.gui:
                self.gui.log("✅ Подключено к Telegram", 'success')
            channel_url = self.config['telegram'].get('channel_url')
            channel = await self.client.get_entity(channel_url)
            self._log_local(f"Channel: {getattr(channel, 'title', channel_url)}", 'info')
            if self.gui:
                self.gui.log(f"✅ Канал найден: {getattr(channel, 'title', channel_url)}", 'success')

            # process history
            if self.gui:
                self.gui.log("🔍 Scanning history...", 'info')
            count = 0
            async for message in self.client.iter_messages(channel, limit=None, reverse=True):
                if not self.running:
                    break
                await self.process_message(message)
                count += 1
                if count % 10 == 0 and self.gui:
                    self.gui.log(f"📊 Processed: {count}", 'info')
            if self.gui:
                self.gui.log(f"✅ History scanned: {count} messages", 'success')

            # new message handler
            @self.client.on(events.NewMessage(chats=channel))
            async def handler(event):
                if self.running:
                    if self.gui:
                        self.gui.log("📨 Новое сообщение!", 'info')
                    await self.process_message(event.message)

            if self.gui:
                self.gui.log("👀 Watching for new messages...", 'info')

            while self.running:
                await asyncio.sleep(self.config['settings'].get('check_interval_seconds', 60))

        except Exception as e:
            self._log_local(f"Critical error: {e}", 'error')
            if self.gui:
                self.gui.log(f"❌ Критическая ошибка: {e}", 'error')
                self.gui.update_status("❌ Ошибка", 'error')
                self.gui.enable_controls(start=True, stop=False, restart=True)
            traceback.print_exc()
        finally:
            try:
                await self.client.disconnect()
            except Exception:
                pass

    def start_bot(self):
        if self.running:
            return
        self.running = True
        if self.gui:
            self.gui.update_status("🟢 Работает", 'success')
            self.gui.enable_controls(start=False, stop=True, restart=False)
            self.gui.log("🚀 Запуск бота...", 'info')

        def run_loop():
            self.loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self.loop)
            self.loop.run_until_complete(self.run_bot())

        self.thread = threading.Thread(target=run_loop, daemon=True)
        self.thread.start()

    def stop_bot(self):
        if not self.running:
            return
        self.running = False
        if self.gui:
            self.gui.update_status("⚫ Остановлен", 'text_dim')
            self.gui.enable_controls(start=True, stop=False, restart=True)
            self.gui.log("⏸ Бот остановлен", 'warning')
            self.gui.update_current_media("—")

    def restart_bot(self):
        if self.gui:
            self.gui.log("🔄 Перезапуск...", 'info')
        self.stop_bot()
        if self.thread:
            self.thread.join(timeout=2)
        self.start_bot()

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
