"""Event bus, log bus, bridge threading and the core/gui import boundary."""

import asyncio
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import bridge as bridgemod
from core.events import EventBus, LogLine, StatusChanged
from core.logbus import LogBus

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_event_bus_keeps_order_and_drains():
    bus = EventBus()
    bus.emit(StatusChanged(state="running"))
    bus.emit(StatusChanged(state="stopped"))
    events = bus.drain()
    assert [e.state for e in events] == ["running", "stopped"]
    assert bus.empty()


def test_event_bus_drain_limit():
    bus = EventBus()
    for i in range(5):
        bus.emit(StatusChanged(state=str(i)))
    assert len(bus.drain(limit=2)) == 2
    assert len(bus.drain()) == 3


def test_log_bus_levels_and_history():
    bus = EventBus()
    log = LogBus(bus)
    log.info("a")
    log.warning("b")
    log.error("c")
    log.log("d", "nonsense")
    assert [level for level, _ in log.history()] == ["INFO", "WARNING", "ERROR", "INFO"]
    lines = [e for e in bus.drain() if isinstance(e, LogLine)]
    assert [line.level for line in lines] == ["INFO", "WARNING", "ERROR", "INFO"]


def test_log_bus_ring_buffer_is_bounded():
    log = LogBus(EventBus(), capacity=3)
    for i in range(5):
        log.info(str(i))
    assert [text for _, text in log.history()] == ["2", "3", "4"]


class SlowController:
    started = threading.Event()
    stopped = threading.Event()

    def __init__(self, *args, **kwargs):
        self.running = False

    async def run(self):
        self.running = True
        SlowController.started.set()
        while self.running:
            await asyncio.sleep(0.01)
        SlowController.stopped.set()


def make_bridge(monkeypatch):
    monkeypatch.setattr(bridgemod, "BotController", SlowController)
    SlowController.started.clear()
    SlowController.stopped.clear()
    bus = EventBus()
    return bridgemod.BotBridge(bus, LogBus(bus), prompter=object(), config={})


def test_bridge_start_stop(monkeypatch):
    bridge = make_bridge(monkeypatch)
    assert bridge.start() is True
    assert SlowController.started.wait(2), "worker did not start"
    assert bridge.running is True
    assert bridge.stop(wait=True) is True
    assert SlowController.stopped.wait(2), "worker did not stop"
    assert bridge.running is False


def test_bridge_rejects_second_start(monkeypatch):
    bridge = make_bridge(monkeypatch)
    assert bridge.start() is True
    assert SlowController.started.wait(2)
    assert bridge.start() is False
    bridge.stop(wait=True)


def test_bridge_restart_after_stop(monkeypatch):
    bridge = make_bridge(monkeypatch)
    bridge.start()
    SlowController.started.wait(2)
    SlowController.started.clear()
    assert bridge.restart() is True
    assert SlowController.started.wait(2)
    bridge.stop(wait=True)


def test_apply_config_notes_pending_restart(monkeypatch):
    bridge = make_bridge(monkeypatch)
    bridge.start()
    SlowController.started.wait(2)
    bus = bridge.bus
    bridge.apply_config({"new": True})
    lines = [e for e in bus.drain() if isinstance(e, LogLine)]
    assert any("перезапуск" in line.text for line in lines)
    bridge.stop(wait=True)


def test_core_has_no_gui_imports():
    banned = ("tkinter", "customtkinter", "gui", "PIL")
    core_dir = os.path.join(REPO, "core")
    offenders = []
    for name in os.listdir(core_dir):
        if not name.endswith(".py"):
            continue
        with open(os.path.join(core_dir, name), encoding="utf-8") as handle:
            source = handle.read()
        for token in banned:
            if f"import {token}" in source or f"from {token}" in source:
                offenders.append((name, token))
    assert offenders == []


def test_bridge_shutdown_is_idempotent(monkeypatch):
    bridge = make_bridge(monkeypatch)
    bridge.start()
    SlowController.started.wait(2)
    bridge.shutdown()
    bridge.shutdown()
    assert bridge.running is False
    time.sleep(0.05)
