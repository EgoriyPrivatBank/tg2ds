"""Filesystem layout: user files live next to the application, resources in the bundle."""

import os
import sys


def app_dir() -> str:
    """Directory of the executable (frozen) or the project root (source)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def resource_path(name: str) -> str:
    """Read-only bundled resource (PyInstaller unpacks it into sys._MEIPASS)."""
    base = getattr(sys, "_MEIPASS", None) or app_dir()
    return os.path.join(base, name)


def app_path(name: str) -> str:
    return os.path.join(app_dir(), name)


def themes_dir() -> str:
    return app_path("themes")


def ensure_dir(path: str) -> None:
    if not os.path.exists(path):
        os.makedirs(path, exist_ok=True)
