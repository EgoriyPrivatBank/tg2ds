"""Log ring buffer that forwards every line to the GUI event bus."""

from collections import deque

from .events import LogLine

LEVELS = ("INFO", "WARNING", "ERROR")


class LogBus:
    def __init__(self, bus, capacity: int = 2000):
        self._bus = bus
        self._lines: deque = deque(maxlen=capacity)

    def log(self, message, level: str = "INFO") -> None:
        level = str(level).upper()
        if level not in LEVELS:
            level = "INFO"
        text = str(message)
        self._lines.append((level, text))
        self._bus.emit(LogLine(level=level, text=text))

    def info(self, message):
        self.log(message, "INFO")

    def warning(self, message):
        self.log(message, "WARNING")

    def error(self, message):
        self.log(message, "ERROR")

    def history(self):
        return list(self._lines)
