"""Owns the worker thread and the asyncio loop; the GUI only calls these methods."""

import asyncio
import threading

from .bot import BotController


class BotBridge:
    def __init__(self, bus, log, prompter, config):
        self.bus = bus
        self.log = log
        self.prompter = prompter
        self.config = config
        self._thread = None
        self._controller = None
        self._loop = None

    # ------------------------------------------------------------------ state
    @property
    def running(self):
        return self._thread is not None and self._thread.is_alive()

    def apply_config(self, config):
        """New settings are used by the next start; a running loop keeps its config."""
        self.config = config
        if self.running:
            self.log.warning("Настройки сохранены и применятся после перезапуска")

    # ------------------------------------------------------------------ control
    def start(self):
        if self.running:
            self.log.warning("Бот уже работает")
            return False
        self._controller = BotController(self.config, self.bus, self.log, self.prompter)
        self.log.info("Запуск бота...")

        def runner():
            loop = asyncio.new_event_loop()
            self._loop = loop
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(self._controller.run())
            except Exception as e:  # defensive: never kill the app from a worker thread
                print(f"[core] worker stopped: {e}", flush=True)
            finally:
                try:
                    loop.run_until_complete(loop.shutdown_asyncgens())
                except Exception:
                    pass
                loop.close()
                self._loop = None
                self._thread = None

        self._thread = threading.Thread(target=runner, daemon=True, name="tg2ds-bot")
        self._thread.start()
        return True

    def stop(self, wait=False, timeout=15):
        if self._controller is not None:
            self._controller.running = False
        if wait and self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=timeout)
        return not self.running

    def restart(self):
        self.stop(wait=True)
        if self.running:
            self.log.error("Предыдущий цикл не завершился, перезапуск отменён")
            return False
        return self.start()

    def shutdown(self):
        self.stop(wait=True, timeout=10)
