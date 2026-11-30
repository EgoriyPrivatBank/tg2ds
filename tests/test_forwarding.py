"""Forwarding core: retries, FloodWait, size filter, 429, progress, masking."""

import asyncio
import json
import os
import sys

from telethon.errors import FloodWaitError

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import bot as botmod
from core import config as cfgmod
from core.events import EventBus, LogLine, StatsUpdated
from core.logbus import LogBus

VALID = {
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
        with open(path, "wb") as handle:
            handle.write(b"data")
        return path


class NoPrompter:
    async def ask(self, kind, prompt):
        raise AssertionError("login must not happen in these tests")


def make_controller(tmp_path, monkeypatch, **settings):
    monkeypatch.setattr("core.paths.app_dir", lambda: str(tmp_path))
    monkeypatch.setattr(botmod, "MessageMediaPhoto", FakePhoto)
    monkeypatch.setattr(botmod, "MessageMediaDocument", FakeDocument)
    data = json.loads(json.dumps(VALID))
    data["settings"].update(settings)
    bus = EventBus()
    log = LogBus(bus)
    controller = botmod.BotController(cfgmod.normalize(data), bus, log, NoPrompter())
    return controller, bus, log


def no_sleep(monkeypatch):
    calls = []

    async def fake_sleep(seconds):
        calls.append(seconds)

    monkeypatch.setattr(botmod.asyncio, "sleep", fake_sleep)
    return calls


def drain(bus, kind):
    return [e for e in bus.drain() if isinstance(e, kind)]


def test_oversized_file_is_skipped_and_not_marked_processed(tmp_path, monkeypatch):
    controller, bus, log = make_controller(tmp_path, monkeypatch, max_file_size_mb=10)
    message = FakeMessage(media=FakeDocument(FakeDocData(size=20 * 1024 * 1024)))

    asyncio.run(controller.process_message(message))

    assert message.download_calls == 0
    assert controller.stats.total_skipped_size == 1
    assert controller.processed_messages == set()
    assert not os.path.exists(controller.progress_file)
    assert any("лимита" in text for _, text in log.history())
    assert drain(bus, StatsUpdated)


def test_error_is_counted_once_per_message(tmp_path, monkeypatch):
    controller, bus, log = make_controller(tmp_path, monkeypatch, download_retries=2)
    no_sleep(monkeypatch)

    def fail(call, folder):
        raise RuntimeError("network down")

    message = FakeMessage(media=FakeDocument(FakeDocData(size=1024)), download=fail)
    asyncio.run(controller.process_message(message))

    assert message.download_calls == 2
    assert controller.stats.total_skipped_error == 1


def test_no_backoff_after_last_attempt(tmp_path, monkeypatch):
    controller, _, _ = make_controller(tmp_path, monkeypatch, download_retries=3)
    sleeps = no_sleep(monkeypatch)

    def fail(call, folder):
        raise RuntimeError("boom")

    message = FakeMessage(media=FakeDocument(FakeDocData(size=1024)), download=fail)
    assert asyncio.run(controller.download_media(message)) == (None, "error")
    assert message.download_calls == 3
    assert sleeps == [1, 2]


def test_floodwait_is_waited_not_counted_as_attempt(tmp_path, monkeypatch):
    controller, _, _ = make_controller(tmp_path, monkeypatch, download_retries=2)
    sleeps = no_sleep(monkeypatch)

    def flaky(call, folder):
        if call == 1:
            raise FloodWaitError(request=None, capture=5)
        path = os.path.join(folder, "ok.jpg")
        with open(path, "wb") as handle:
            handle.write(b"data")
        return path

    message = FakeMessage(media=FakeDocument(FakeDocData(size=1024)), download=flaky)
    path, status = asyncio.run(controller.download_media(message))
    assert status == "ok"
    assert path.endswith("ok.jpg")
    assert sleeps == [6]
    assert controller.stats.total_skipped_error == 0


def test_floodwait_too_long_gives_up(tmp_path, monkeypatch):
    controller, _, _ = make_controller(tmp_path, monkeypatch)
    no_sleep(monkeypatch)

    def flood(call, folder):
        raise FloodWaitError(request=None, capture=botmod.MAX_FLOOD_WAIT_SECONDS + 10)

    message = FakeMessage(media=FakeDocument(FakeDocData(size=1024)), download=flood)
    assert asyncio.run(controller.download_media(message)) == (None, "error")
    assert message.download_calls == 1


def test_scan_history_resumes_after_floodwait(tmp_path, monkeypatch):
    controller, _, _ = make_controller(tmp_path, monkeypatch)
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
    assert asyncio.run(controller.scan_history(object())) == 1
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
    monkeypatch.setattr(botmod.aiohttp, "ClientSession", FakeSession)


def test_rate_limit_honours_retry_after(tmp_path, monkeypatch):
    controller, _, _ = make_controller(tmp_path, monkeypatch)
    sleeps = no_sleep(monkeypatch)
    use_fake_http(monkeypatch, [
        FakeResponse(429, '{"retry_after": 7}', {"Retry-After": "7"}),
        FakeResponse(204),
    ])
    file_path = tmp_path / "media.jpg"
    file_path.write_bytes(b"data")
    assert asyncio.run(controller.send_to_discord(str(file_path))) == "ok"
    assert sleeps == [7]
    assert FakeSession.posts == 2


def test_send_failure_returns_error_without_final_sleep(tmp_path, monkeypatch):
    controller, _, _ = make_controller(tmp_path, monkeypatch, send_retries=2)
    sleeps = no_sleep(monkeypatch)
    use_fake_http(monkeypatch, [FakeResponse(500, "server error")])
    file_path = tmp_path / "media.jpg"
    file_path.write_bytes(b"data")
    assert asyncio.run(controller.send_to_discord(str(file_path))) == "error"
    assert FakeSession.posts == 2
    assert sleeps == [1]


def test_missing_webhook_does_not_mark_message_processed(tmp_path, monkeypatch):
    controller, bus, log = make_controller(tmp_path, monkeypatch)
    controller.config["discord"]["webhook_url"] = ""
    file_path = tmp_path / "media.jpg"
    file_path.write_bytes(b"data")
    assert asyncio.run(controller.send_to_discord(str(file_path))) == "config"
    assert controller.processed_messages == set()
    assert any("webhook" in text for _, text in log.history())


def test_progress_is_saved_after_successful_send(tmp_path, monkeypatch):
    controller, _, _ = make_controller(tmp_path, monkeypatch)
    no_sleep(monkeypatch)
    use_fake_http(monkeypatch, [FakeResponse(204)])
    message = FakeMessage(mid=42, media=FakeDocument(FakeDocData(size=1024)))
    asyncio.run(controller.process_message(message))
    assert controller.stats.total_sent == 1
    with open(controller.progress_file, encoding="utf-8") as handle:
        saved = json.load(handle)
    assert "-100_42" in saved
    assert not os.listdir(controller.temp_folder)


def test_secret_is_masked_in_error_text(tmp_path, monkeypatch):
    controller, _, _ = make_controller(tmp_path, monkeypatch)
    webhook = controller.config["discord"]["webhook_url"]
    text = controller._safe_error(RuntimeError(f"cannot post to {webhook}"))
    assert "token" not in text
    assert "http****" in text


def test_retry_after_reads_json_body_when_header_missing(tmp_path, monkeypatch):
    controller, _, _ = make_controller(tmp_path, monkeypatch)
    assert controller._retry_after(FakeResponse(429, '{"retry_after": 3}'),
                                   '{"retry_after": 3}') == 3
    assert controller._retry_after(FakeResponse(429, ""), "") == 5


def test_temp_leftovers_are_cleaned_on_start(tmp_path, monkeypatch):
    temp = tmp_path / "temp_media"
    temp.mkdir()
    (temp / "left.jpg").write_bytes(b"x")
    controller, _, log = make_controller(tmp_path, monkeypatch)
    assert controller.clean_temp_folder() == 0  # already cleaned in __init__
    assert not (temp / "left.jpg").exists()


def test_log_lines_are_forwarded_to_bus(tmp_path, monkeypatch):
    controller, bus, _ = make_controller(tmp_path, monkeypatch, max_file_size_mb=1)
    message = FakeMessage(media=FakeDocument(FakeDocData(size=5 * 1024 * 1024)))
    asyncio.run(controller.process_message(message))
    lines = drain(bus, LogLine)
    assert lines and lines[-1].level == "WARNING"
