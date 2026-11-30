"""Interactive Telegram login: callbacks resolved by the GUI (or stdin in console mode)."""

import asyncio
import concurrent.futures

from .events import AuthRequest


class AuthCancelled(Exception):
    """The user closed the login dialog or left the field empty."""


class AuthPrompter:
    """Asks the GUI for phone / code / password and waits for the answer."""

    def __init__(self, bus, timeout=300.0):
        self._bus = bus
        self._timeout = timeout

    async def ask(self, kind, prompt):
        future = concurrent.futures.Future()
        self._bus.emit(AuthRequest(kind=kind, prompt=prompt, future=future))
        try:
            value = await asyncio.wait_for(asyncio.wrap_future(future), self._timeout)
        except asyncio.TimeoutError as e:
            raise AuthCancelled("истекло время ожидания ввода") from e
        except asyncio.CancelledError as e:
            raise AuthCancelled("вход отменён") from e
        if value is None:
            raise AuthCancelled("вход отменён")
        value = str(value).strip()
        if not value:
            raise AuthCancelled("пустой ввод")
        return value


class StdinPrompter:
    """Console fallback for ``-nogui``."""

    async def ask(self, kind, prompt):
        try:
            value = await asyncio.to_thread(input, f"{prompt}: ")
        except (EOFError, KeyboardInterrupt) as e:
            raise AuthCancelled("вход отменён") from e
        value = (value or "").strip()
        if not value:
            raise AuthCancelled("пустой ввод")
        return value
