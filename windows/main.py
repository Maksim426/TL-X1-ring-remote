#!/usr/bin/env python3
"""Точка входа TL-X1 Ring Remote для Windows."""
from __future__ import annotations

import ctypes
import os
import signal
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C
import win_input as WI


def _show_win_info(title: str, message: str, error: bool = False):
    if not WI.IS_WINDOWS:
        print(f"{title}: {message}", file=sys.stderr if error else sys.stdout)
        return
    try:
        flags = 0x10 if error else 0x40  # MB_ICONERROR / MB_ICONINFORMATION
        ctypes.windll.user32.MessageBoxW(None, message, title, flags)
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


def _run_headless_daemon() -> int:
    """Запускает фоновый перехватчик TL-X1 без графического окна."""
    from service import WindowsRingService

    cfg, _ = C.load_config_safe()
    cfg["settings"]["intercept_enabled"] = True
    svc = WindowsRingService(cfg)
    stop_evt = WI.create_named_event(WI.STOP_DAEMON_EVENT)
    stop_flag = False

    def _on_sig(*_):
        nonlocal stop_flag
        stop_flag = True

    signal.signal(signal.SIGTERM, _on_sig)
    signal.signal(signal.SIGINT, _on_sig)

    try:
        last_mtime = os.stat(C.CONFIG_PATH).st_mtime_ns
    except OSError:
        last_mtime = None

    svc.start()
    try:
        while not stop_flag:
            if stop_evt is not None and WI.wait_named_event(stop_evt, timeout_ms=400):
                break
            elif stop_evt is None:
                time.sleep(0.4)
            try:
                cur_mtime = os.stat(C.CONFIG_PATH).st_mtime_ns
            except OSError:
                cur_mtime = None
            if cur_mtime is not None and cur_mtime != last_mtime:
                last_mtime = cur_mtime
                new_cfg, err = C.load_config_safe()
                if not err:
                    svc.update_config(new_cfg)
    finally:
        svc.stop()
        WI.close_handle(stop_evt)
    return 0


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    args = set(sys.argv[1:])
    if "--version" in args:
        print(f"TL-X1 Ring Remote Windows v{C.VERSION}")
        return 0
    if "--check" in args:
        cfg = C.load_config()
        devs = WI.detect_tlx1_devices()
        print(f"{C.APP_NAME} Windows v{C.VERSION}")
        print(f"Конфиг: {C.CONFIG_PATH} (режимов: {len(cfg['modes'])})")
        print(f"Платформа Windows: {WI.IS_WINDOWS}")
        print(f"Автозапуск (трей): {'включён' if WI.is_windows_autostart_enabled() else 'выключен'}")
        print(f"Обнаруженные TL-X1: {devs if devs else 'не подключён'}")
        return 0
    if "--stop-background" in args:
        stopped = WI.signal_named_event(WI.STOP_DAEMON_EVENT)
        print("Сигнал остановки отправлен" if stopped else "Фоновый демон не найден")
        return 0

    want_headless = "--daemon" in args or "--headless" in args
    start_minimized = "--tray" in args or "--background" in args

    _mutex, is_first = _acquire_single_instance_mutex()
    if not is_first:
        if start_minimized or want_headless:
            return 0
        if WI.signal_named_event(WI.SHOW_WINDOW_EVENT):
            return 0
        # Если в фоне был запущен headless-демон, просим его завершиться и открываем GUI+трей
        if WI.signal_named_event(WI.STOP_DAEMON_EVENT):
            for _ in range(15):
                WI.close_handle(_mutex)
                time.sleep(0.12)
                _mutex, is_first = _acquire_single_instance_mutex()
                if is_first:
                    break
        if not is_first:
            _show_win_info(
                C.APP_NAME,
                "Приложение «Пульт TL-X1» уже работает в фоне (проверьте значок в системном трее).",
            )
            return 0

    try:
        if want_headless:
            return _run_headless_daemon()

        from gui import RingWindowsApp

        app = RingWindowsApp(start_minimized=start_minimized)
        app.run()
        return 0
    except Exception as exc:
        tb = traceback.format_exc()
        log_path = _write_crash_log(tb)
        suffix = f"\n\nЛог сохранён: {log_path}" if log_path else ""
        _show_win_info(f"{C.APP_NAME} — ошибка запуска", f"{exc}{suffix}", error=True)
        return 1
    finally:
        WI.close_handle(_mutex)


if __name__ == "__main__":
    raise SystemExit(main())
