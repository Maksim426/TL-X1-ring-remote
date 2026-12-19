#!/usr/bin/env python3
"""Точка входа TL-X1 Ring Remote для Windows."""
from __future__ import annotations

import ctypes
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C
import win_input as WI


def _show_win_error(title: str, message: str):
    if not WI.IS_WINDOWS:
        print(f"{title}: {message}", file=sys.stderr)
        return
    try:
        ctypes.windll.user32.MessageBoxW(None, message, title, 0x10)  # MB_ICONERROR
    except Exception:
        pass


def _acquire_single_instance_mutex():
    if not WI.IS_WINDOWS:
        return None, True
    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        handle = kernel32.CreateMutexW(None, False, "Local\\TL-X1-RingRemote-SingleInstance")
        if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
            return handle, False
        return handle, True
    except Exception:
        return None, True


def _write_crash_log(text: str) -> Path | None:
    try:
        C.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        log_path = C.CONFIG_DIR / "crash.log"
        log_path.write_text(text, encoding="utf-8")
        return log_path
    except Exception:
        return None


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    if "--version" in sys.argv:
        print(f"TL-X1 Ring Remote Windows v{C.VERSION}")
        return 0
    if "--check" in sys.argv:
        cfg = C.load_config()
        devs = WI.detect_tlx1_devices()
        print(f"{C.APP_NAME} Windows v{C.VERSION}")
        print(f"Конфиг: {C.CONFIG_PATH} (режимов: {len(cfg['modes'])})")
        print(f"Платформа Windows: {WI.IS_WINDOWS}")
        print(f"Обнаруженные TL-X1: {devs if devs else 'не подключён'}")
        return 0

    _mutex, is_first = _acquire_single_instance_mutex()
    if not is_first:
        _show_win_error(
            C.APP_NAME,
            "Приложение «Пульт TL-X1» уже запущено (проверьте значок в системном трее).",
        )
        return 0

    try:
        from gui import RingWindowsApp

        app = RingWindowsApp(start_minimized="--tray" in sys.argv)
        app.run()
        return 0
    except Exception as exc:
        tb = traceback.format_exc()
        log_path = _write_crash_log(tb)
        suffix = f"\n\nЛог сохранён: {log_path}" if log_path else ""
        _show_win_error(f"{C.APP_NAME} — ошибка запуска", f"{exc}{suffix}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
