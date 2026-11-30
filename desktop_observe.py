"""Read-only local desktop observation. No input automation."""
from __future__ import annotations

import ctypes
import os
from datetime import datetime
from pathlib import Path


def open_windows() -> list[str]:
    """Return titles of visible top-level windows on Windows."""
    if os.name != "nt":
        raise RuntimeError("Esta função só está disponível no Windows.")
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [callback_type, wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    titles: list[str] = []

    def callback(hwnd, _lparam):
        if user32.IsWindowVisible(hwnd):
            size = user32.GetWindowTextLengthW(hwnd)
            if 0 < size < 1024:
                buffer = ctypes.create_unicode_buffer(size + 1)
                user32.GetWindowTextW(hwnd, buffer, size + 1)
                title = buffer.value.strip()
                if title and title not in titles:
                    titles.append(title)
        return True

    if not user32.EnumWindows(callback_type(callback), 0):
        raise OSError("Não foi possível consultar as janelas.")
    return titles[:60]


def capture_desktop(workspace: Path) -> Path:
    """Save a screenshot locally. Pillow required; never sent to a model."""
    if os.name != "nt":
        raise RuntimeError("Capturas de ecrã disponíveis apenas no Windows.")
    try:
        from PIL import ImageGrab
    except ImportError as exc:
        raise RuntimeError("Para capturas de ecrã, executa: py -3 -m pip install pillow") from exc
    base = workspace.resolve(strict=True)
    folder = base / "capturas"
    folder.mkdir(exist_ok=True)
    if not folder.resolve().is_relative_to(base):
        raise ValueError("Pasta de capturas fora do projeto bloqueada.")
    filename = folder / f"ecra_{datetime.now():%Y%m%d_%H%M%S_%f}.png"
    screenshot = ImageGrab.grab(all_screens=True)
    screenshot.save(filename, format="PNG")
    return filename
