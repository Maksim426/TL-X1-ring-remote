#!/usr/bin/env python3
"""Точка входа TL-X1 Ring Remote для Windows."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C
import win_input as WI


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

    from gui import RingWindowsApp

    app = RingWindowsApp(start_minimized="--tray" in sys.argv)
    app.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
