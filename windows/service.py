"""service.py — фоновый диспетчер режимов и действий TL-X1 Ring Remote для Windows."""
from __future__ import annotations

from collections import deque
import os
import shlex
import subprocess
import threading
import time
import webbrowser

import config as C
import win_input as WI


REPEATABLE = {"volume_up", "volume_down", "brightness_up", "brightness_down", "scroll"}
REPEATABLE_KEYS = frozenset({
    "KEY_UP", "KEY_DOWN", "KEY_LEFT", "KEY_RIGHT",
    "KEY_PAGEUP", "KEY_PAGEDOWN", "KEY_BACKSPACE", "KEY_DELETE",
})
REPEAT_DELAY = 0.42
REPEAT_INTERVAL = 0.14
STUCK_KEY_TIMEOUT = 10.0
LEARN_TIMEOUT = 10.0


class WindowsRingService:
    def __init__(self, cfg: dict, on_state=None):
        self.cfg = C.normalize(cfg)
        self.on_state = on_state
        self.mode_index = self._mode_index_by_id(self.cfg["settings"].get("default_mode", ""))
        self.devices: list[str] = []
        self.last_event = ""
        self.recent_events: deque[str] = deque(maxlen=20)
        self.learn_callback = None
        self.learn_until = 0.0
        self._pressed: dict[str, dict] = {}
        self._lock = threading.Lock()
        self._running = False
        self._hook = WI.KeyboardHook(self._on_key_event)
        obs_cls = getattr(WI, "PointerBurstObserver", None)
        self._mouse_obs = obs_cls(self._on_burst_event) if obs_cls is not None else None
        self._timer_thread: threading.Thread | None = None
        self._scan_thread: threading.Thread | None = None

    @staticmethod
    def _is_repeatable(action: str) -> bool:
        head, _, rest = (action or "").partition(":")
        if head in REPEATABLE:
            return True
        return head == "key" and rest.strip().upper() in REPEATABLE_KEYS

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
            if not self.settings.get("intercept_enabled", True):
                self._pressed.clear()
            want_mouse = bool(self.settings.get("mouse_decode", False))
        if self._mouse_obs is not None and self._running:
            if want_mouse:
                self._mouse_obs.start()
            else:
                self._mouse_obs.stop()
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
        with self._lock:
            self.learn_callback = callback
            self.learn_until = time.monotonic() + LEARN_TIMEOUT
        self.last_event = "Нажмите кнопку на пульте TL-X1..."
        self._emit_state()

    def cancel_learn(self):
        with self._lock:
            self.learn_callback = None
            self.learn_until = 0.0
        self._emit_state()

    def start(self):
        if self._running:
            return
        self._running = True
        self._hook.start()
        if self._mouse_obs is not None and self.settings.get("mouse_decode", False):
            self._mouse_obs.start()
        self._timer_thread = threading.Thread(target=self._timer_loop, daemon=True)
        self._timer_thread.start()
        self._scan_thread = threading.Thread(target=self._scan_loop, daemon=True)
        self._scan_thread.start()
        self._emit_state()

    def stop(self):
        self._running = False
        self._hook.stop()
        if self._mouse_obs is not None:
            self._mouse_obs.stop()
        with self._lock:
            self._pressed.clear()
            self.learn_callback = None
            self.learn_until = 0.0
        if self._timer_thread:
            self._timer_thread.join(timeout=1.0)
        if self._scan_thread:
            self._scan_thread.join(timeout=1.0)

    def _emit_state(self):
        if self.on_state is not None:
            try:
                with self._lock:
                    m = self.current_mode()
                    state = {
                        "mode_id": m.get("id", ""),
                        "mode_name": m.get("name", ""),
                        "devices": list(self.devices),
                        "connected": bool(self.devices),
                        "last_event": self.last_event,
                        "recent_events": list(self.recent_events),
                        "learning": self.learn_callback is not None,
                        "error": getattr(self._hook, "error", ""),
                    }
                self.on_state(state)
            except Exception:
                pass

    def _scan_loop(self):
        while self._running:
            devs = WI.detect_tlx1_devices()
            if devs != self.devices:
                had_devs = bool(self.devices)
                self.devices = devs
                if had_devs and not devs:
                    with self._lock:
                        self._pressed.clear()
                    self.last_event = "Устройство TL-X1 отключено — состояние кнопок сброшено"
                self._emit_state()
            time.sleep(2.0)

    def _timer_loop(self):
        while self._running:
            now = time.monotonic()
            to_fire: list[str] = []
            notify_learn_expired = False
            with self._lock:
                if self.learn_callback is not None and self.learn_until and now >= self.learn_until:
                    self.learn_callback = None
                    self.learn_until = 0.0
                    self.last_event = "Время ожидания определения кнопки истекло"
                    notify_learn_expired = True
                hold_s = max(0.25, self.settings.get("hold_ms", 700) / 1000.0)
                mode_btn = self.settings.get("mode_button", "")
                for kname, st in list(self._pressed.items()):
                    if now - st["t0"] >= STUCK_KEY_TIMEOUT:
                        self._pressed.pop(kname, None)
                        continue
                    if kname == mode_btn:
                        if not st["hold_fired"] and now - st["t0"] >= hold_s:
                            st["hold_fired"] = True
                            to_fire.append("mode:next")
                    elif st.get("repeat_at") is not None and now >= st["repeat_at"]:
                        to_fire.append(st["action"])
                        st["repeat_at"] = now + REPEAT_INTERVAL
            if notify_learn_expired:
                self._emit_state()
            for act in to_fire:
                self.perform(act)
            time.sleep(0.04)

    def _on_key_event(self, kname: str, is_down: bool) -> bool:
        now = time.monotonic()
        with self._lock:
            if kname in getattr(C, "FORBIDDEN_MODE_BUTTONS", frozenset()):
                return False
            if self.learn_callback is not None and is_down:
                if self.learn_until and now >= self.learn_until:
                    self.learn_callback = None
                    self.learn_until = 0.0
                else:
                    cb = self.learn_callback
                    self.learn_callback = None
                    self.learn_until = 0.0
                    self.last_event = f"Определена кнопка: {kname}"

                    def _finish_learn():
                        try:
                            cb(kname)
                        finally:
                            self._emit_state()

                    threading.Thread(target=_finish_learn, daemon=True).start()
                    return True

            if not self.settings.get("intercept_enabled", True):
                return False

            mode_btn = self.settings.get("mode_button", "")
            mapped_keys = set(self.cfg["keymap"].values())
            if kname not in mapped_keys and kname != mode_btn:
                return False

            action = self.current_mode().get("buttons", {}).get(kname, "none")
            if kname != mode_btn and (not action or action == "none"):
                return False

            if is_down:
                if kname in self._pressed:
                    return True
                entry = {"t0": now, "hold_fired": False, "repeat_at": None, "action": action}
                if kname != mode_btn and self._is_repeatable(action):
                    entry["repeat_at"] = now + REPEAT_DELAY
                self._pressed[kname] = entry
                self.last_event = f"Кнопка {kname}"
                self.recent_events.append(f"{time.strftime('%H:%M:%S')} {self.last_event}")
                should_fire = kname != mode_btn
            else:
                st = self._pressed.pop(kname, None)
                should_fire = bool(st and kname == mode_btn and not st["hold_fired"] and action and action != "none")

        if is_down:
            self._emit_state()
        if should_fire:
            threading.Thread(target=self.perform, args=(action,), daemon=True).start()
        return True

    _BURST_FALLBACK_SLOT = {
        "TLX1_UP": "up",
        "TLX1_DOWN": "down",
        "TLX1_LEFT": "left",
        "TLX1_RIGHT": "right",
        "TLX1_CENTER": "center",
    }

    def _on_burst_event(self, kname: str, detail: str, duration: float):
        now = time.monotonic()
        with self._lock:
            if kname in getattr(C, "FORBIDDEN_MODE_BUTTONS", frozenset()):
                return
            if self.learn_callback is not None:
                if self.learn_until and now >= self.learn_until:
                    self.learn_callback = None
                    self.learn_until = 0.0
                else:
                    cb = self.learn_callback
                    self.learn_callback = None
                    self.learn_until = 0.0
                    self.last_event = f"Определена кнопка: {kname} ({detail})"
                    self.recent_events.append(f"{time.strftime('%H:%M:%S')} {self.last_event}")

                    def _finish_learn():
                        try:
                            cb(kname)
                        finally:
                            self._emit_state()

                    threading.Thread(target=_finish_learn, daemon=True).start()
                    return
            if not self.settings.get("intercept_enabled", True):
                return
            if not self.settings.get("mouse_decode", False):
                return
            mode_btn = self.settings.get("mode_button", "")
            mapped_keys = set(self.cfg["keymap"].values())
            mode_buttons = self.current_mode().get("buttons", {})
            eff_name = kname
            slot = self._BURST_FALLBACK_SLOT.get(kname)
            slot_key = (self.cfg["keymap"].get(slot) or C.DEFAULT_KEYMAP.get(slot, "")) if slot else ""
            explicit_act = mode_buttons.get(kname, "none")
            if explicit_act and explicit_act != "none":
                action = explicit_act
            elif slot_key:
                eff_name = slot_key
                action = mode_buttons.get(eff_name, "none")
            else:
                action = "none"
            if kname not in mapped_keys and kname != mode_btn and kname not in self._BURST_FALLBACK_SLOT:
                return
            hold_s = max(0.25, self.settings.get("hold_ms", 700) / 1000.0)
            self.last_event = f"Кнопка {kname} ({detail})"
            self.recent_events.append(f"{time.strftime('%H:%M:%S')} {self.last_event}")
            if (kname == mode_btn or eff_name == mode_btn or (slot_key and slot_key == mode_btn)) and duration >= hold_s:
                action = "mode:next"
        self._emit_state()
        if action and action != "none":
            threading.Thread(target=self.perform, args=(action,), daemon=True).start()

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
                keys = [k.strip() for k in rest.split("+") if k.strip()]
                unknown = [k for k in keys if not WI.is_known_key(k)]
                if unknown:
                    self.last_event = f"Неизвестная клавиша: {', '.join(unknown)}"
                    self._emit_state()
                WI.send_key_combo(keys)
            elif head == "text":
                WI.send_text(rest)
            elif head == "click":
                WI.send_click(rest or "left")
            elif head == "scroll":
                direction, _, amount = rest.partition(":")
                n = int(amount) if amount.isdigit() else 3
                WI.send_scroll(direction, max(1, min(50, n)), invert=bool(self.settings.get("scroll_invert", False)))
            elif head == "url":
                url = rest.strip()
                if url:
                    webbrowser.open(url if "://" in url else "https://" + url)
                else:
                    self.last_event = "Ошибка: пустой URL"
                    self._emit_state()
            elif head == "exec":
                if rest.strip():
                    subprocess.Popen(rest, shell=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                else:
                    self.last_event = "Ошибка: пустая команда exec"
                    self._emit_state()
            elif head == "app":
                target = rest.strip()
                if target:
                    unquoted = target.strip('"')
                    if os.path.exists(unquoted) and hasattr(os, "startfile"):
                        os.startfile(unquoted)  # type: ignore[attr-defined]
                    else:
                        argv = [p.strip('"') for p in shlex.split(target, posix=False)]
                        subprocess.Popen(argv, shell=False)
                else:
                    self.last_event = "Ошибка: пустой путь к приложению"
                    self._emit_state()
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
