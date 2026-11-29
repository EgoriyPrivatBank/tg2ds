"""Tests for the forwarding loop: retries, FloodWait, size filter, 429, GUI queue.

Covers analysis items H1, H4, M2, M3, M4, M7, M8, M12, M13 without any network.
"""
import asyncio
import json
import os
import sys

from telethon.errors import FloodWaitError

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tg2ds

VALID_CONFIG = {
    "telegram": {
        "api_id": 123456,
        "api_hash": "0123456789abcdef0123456789abcdef",
        "channel_url": "https://t.me/+AbCdEf",
    },
    "discord": {"webhook_url": "https://discord.com/api/webhooks/1/token"},
    "settings": {
        "max_file_size_mb": 10,
        "check_interval_seconds": 1,
        "download_timeout_seconds": 1,
        "discord_timeout_seconds": 1,
        "download_retries": 2,
        "send_retries": 2,
        "retry_backoff_seconds": 1,
        "mark_failed_as_processed": True,
    },
}


class FakePhoto:
    def __init__(self, photo=None):
        self.photo = photo


class FakeDocument:
    def __init__(self, document=None):
        self.document = document


class FakeDocData:
    def __init__(self, size, mime_type="image/jpeg"):
        self.size = size
        self.mime_type = mime_type


class FakeMessage:
    def __init__(self, mid=1, chat_id=-100, media=None, download=None):
        self.id = mid
        self.chat_id = chat_id
        self.media = media
        self._download = download
        self.download_calls = 0

    async def download_media(self, folder):
        self.download_calls += 1
        if self._download is not None:
            return self._download(self.download_calls, folder)
        path = os.path.join(folder, f"file_{self.id}.jpg")
        with open(path, "wb") as f:
            f.write(b"data")
        return path


class FakeGUI:
    def __init__(self):
        self.logs = []
        self.stats = []
        self.statuses = []

    def log(self, message, level="info"):
        self.logs.append((level, message))

    def update_stats(self, stats):
        self.stats.append(dict(stats))

    def update_status(self, status, color_key="text_dim"):
        self.statuses.append(status)

    def update_current_media(self, text):
        pass

    def enable_controls(self, *a, **k):
        pass


def make_controller(tmp_path, monkeypatch, **settings):
    monkeypatch.setattr(tg2ds, "app_dir", lambda: str(tmp_path))
    monkeypatch.setattr(tg2ds, "MessageMediaPhoto", FakePhoto)
    monkeypatch.setattr(tg2ds, "MessageMediaDocument", FakeDocument)
    config = json.loads(json.dumps(VALID_CONFIG))
    config["settings"].update(settings)
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    controller = tg2ds.BotController(str(path))
    controller.set_gui(FakeGUI())
    return controller


def no_sleep(monkeypatch):
    calls = []

    async def fake_sleep(seconds):
        calls.append(seconds)

    monkeypatch.setattr(tg2ds.asyncio, "sleep", fake_sleep)
    return calls


def test_oversized_file_is_skipped_and_not_marked_processed(tmp_path, monkeypatch):
    controller = make_controller(tmp_path, monkeypatch, max_file_size_mb=10)
    media = FakeDocument(FakeDocData(size=20 * 1024 * 1024))
    message = FakeMessage(media=media)

    asyncio.run(controller.process_message(message))

    assert message.download_calls == 0
    assert controller.stats.total_skipped_size == 1
    assert controller.stats.total_skipped_error == 0
    assert controller.processed_messages == set()
    assert not os.path.exists(controller.progress_file)


def test_error_is_counted_once_per_message(tmp_path, monkeypatch):
    controller = make_controller(tmp_path, monkeypatch, download_retries=2)
    no_sleep(monkeypatch)

    def fail(call, folder):
        raise RuntimeError("network down")

    message = FakeMessage(media=FakeDocument(FakeDocData(size=1024)), download=fail)

    asyncio.run(controller.process_message(message))

    assert message.download_calls == 2
    assert controller.stats.total_skipped_error == 1


def test_no_backoff_after_last_attempt(tmp_path, monkeypatch):
    controller = make_controller(tmp_path, monkeypatch, download_retries=3)
    sleeps = no_sleep(monkeypatch)

    def fail(call, folder):
        raise RuntimeError("boom")

    message = FakeMessage(media=FakeDocument(FakeDocData(size=1024)), download=fail)
    result = asyncio.run(controller.download_media(message))

    assert result == (None, "error")
    assert message.download_calls == 3
    assert sleeps == [1, 2]


def test_floodwait_is_waited_not_counted_as_attempt(tmp_path, monkeypatch):
    controller = make_controller(tmp_path, monkeypatch, download_retries=2)
    sleeps = no_sleep(monkeypatch)

    def flaky(call, folder):
        if call == 1:
            raise FloodWaitError(request=None, capture=5)
        path = os.path.join(folder, "ok.jpg")
        with open(path, "wb") as f:
            f.write(b"data")
        return path

    message = FakeMessage(media=FakeDocument(FakeDocData(size=1024)), download=flaky)
    path, status = asyncio.run(controller.download_media(message))

    assert status == "ok"
    assert path.endswith("ok.jpg")
    assert sleeps == [6]
    assert controller.stats.total_skipped_error == 0


def test_floodwait_too_long_gives_up(tmp_path, monkeypatch):
    controller = make_controller(tmp_path, monkeypatch)
    no_sleep(monkeypatch)

    def flood(call, folder):
        raise FloodWaitError(request=None, capture=tg2ds.MAX_FLOOD_WAIT_SECONDS + 10)

    message = FakeMessage(media=FakeDocument(FakeDocData(size=1024)), download=flood)
    result = asyncio.run(controller.download_media(message))

    assert result == (None, "error")
    assert message.download_calls == 1


def test_scan_history_resumes_after_floodwait(tmp_path, monkeypatch):
    controller = make_controller(tmp_path, monkeypatch)
    no_sleep(monkeypatch)
    controller.running = True

    delays = {"n": 0}

    class FakeClient:
        def iter_messages(self, channel, limit=None, reverse=False):
            async def generator():
                if delays["n"] == 0:
                    delays["n"] += 1
                    raise FloodWaitError(request=None, capture=2)
                yield FakeMessage(mid=7, media=FakePhoto())

            return generator()

    controller.client = FakeClient()
    count = asyncio.run(controller.scan_history(object()))

    assert count == 1
    assert delays["n"] == 1


class FakeResponse:
    def __init__(self, status, body="", headers=None):
        self.status = status
        self._body = body
        self.headers = headers or {}

    async def text(self):
        return self._body

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


class FakeSession:
    responses = []
    posts = 0

    def __init__(self, *a, **k):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    def post(self, url, data=None):
        index = min(FakeSession.posts, len(FakeSession.responses) - 1)
        FakeSession.posts += 1
        return FakeSession.responses[index]


def use_fake_http(monkeypatch, responses):
    FakeSession.responses = responses
    FakeSession.posts = 0
    monkeypatch.setattr(tg2ds.aiohttp, "ClientSession", FakeSession)


def test_rate_limit_honours_retry_after(tmp_path, monkeypatch):
    controller = make_controller(tmp_path, monkeypatch)
    sleeps = no_sleep(monkeypatch)
    use_fake_http(monkeypatch, [
        FakeResponse(429, '{"retry_after": 7}', {"Retry-After": "7"}),
        FakeResponse(204),
    ])

    file_path = tmp_path / "media.jpg"
    file_path.write_bytes(b"data")
    result = asyncio.run(controller.send_to_discord(str(file_path)))

    assert result == "ok"
    assert sleeps == [7]
    assert FakeSession.posts == 2


def test_send_failure_returns_error_without_final_sleep(tmp_path, monkeypatch):
    controller = make_controller(tmp_path, monkeypatch, send_retries=2)
    sleeps = no_sleep(monkeypatch)
    use_fake_http(monkeypatch, [FakeResponse(500, "server error")])

    file_path = tmp_path / "media.jpg"
    file_path.write_bytes(b"data")
    result = asyncio.run(controller.send_to_discord(str(file_path)))

    assert result == "error"
    assert FakeSession.posts == 2
    assert sleeps == [1]


def test_missing_webhook_does_not_mark_message_processed(tmp_path, monkeypatch):
    controller = make_controller(tmp_path, monkeypatch)
    controller.config["discord"]["webhook_url"] = ""

    file_path = tmp_path / "media.jpg"
    file_path.write_bytes(b"data")
    result = asyncio.run(controller.send_to_discord(str(file_path)))

    assert result == "config"
    assert controller.processed_messages == set()


def test_progress_is_saved_after_successful_send(tmp_path, monkeypatch):
    controller = make_controller(tmp_path, monkeypatch)
    no_sleep(monkeypatch)
    use_fake_http(monkeypatch, [FakeResponse(204)])

    message = FakeMessage(mid=42, media=FakeDocument(FakeDocData(size=1024)))
    asyncio.run(controller.process_message(message))

    assert controller.stats.total_sent == 1
    with open(controller.progress_file, encoding="utf-8") as handle:
        saved = json.loads(handle.read())
    assert "-100_42" in saved
    assert not os.listdir(controller.temp_folder)


def test_secret_is_masked_in_error_text(tmp_path, monkeypatch):
    controller = make_controller(tmp_path, monkeypatch)
    webhook = controller.config["discord"]["webhook_url"]
    text = controller._safe_error(RuntimeError(f"cannot post to {webhook}"))

    assert "token" not in text
    assert "http****" in text


def test_retry_after_reads_json_body_when_header_missing():
    controller = object.__new__(tg2ds.BotController)
    assert controller._retry_after(FakeResponse(429, '{"retry_after": 3}'), '{"retry_after": 3}') == 3
    assert controller._retry_after(FakeResponse(429, ""), "") == 5


def test_gui_pump_applies_queued_updates():
    gui = object.__new__(tg2ds.MoonlightGUI)
    gui._queue = __import__("queue").Queue()
    applied = []

    class Root:
        def after(self, ms, callback):
            pass

    gui.root = Root()
    gui._apply_log = lambda message, level="info": applied.append(("log", message))
    gui._apply_stats = lambda stats: applied.append(("stats", stats["sent"]))

    gui.log("hello")
    gui.update_stats({"sent": 3})
    gui._pump()

    assert applied == [("log", "hello"), ("stats", 3)]
    assert gui._queue.empty()
