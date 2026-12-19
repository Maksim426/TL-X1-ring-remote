"""service.py — фоновый диспетчер режимов и действий TL-X1 Ring Remote для Windows."""
from __future__ import annotations

import os
import shlex
import subprocess
import threading
import time
import webbrowser

import config as C
import win_input as WI


class WindowsRingService:
    def __init__(self, cfg: dict, on_state=None):
        self.cfg = C.normalize(cfg)
        self.on_state = on_state
        self.mode_index = self._mode_index_by_id(self.cfg["settings"].get("default_mode", ""))
        self.devices: list[str] = []
        self.last_event = ""
        self.learn_callback = None
        self._pressed: dict[str, dict] = {}
        self._lock = threading.Lock()
        self._running = False
        self._hook = WI.KeyboardHook(self._on_key_event)
        self._timer_thread: threading.Thread | None = None
        self._scan_thread: threading.Thread | None = None

    @property
    def settings(self) -> dict:
        return self.cfg["settings"]

    @property
    def modes(self) -> list[dict]:
        return self.cfg["modes"]

    def current_mode(self) -> dict:
        return self.modes[self.mode_index % len(self.modes)]

    def _mode_index_by_id(self, mid: str) -> int:
        for i, m in enumerate(self.modes):
            if m.get("id") == mid:
                return i
        return 0

    def update_config(self, cfg: dict):
        with self._lock:
            cur_id = self.current_mode().get("id", "")
            self.cfg = C.normalize(cfg)
            self.mode_index = self._mode_index_by_id(cur_id)
        self._emit_state()

    def set_mode_by_id(self, mid: str):
        with self._lock:
            self.mode_index = self._mode_index_by_id(mid)
            name = self.current_mode().get("name", "")
        self.last_event = f"Режим: {name}"
        self._emit_state()

    def step_mode(self, delta: int):
        with self._lock:
            self.mode_index = (self.mode_index + delta) % len(self.modes)
            name = self.current_mode().get("name", "")
        self.last_event = f"Режим: {name}"
        self._emit_state()

    def start_learn(self, callback):
        self.learn_callback = callback
        self.last_event = "Нажмите кнопку на пульте TL-X1..."
        self._emit_state()

    def cancel_learn(self):
        self.learn_callback = None
        self._emit_state()

    def start(self):
        if self._running:
            return
        self._running = True
        self._hook.start()
        self._timer_thread = threading.Thread(target=self._timer_loop, daemon=True)
        self._timer_thread.start()
        self._scan_thread = threading.Thread(target=self._scan_loop, daemon=True)
        self._scan_thread.start()
        self._emit_state()

    def stop(self):
        self._running = False
        self._hook.stop()
        if self._timer_thread:
            self._timer_thread.join(timeout=1.0)
        if self._scan_thread:
            self._scan_thread.join(timeout=1.0)

    def _emit_state(self):
        if self.on_state is not None:
            try:
                m = self.current_mode()
                self.on_state({
                    "mode_id": m.get("id", ""),
                    "mode_name": m.get("name", ""),
                    "devices": list(self.devices),
                    "connected": bool(self.devices),
                    "last_event": self.last_event,
                    "learning": self.learn_callback is not None,
                })
            except Exception:
                pass

    def _scan_loop(self):
        while self._running:
            devs = WI.detect_tlx1_devices()
            if devs != self.devices:
                self.devices = devs
                self._emit_state()
            time.sleep(2.0)

    def _timer_loop(self):
        while self._running:
            now = time.monotonic()
            hold_s = max(0.25, self.settings.get("hold_ms", 700) / 1000.0)
            mode_btn = self.settings.get("mode_button", "")
            to_fire = []
            with self._lock:
                for kname, st in list(self._pressed.items()):
                    if kname == mode_btn and not st["hold_fired"] and now - st["t0"] >= hold_s:
                        st["hold_fired"] = True
                        to_fire.append("mode:next")
            for act in to_fire:
                self.perform(act)
            time.sleep(0.04)

    def _on_key_event(self, kname: str, is_down: bool) -> bool:
        if not self.settings.get("intercept_enabled", True):
            return False

        if self.learn_callback is not None and is_down:
            cb = self.learn_callback
            self.learn_callback = None
            self.last_event = f"Определена кнопка: {kname}"
            self._emit_state()
            threading.Thread(target=cb, args=(kname,), daemon=True).start()
            return True

        mode_btn = self.settings.get("mode_button", "")
        mapped_keys = set(self.cfg["keymap"].values())
        if kname not in mapped_keys and kname != mode_btn:
            return False

        action = self.current_mode().get("buttons", {}).get(kname, "none")
        if kname != mode_btn and (not action or action == "none"):
            return False

        now = time.monotonic()
        if is_down:
            with self._lock:
                if kname in self._pressed:
                    return True
                self._pressed[kname] = {"t0": now, "hold_fired": False}
            self.last_event = f"Кнопка {kname}"
            self._emit_state()
            if kname != mode_btn:
                threading.Thread(target=self.perform, args=(action,), daemon=True).start()
            return True

        with self._lock:
            st = self._pressed.pop(kname, None)
        if st and kname == mode_btn and not st["hold_fired"] and action and action != "none":
            threading.Thread(target=self.perform, args=(action,), daemon=True).start()
        return True

    def perform(self, action: str):
        a = (action or "none").strip()
        if not a or a == "none":
            return
        head, _, rest = a.partition(":")
        try:
            if head == "volume_up":
                WI.send_key_combo(["KEY_VOLUMEUP"])
            elif head == "volume_down":
                WI.send_key_combo(["KEY_VOLUMEDOWN"])
            elif head == "volume_mute":
                WI.send_key_combo(["KEY_MUTE"])
            elif head == "media_play_pause":
                WI.send_key_combo(["KEY_PLAYPAUSE"])
            elif head == "media_next":
                WI.send_key_combo(["KEY_NEXTSONG"])
            elif head == "media_prev":
                WI.send_key_combo(["KEY_PREVIOUSSONG"])
            elif head == "media_stop":
                WI.send_key_combo(["KEY_STOPCD"])
            elif head == "brightness_up":
                self._set_brightness_delta(10)
            elif head == "brightness_down":
                self._set_brightness_delta(-10)
            elif head == "key":
                WI.send_key_combo(rest.split("+"))
            elif head == "text":
                WI.send_text(rest)
            elif head == "click":
                WI.send_click(rest or "left")
            elif head == "scroll":
                direction, _, amount = rest.partition(":")
                n = int(amount) if amount.isdigit() else 3
                WI.send_scroll(direction, n, invert=bool(self.settings.get("scroll_invert", False)))
            elif head == "url":
                url = rest.strip()
                if url:
                    webbrowser.open(url if "://" in url else "https://" + url)
            elif head == "exec":
                subprocess.Popen(rest, shell=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            elif head == "app":
                target = rest.strip()
                if target:
                    if os.path.exists(target) and hasattr(os, "startfile"):
                        os.startfile(target)  # type: ignore[attr-defined]
                    else:
                        subprocess.Popen(shlex.split(target, posix=False), shell=False)
            elif head == "workspace":
                if rest == "next":
                    WI.send_key_combo(["KEY_LEFTCTRL", "KEY_LEFTMETA", "KEY_RIGHT"])
                elif rest == "prev":
                    WI.send_key_combo(["KEY_LEFTCTRL", "KEY_LEFTMETA", "KEY_LEFT"])
            elif head == "window":
                mapping = {
                    "next": ["KEY_LEFTALT", "KEY_TAB"],
                    "prev": ["KEY_LEFTALT", "KEY_LEFTSHIFT", "KEY_TAB"],
                    "close": ["KEY_LEFTALT", "KEY_F4"],
                    "fullscreen": ["KEY_F11"],
                    "float": ["KEY_LEFTMETA", "KEY_UP"],
                }
                if rest in mapping:
                    WI.send_key_combo(mapping[rest])
            elif head == "drawer":
                sub, _, name = rest.partition(":")
                if sub == "toggle":
                    if name == "launcher":
                        WI.send_key_combo(["KEY_LEFTMETA"])
                    elif name == "dashboard":
                        WI.send_key_combo(["KEY_LEFTMETA", "KEY_TAB"])
                    elif name == "session":
                        WI.send_key_combo(["KEY_LEFTMETA", "KEY_L"])
            elif head == "mode":
                if rest == "next":
                    self.step_mode(1)
                elif rest == "prev":
                    self.step_mode(-1)
                elif rest.startswith("set:"):
                    self.set_mode_by_id(rest[4:])
        except Exception as e:
            self.last_event = f"Ошибка: {e}"
            self._emit_state()

    @staticmethod
    def _set_brightness_delta(delta: int):
        if not WI.IS_WINDOWS:
            return
        ps = (
            "$b=(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightness).CurrentBrightness; "
            f"$n=[Math]::Max(0,[Math]::Min(100,$b+({int(delta)}))); "
            "(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1,$n)"
        )
        subprocess.Popen(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
