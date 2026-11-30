"""Thread-safe event bus between core (worker thread) and GUI (Tk main thread)."""

import queue
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Event:
    pass


@dataclass
class StatusChanged(Event):
    state: str          # "stopped" | "running" | "error"
    detail: str = ""


@dataclass
class StatsUpdated(Event):
    stats: dict = field(default_factory=dict)


@dataclass
class LogLine(Event):
    level: str
    text: str


@dataclass
class CurrentMedia(Event):
    text: str


@dataclass
class LastCheck(Event):
    timestamp: float


@dataclass
class AuthRequest(Event):
    kind: str           # "phone" | "code" | "password"
    prompt: str
    future: Any         # concurrent.futures.Future resolved by the GUI


@dataclass
class Stopped(Event):
    reason: str = ""


class EventBus:
    def __init__(self) -> None:
        self._queue: queue.Queue[Event] = queue.Queue()

    def emit(self, event: Event) -> None:
        self._queue.put(event)

    def drain(self, limit: int = 500) -> list:
        events = []
        for _ in range(limit):
            try:
                events.append(self._queue.get_nowait())
            except queue.Empty:
                break
        return events

    def empty(self) -> bool:
        return self._queue.empty()
