"""Login plumbing: GUI prompter callbacks and BotController._login."""

import asyncio
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import bot as botmod
from core import config as cfgmod
from core.auth import AuthCancelled, AuthPrompter
from core.events import AuthRequest, EventBus
from core.logbus import LogBus

CONFIG = cfgmod.normalize({
    "telegram": {"api_id": 1, "api_hash": "0123456789abcdef",
                 "channel_url": "https://t.me/x"},
    "discord": {"webhook_url": "https://discord.com/api/webhooks/1/t"},
    "settings": {},
})


class FakeClient:
    def __init__(self):
        self.phone = None
        self.code = None
        self.password = None

    async def start(self, phone=None, code_callback=None, password=None):
        self.phone = phone
        self.code = await code_callback()
        self.password = await password()
        return self


async def answer(bus, value, timeout=2.0):
    """Wait for the next AuthRequest and resolve it like the dialog would."""
    deadline = asyncio.get_running_loop().time() + timeout
    while asyncio.get_running_loop().time() < deadline:
        for event in bus.drain():
            if isinstance(event, AuthRequest):
                event.future.set_result(value)
                return event.kind
        await asyncio.sleep(0.01)
    raise AssertionError("no AuthRequest was emitted")


def test_prompter_returns_dialog_value(tmp_path):
    bus = EventBus()
    prompter = AuthPrompter(bus, timeout=2)

    async def scenario():
        task = asyncio.create_task(prompter.ask("phone", "номер"))
        kind = await answer(bus, "+10000000000")
        return kind, await task

    kind, value = asyncio.run(scenario())
    assert kind == "phone"
    assert value == "+10000000000"


def test_prompter_cancel_raises(tmp_path):
    bus = EventBus()
    prompter = AuthPrompter(bus, timeout=2)

    async def scenario():
        task = asyncio.create_task(prompter.ask("code", "код"))
        await answer(bus, None)
        return await task

    with pytest.raises(AuthCancelled):
        asyncio.run(scenario())


def test_prompter_rejects_empty_answer():
    bus = EventBus()
    prompter = AuthPrompter(bus, timeout=2)

    async def scenario():
        task = asyncio.create_task(prompter.ask("code", "код"))
        await answer(bus, "   ")
        return await task

    with pytest.raises(AuthCancelled):
        asyncio.run(scenario())


def test_login_passes_callbacks_to_telethon(tmp_path, monkeypatch):
    monkeypatch.setattr("core.paths.app_dir", lambda: str(tmp_path))
    monkeypatch.setattr(botmod, "MessageMediaPhoto", type("P", (), {}))
    monkeypatch.setattr(botmod, "MessageMediaDocument", type("D", (), {}))
    bus = EventBus()
    log = LogBus(bus)
    prompter = AuthPrompter(bus, timeout=2)
    controller = botmod.BotController(CONFIG, bus, log, prompter)
    client = FakeClient()

    async def scenario():
        task = asyncio.create_task(controller._login(client))
        await answer(bus, "+10000000000")
        await answer(bus, "12345")
        await answer(bus, "secret")
        await task

    asyncio.run(scenario())
    assert client.phone == "+10000000000"
    assert client.code == "12345"
    assert client.password == "secret"
    assert any("Вход выполнен" in text for _, text in log.history())
