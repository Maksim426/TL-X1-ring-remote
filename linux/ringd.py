#!/usr/bin/env python3
"""ringd — фоновый демон миниатюрного пульта-кольца TL-X1 для Linux.

Перехватывает HID-интерфейсы кольца TL-X1 (кнопки, сенсорную поверхность,
мышиный и клавиатурный интерфейсы), распознаёт нажатия/удержания/свайпы/тапы
и выполняет действия из конфига. Поддерживает Hyprland + Caelestia и
универсальный fallback для других окружений (GNOME/KDE/Sway/X11).
Вывод идёт через виртуальные устройства uinput: ring-remote-keyboard и
ring-remote-mouse (с HI_RES скроллом).
"""
from __future__ import annotations

import fcntl
import grp
import heapq
import json
import os
import pwd
import re
import select
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C

try:
    from evdev import InputDevice, UInput, ecodes
except ImportError:
    InputDevice = None
    UInput = None
    ecodes = None


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, file=sys.stderr, flush=True)


def key_name(code: int) -> str:
    n = ecodes.bytype[ecodes.EV_KEY].get(code)
    if isinstance(n, (list, tuple)):
        names = list(n)
        n = next((x for x in names if x in C.BUTTON_LABELS), None)
        if n is None:
            n = next(
                (x for x in names if x.startswith("KEY_") and x != "KEY_MIN_INTERESTING"),
                names[0] if names else None,
            )
    return n or f"KEY_{code}"


def key_code(name: str):
    c = ecodes.ecodes.get(name.strip().upper())
    return c if isinstance(c, int) else None


def _mouse_buttons():
    return frozenset({
        ecodes.BTN_LEFT,
        ecodes.BTN_RIGHT,
        ecodes.BTN_MIDDLE,
        ecodes.BTN_SIDE,
        ecodes.BTN_EXTRA,
    })


REPEATABLE = {"volume_up", "volume_down", "brightness_up", "brightness_down", "scroll"}
REPEATABLE_KEYS = frozenset({
    "KEY_UP",
    "KEY_DOWN",
    "KEY_LEFT",
    "KEY_RIGHT",
    "KEY_PAGEUP",
    "KEY_PAGEDOWN",
    "KEY_BACKSPACE",
    "KEY_DELETE",
})
REPEAT_DELAY = 0.42
REPEAT_INTERVAL = 0.14
REPEAT_KEY_INTERVAL = 0.08
DOUBLE_TAP_DELAY = 0.30
SWIPE_THRESHOLD = 70.0
TAP_MAX_MOVE = 40.0
TAP_MAX_DURATION = 0.40
HOLD_MAX_MOVE = 60.0
NO_BTN_TOUCH_TIMEOUT = 0.15
HI_RES_STEP = 120

_DESKTOP_FIELD_CODES = frozenset({
    "%f", "%F", "%u", "%U", "%d", "%D", "%n", "%N", "%c", "%k", "%v", "%m",
})
_SHELL_META_RE = re.compile(r"[|&;<>()$`]")
_TERMINAL_CANDIDATES = (
    "kitty", "foot", "alacritty", "wezterm", "gnome-terminal", "konsole", "xterm",
)


def run_diagnostics() -> int:
    """Проверяет окружение, права на uinput/input, конфиг и найденные устройства TL-X1."""
    print(f"{C.APP_NAME} v{C.VERSION} — диагностика")
    print("=" * 48)
    ok = True

    if ecodes is None:
        print("[ОШИБКА] Модуль python-evdev не установлен")
        return 1
    print("[OK] python-evdev доступен")

    uinput_path = Path("/dev/uinput")
    if uinput_path.exists():
        rw = os.access(uinput_path, os.R_OK | os.W_OK)
        print(f"[{'OK' if rw else 'ОШИБКА'}] /dev/uinput {'доступен на чтение/запись' if rw else 'нет прав (добавьте пользователя в группу input)'}")
        ok = ok and rw
    else:
        print("[ОШИБКА] /dev/uinput не найден (выполните: sudo modprobe uinput)")
        ok = False

    user = pwd.getpwuid(os.getuid()).pw_name
    try:
        input_grp = grp.getgrnam("input")
        in_group = user in input_grp.gr_mem or os.getegid() == input_grp.gr_gid
        print(f"[{'OK' if in_group else 'ВНИМАНИЕ'}] Пользователь '{user}' {'в группе input' if in_group else 'НЕ в группе input'}")
    except KeyError:
        print("[ВНИМАНИЕ] Группа 'input' не найдена")

    try:
        cfg = C.load_config()
        print(f"[OK] Конфиг: {C.CONFIG_PATH} (режимов: {len(cfg['modes'])})")
    except Exception as e:
        print(f"[ОШИБКА] Ошибка конфига {C.CONFIG_PATH}: {e}")
        ok = False

    found = []
    try:
        txt = Path("/proc/bus/input/devices").read_text(errors="ignore")
        prefix = re.escape(C.DEVICE_PREFIX)
        for block in txt.split("\n\n"):
            if C.DEVICE_PREFIX not in block:
                continue
            m = re.search(rf'N: Name="({prefix}[^"]*)"', block)
            h = re.search(r"H: Handlers=([^\n]+)", block)
            if m and h:
                found.append((m.group(1), h.group(1)))
    except OSError:
        pass
    if found:
        print(f"[OK] Найдены интерфейсы {C.DEVICE_PREFIX}:")
        for name, handlers in found:
            print(f"     - {name}: {handlers}")
    else:
        print(f"[ИНФО] Устройства {C.DEVICE_PREFIX} сейчас не подключены (нажмите кнопку на кольце)")

    print("\nВспомогательные утилиты:")
    for cmd in ("hyprctl", "qs", "wpctl", "pactl", "brightnessctl", "wtype", "ydotool", "xdotool", "notify-send", "xdg-open"):
        p = shutil.which(cmd)
        print(f"  - {cmd:<14} {'найдено (' + p + ')' if p else 'нет'}")

    return 0 if ok else 2


class RingDaemon:
    def __init__(self):
        self.cfg = C.load_config()
        self.cfg_mtime = self._config_mtime()
        self.force_reload = False
        self.running = True

        self.mouse_buttons = _mouse_buttons()
        self.abs_x_codes = (ecodes.ABS_X, ecodes.ABS_MT_POSITION_X)
        self.abs_y_codes = (ecodes.ABS_Y, ecodes.ABS_MT_POSITION_Y)
        self.abs_xy_codes = frozenset(self.abs_x_codes + self.abs_y_codes)

        self.uinput_kbd, self.uinput_mouse = self._make_uinputs()
        self.env = self._action_env()
        self.have_qs = shutil.which("qs") is not None
        self.have_hyprctl = shutil.which("hyprctl") is not None
        self.have_wpctl = shutil.which("wpctl") is not None
        self.have_pactl = shutil.which("pactl") is not None
        self.have_wtype = shutil.which("wtype") is not None
        self.have_ydotool = shutil.which("ydotool") is not None
        self.have_xdotool = shutil.which("xdotool") is not None

        self.devices = {}
        self.tracked = set()
        self.btn = {}

        self.touch = None
        self._pending_abs = {}
        self.touch_hold_fired = False
        self.touch_scrolled = False
        self.scroll_hires_x = 0.0
        self.scroll_hires_y = 0.0
        self.scroll_detent_x = 0
        self.scroll_detent_y = 0
        self._last_scroll_note = 0.0
        self.pending_tap = None

        self.pending_releases = []
        self._seq = 0

        self.warp_saved = None
        self.warp_due = 0.0

        self.mode_index = self._mode_index_by_id(self.settings.get("default_mode", ""))
        self.last_event = ""
        self.event_seq = 0
        self.learn_until = 0.0
        self.learned_key = ""
        self.learned_seq = 0
        self.last_scan = 0.0
        self.last_state_write = 0.0
        self.state_dirty = True

    @property
    def settings(self):
        return self.cfg["settings"]

    @property
    def modes(self):
        return self.cfg["modes"]

    def current_mode(self):
        return self.modes[self.mode_index % len(self.modes)]

    def _mode_index_by_id(self, mid: str) -> int:
        for i, m in enumerate(self.modes):
            if m.get("id") == mid:
                return i
        return 0

    def _config_mtime(self):
        try:
            return os.stat(C.CONFIG_PATH).st_mtime_ns
        except OSError:
            return None

    # ---------------------------------------------------------------- uinput
    def _make_uinputs(self):
        btn_codes = set(ecodes.BTN.keys())
        kbd_keys = [
            k for k in sorted(ecodes.KEY.keys())
            if 0 < k <= 0x2FF and k not in btn_codes and k not in self.mouse_buttons
        ]
        kbd = UInput(
            {ecodes.EV_KEY: kbd_keys},
            name="ring-remote-keyboard",
            vendor=0x1209,
            product=0x5252,
            version=0x0001,
            bustype=ecodes.BUS_USB,
            phys="ring-remote/keyboard",
        )
        mouse = UInput(
            {
                ecodes.EV_KEY: sorted(self.mouse_buttons),
                ecodes.EV_REL: [
                    ecodes.REL_X,
                    ecodes.REL_Y,
                    ecodes.REL_WHEEL,
                    ecodes.REL_HWHEEL,
                    ecodes.REL_WHEEL_HI_RES,
                    ecodes.REL_HWHEEL_HI_RES,
                ],
            },
            name="ring-remote-mouse",
            vendor=0x1209,
            product=0x5253,
            version=0x0001,
            bustype=ecodes.BUS_USB,
            phys="ring-remote/mouse",
            input_props=[ecodes.INPUT_PROP_POINTER],
        )
        kbd_path = getattr(getattr(kbd, "device", None), "path", "?")
        mouse_path = getattr(getattr(mouse, "device", None), "path", "?")
        log(f"созданы uinput: ring-remote-keyboard ({kbd_path}), ring-remote-mouse ({mouse_path})")
        return kbd, mouse

    def _uinput_for_code(self, code: int):
        return self.uinput_mouse if code in self.mouse_buttons else self.uinput_kbd

    def _action_env(self, refresh: bool = False):
        env = os.environ.copy()
        env.setdefault("XDG_RUNTIME_DIR", str(C.RUNTIME_DIR))
        if refresh or "HYPRLAND_INSTANCE_SIGNATURE" not in env:
            try:
                cands = sorted(
                    (C.RUNTIME_DIR / "hypr").glob("*"),
                    key=lambda p: p.stat().st_mtime,
                    reverse=True,
                )
                for p in cands:
                    if (p / ".socket.sock").exists() or (p / "hyprctl.sock").exists():
                        env["HYPRLAND_INSTANCE_SIGNATURE"] = p.name
                        break
            except OSError:
                pass
        if "WAYLAND_DISPLAY" not in env:
            try:
                for p in sorted(C.RUNTIME_DIR.glob("wayland-*")):
                    try:
                        if stat.S_ISSOCK(os.stat(p).st_mode):
                            env["WAYLAND_DISPLAY"] = p.name
                            break
                    except OSError:
                        continue
            except OSError:
                pass
        return env

    # -------------------------------------------------------------- scanning
    def _matches_prefix(self, name: str) -> bool:
        p = C.DEVICE_PREFIX
        return name == p or name.startswith((p + " ", p + "-", p + "_"))

    def _ring_role(self, dev):
        if not self._matches_prefix(dev.name):
            return None
        caps = dev.capabilities(absinfo=False)
        keys = caps.get(ecodes.EV_KEY, [])
        abs_codes = caps.get(ecodes.EV_ABS, [])
        rels = caps.get(ecodes.EV_REL, [])
        if any(c in self.abs_xy_codes for c in abs_codes):
            return "touch"
        if any(c in rels for c in (ecodes.REL_WHEEL, ecodes.REL_HWHEEL, ecodes.REL_X, ecodes.REL_Y)):
            return "mouse"
        if keys:
            return "keys"
        return "other"

    def _ring_event_paths(self):
        paths = []
        try:
            txt = Path("/proc/bus/input/devices").read_text(errors="ignore")
        except OSError:
            return paths
        prefix = re.escape(C.DEVICE_PREFIX)
        for block in txt.split("\n\n"):
            if C.DEVICE_PREFIX not in block:
                continue
            m = re.search(rf'N: Name="({prefix}[^"]*)"', block)
            h = re.search(r"H: Handlers=([^\n]+)", block)
            if not m or not h:
                continue
            for tok in h.group(1).split():
                if tok.startswith("event"):
                    paths.append("/dev/input/" + tok)
        return paths

    def scan(self, now):
        self.last_scan = now
        paths = self._ring_event_paths()

        present_idents = set()
        for path in paths:
            try:
                st = os.stat(path)
                present_idents.add((st.st_dev, st.st_ino))
            except OSError:
                continue

        for fd, info in list(self.devices.items()):
            if info["ident"] not in present_idents:
                self.drop_device(fd)

        for path in paths:
            try:
                st = os.stat(path)
            except OSError:
                continue
            ident = (st.st_dev, st.st_ino)
            if ident in self.tracked:
                continue
            try:
                dev = InputDevice(path)
            except Exception:
                continue
            role = self._ring_role(dev)
            if role is None:
                dev.close()
                continue
            try:
                dev.grab()
            except Exception as e:
                log(f"не удалось захватить {dev.name}: {e}")
                dev.close()
                continue
            caps = dev.capabilities(absinfo=False)
            keys = caps.get(ecodes.EV_KEY, [])
            abs_codes = caps.get(ecodes.EV_ABS, [])
            rels = caps.get(ecodes.EV_REL, [])
            if ecodes.BTN_TOUCH in keys:
                touch_btn = ecodes.BTN_TOUCH
            elif ecodes.BTN_LEFT in keys:
                touch_btn = ecodes.BTN_LEFT
            else:
                touch_btn = None
            has_mt = ecodes.ABS_MT_POSITION_X in abs_codes or ecodes.ABS_MT_POSITION_Y in abs_codes
            self.tracked.add(ident)
            self.devices[dev.fd] = {
                "dev": dev,
                "role": role,
                "name": dev.name,
                "ident": ident,
                "touch_btn": touch_btn,
                "has_mt": has_mt,
                "has_rel": bool(rels),
            }
            log(
                f"подключено: {dev.name} ({path}, role={role}, touch_btn={touch_btn}, "
                f"has_mt={has_mt}, has_rel={bool(rels)})"
            )
            self.state_dirty = True

    def drop_device(self, fd):
        info = self.devices.pop(fd, None)
        if not info:
            return
        log(f"отключено: {info['name']}")
        for fn in (info["dev"].ungrab, info["dev"].close):
            try:
                fn()
            except Exception:
                pass
        self.tracked.discard(info["ident"])
        self._pending_abs.pop(fd, None)
        for k in [k for k in self.btn if k[0] == fd]:
            self.btn.pop(k, None)
        if self.touch and self.touch.get("fd") == fd:
            self.touch = None
        self.state_dirty = True

    # ---------------------------------------------------------------- events
    def note_event(self, text: str):
        self.last_event = text
        self.event_seq += 1
        self.state_dirty = True

    def handle_event(self, info, ev, now):
        if ev.type == ecodes.EV_SYN and ev.code == ecodes.SYN_DROPPED:
            log(f"переполнение очереди событий на {info['name']} (SYN_DROPPED)")
            if self.touch and self.touch.get("fd") == info["dev"].fd:
                self.touch = None
            self._pending_abs.pop(info["dev"].fd, None)
            return
        if info["role"] == "touch":
            self.handle_touch(info, ev, now)
        elif info["role"] == "mouse":
            if ev.type == ecodes.EV_REL:
                self.handle_rel(ev)
            elif ev.type == ecodes.EV_KEY:
                self.handle_button(info, ev.code, ev.value, now)
        elif info["role"] == "keys" and ev.type == ecodes.EV_KEY:
            self.handle_button(info, ev.code, ev.value, now)

    def handle_rel(self, ev):
        touch_mode = self.current_mode().get("touch", "gestures")
        inv = -1 if self.settings.get("scroll_invert") else 1
        if ev.code == ecodes.REL_WHEEL and ev.value:
            v = ev.value * inv
            self._emit_wheel(wy=v, hy=v * HI_RES_STEP)
        elif ev.code == ecodes.REL_HWHEEL and ev.value:
            v = ev.value * inv
            self._emit_wheel(wx=v, hx=v * HI_RES_STEP)
        elif ev.code == ecodes.REL_WHEEL_HI_RES and ev.value:
            self._emit_wheel(hy=ev.value * inv)
        elif ev.code == ecodes.REL_HWHEEL_HI_RES and ev.value:
            self._emit_wheel(hx=ev.value * inv)
        elif ev.code in (ecodes.REL_X, ecodes.REL_Y):
            if touch_mode == "scroll":
                if ev.code == ecodes.REL_Y:
                    self._scroll_accum(dy=-ev.value)
                else:
                    self._scroll_accum(dx=-ev.value)
            elif touch_mode != "off":
                self.uinput_mouse.write(ecodes.EV_REL, ev.code, ev.value)
                self.uinput_mouse.syn()

    def handle_button(self, info, code, val, now):
        if val == 2:
            return
        fd = info["dev"].fd
        key = (fd, code)
        name = key_name(code)
        if val == 1:
            if self.learn_until > now:
                self.learn_until = 0.0
                self.learned_key = name
                self.learned_seq += 1
                self.note_event(f"код кнопки: {name}")
                log(f"определена кнопка: {name}")
                self.write_state(force=True)
                return
            if name.startswith("KEY_") and name not in self.cfg["buttons"]:
                log(f"неизвестная кнопка: {name} ({code}) на {info['name']}")
            log(f"кнопка: {name}")
            self.note_event(f"кнопка {name}")
            self.btn[key] = {
                "t0": now,
                "repeat_at": None,
                "repeat_interval": REPEAT_INTERVAL,
                "action": None,
                "hold_fired": False,
            }
            if name == self.settings.get("mode_button"):
                return
            action = self.current_mode().get("buttons", {}).get(name, "none")
            if action and action != "none":
                self.perform(action)
                if self._is_repeatable(action):
                    interval = REPEAT_KEY_INTERVAL if action.startswith("key:") else REPEAT_INTERVAL
                    self.btn[key]["repeat_at"] = now + REPEAT_DELAY
                    self.btn[key]["repeat_interval"] = interval
                    self.btn[key]["action"] = action
        elif val == 0:
            st = self.btn.pop(key, None)
            if not st:
                return
            if name == self.settings.get("mode_button") and not st["hold_fired"]:
                action = self.current_mode().get("buttons", {}).get(name, "none")
                if action and action != "none":
                    self.perform(action)

    @staticmethod
    def _is_repeatable(action: str) -> bool:
        head, _, rest = action.partition(":")
        if head in REPEATABLE:
            return True
        return head == "key" and rest.strip().upper() in REPEATABLE_KEYS

    # ---------------------------------------------------------------- touch
    def handle_touch(self, info, ev, now):
        fd = info["dev"].fd
        touch_btn = info.get("touch_btn")
        has_mt = info.get("has_mt", False)
        if ev.type == ecodes.EV_ABS:
            if ev.code == ecodes.ABS_MT_TRACKING_ID:
                if ev.value >= 0:
                    if not self.touch:
                        self.touch_start(fd, now, has_btn=True)
                else:
                    if self.touch:
                        self.touch_end(now)
            elif ev.code in self.abs_x_codes:
                if has_mt and ev.code == ecodes.ABS_X:
                    return
                self._on_abs_axis(fd, now, touch_btn, "x", ev.value)
            elif ev.code in self.abs_y_codes:
                if has_mt and ev.code == ecodes.ABS_Y:
                    return
                self._on_abs_axis(fd, now, touch_btn, "y", ev.value)
        elif touch_btn is not None and ev.type == ecodes.EV_KEY and ev.code == touch_btn:
            if ev.value == 1:
                if not self.touch:
                    self.touch_start(fd, now, has_btn=True)
            elif ev.value == 0:
                if self.touch:
                    self.touch_end(now)
        elif ev.type == ecodes.EV_REL:
            self.handle_rel(ev)
        elif ev.type == ecodes.EV_SYN and ev.code == ecodes.SYN_REPORT:
            if not self.touch:
                self._pending_abs.pop(fd, None)
        elif ev.type == ecodes.EV_KEY:
            self.handle_button(info, ev.code, ev.value, now)

    def _on_abs_axis(self, fd, now, touch_btn, axis, value):
        if self.touch:
            self.touch["last_ev"] = now
            self.touch_move(fd, x=value if axis == "x" else None, y=value if axis == "y" else None)
        elif touch_btn is None:
            if value == 0:
                return
            self.touch_start(fd, now, has_btn=False)
            self.touch_move(fd, x=value if axis == "x" else None, y=value if axis == "y" else None)
        else:
            self._pending_abs.setdefault(fd, {})[axis] = value

    def touch_start(self, fd, now, has_btn: bool = True):
        pending = self._pending_abs.pop(fd, {})
        x0 = pending.get("x")
        y0 = pending.get("y")
        self.touch = {
            "fd": fd,
            "t0": now,
            "last_ev": now,
            "has_btn": has_btn,
            "first": {"x": x0, "y": y0},
            "last": {"x": x0, "y": y0},
            "path": 0.0,
        }
        self.touch_hold_fired = False
        self.touch_scrolled = False
        self.scroll_hires_x = 0.0
        self.scroll_hires_y = 0.0
        self.scroll_detent_x = 0
        self.scroll_detent_y = 0

    def touch_move(self, fd, x=None, y=None):
        t = self.touch
        if not t or t["fd"] != fd:
            return
        touch_mode = self.current_mode().get("touch", "gestures")
        for axis, v in (("x", x), ("y", y)):
            if v is None:
                continue
            prev = t["last"][axis]
            if prev is not None and v == 0 and prev > 0:
                continue
            if t["first"][axis] is None:
                t["first"][axis] = v
            if prev is not None:
                delta = v - prev
                t["path"] += abs(delta)
                if touch_mode == "scroll" and not self.touch_hold_fired:
                    if axis == "x":
                        self._scroll_accum(dx=delta)
                    else:
                        self._scroll_accum(dy=delta)
            t["last"][axis] = v

    def _emit_wheel(self, wx=0, wy=0, hx=0, hy=0):
        if not (wx or wy or hx or hy):
            return
        self._scroll_warp()
        if hy:
            self.uinput_mouse.write(ecodes.EV_REL, ecodes.REL_WHEEL_HI_RES, int(hy))
        if wy:
            self.uinput_mouse.write(ecodes.EV_REL, ecodes.REL_WHEEL, int(wy))
            log(f"колесо: WHEEL {int(wy)}")
        if hx:
            self.uinput_mouse.write(ecodes.EV_REL, ecodes.REL_HWHEEL_HI_RES, int(hx))
        if wx:
            self.uinput_mouse.write(ecodes.EV_REL, ecodes.REL_HWHEEL, int(wx))
            log(f"колесо: HWHEEL {int(wx)}")
        self.uinput_mouse.syn()

        now = time.monotonic()
        if now - self._last_scroll_note >= 0.15:
            self._last_scroll_note = now
            parts = []
            if wy or hy:
                parts.append(f"v={wy or hy}")
            if wx or hx:
                parts.append(f"h={wx or hx}")
            self.note_event("скролл " + " ".join(parts))

    def _scroll_accum(self, dx=0, dy=0):
        sens = float(self.settings.get("scroll_sensitivity", 0.04))
        if self.settings.get("scroll_invert"):
            sens = -sens
        self.scroll_hires_y += -dy * sens * HI_RES_STEP
        self.scroll_hires_x += dx * sens * HI_RES_STEP

        hy = int(self.scroll_hires_y)
        wy = 0
        if hy:
            self.scroll_hires_y -= hy
            self.scroll_detent_y += hy
            wy = int(self.scroll_detent_y / HI_RES_STEP)
            if wy:
                self.scroll_detent_y -= wy * HI_RES_STEP

        hx = int(self.scroll_hires_x)
        wx = 0
        if hx:
            self.scroll_hires_x -= hx
            self.scroll_detent_x += hx
            wx = int(self.scroll_detent_x / HI_RES_STEP)
            if wx:
                self.scroll_detent_x -= wx * HI_RES_STEP

        if hy or wy or hx or wx:
            if self.touch is not None:
                self.touch_scrolled = True
            self._emit_wheel(wx=wx, wy=wy, hx=hx, hy=hy)

    def touch_end(self, now):
        t = self.touch
        self.touch = None
        if not t or self.touch_hold_fired:
            return
        dur = now - t["t0"]
        dx = float(t["last"]["x"] - t["first"]["x"]) if None not in (t["first"]["x"], t["last"]["x"]) else 0.0
        dy = float(t["last"]["y"] - t["first"]["y"]) if None not in (t["first"]["y"], t["last"]["y"]) else 0.0
        moved = max(abs(dx), abs(dy))
        mode = self.current_mode()
        touch_mode = mode.get("touch", "gestures")
        gestures = mode.get("gestures", {})
        log(
            f"поверхность: {dur:.2f}с first={t['first']} last={t['last']} "
            f"dx={dx:.1f} dy={dy:.1f} moved={moved:.1f} path={t['path']:.1f} реж={touch_mode}"
        )

        if touch_mode == "off":
            return
        has_coords = t["first"]["x"] is not None or t["first"]["y"] is not None
        if touch_mode == "scroll":
            if has_coords and not self.touch_scrolled:
                self.note_event(f"скролл dx={dx:.0f} dy={dy:.0f}")
            if has_coords and dur < TAP_MAX_DURATION and t["path"] < TAP_MAX_MOVE:
                self._tap_detected(now, gestures)
            return
        if moved >= SWIPE_THRESHOLD:
            self.pending_tap = None
            inv_x = -1.0 if self.settings.get("touch_invert_x", True) else 1.0
            inv_y = -1.0 if self.settings.get("touch_invert_y", True) else 1.0
            sdx = dx * inv_x
            sdy = dy * inv_y
            if abs(sdx) >= abs(sdy):
                g = "swipe_right" if sdx > 0 else "swipe_left"
            else:
                g = "swipe_down" if sdy > 0 else "swipe_up"
            self._perform_gesture(g)
        elif has_coords and dur < TAP_MAX_DURATION and t["path"] < TAP_MAX_MOVE:
            self._tap_detected(now, gestures)

    def _tap_detected(self, now, gestures):
        if self.pending_tap is not None:
            self.pending_tap = None
            self._perform_gesture("double_tap")
            return
        self.pending_tap = (now + DOUBLE_TAP_DELAY, gestures.get("tap", "none"))

    def _perform_gesture(self, gesture: str):
        action = self.current_mode().get("gestures", {}).get(gesture, "none")
        log(f"жест: {gesture}" + (f" -> {action}" if action and action != "none" else ""))
        self.note_event(f"жест {gesture}")
        if action and action != "none":
            self.perform(action)

    # -------------------------------------------------------------- commands
    def process_commands(self, now):
        if not C.CMD_PATH.exists():
            return
        try:
            raw = C.CMD_PATH.read_text(encoding="utf-8")
            C.CMD_PATH.unlink(missing_ok=True)
            data = json.loads(raw)
        except Exception:
            return
        cmd = data.get("cmd")
        if cmd == "set_mode":
            self.mode_set_by_id(str(data.get("mode_id", "")))
        elif cmd == "next_mode":
            self.mode_step(1)
        elif cmd == "prev_mode":
            self.mode_step(-1)
        elif cmd == "reload":
            self.force_reload = True
        elif cmd == "learn_once":
            self.learn_until = now + 10.0
            self.note_event("нажми кнопку на пульте...")
            self.write_state(force=True)
        elif cmd == "learn_cancel":
            self.learn_until = 0.0
            self.state_dirty = True
        elif cmd == "run_action":
            self.perform(str(data.get("action", "none")))

    # --------------------------------------------------------------- timers
    def _flush_releases(self, codes_list=None):
        used_kbd = False
        used_mouse = False
        for c in (codes_list or ()):
            ui = self._uinput_for_code(c)
            ui.write(ecodes.EV_KEY, c, 0)
            if ui is self.uinput_mouse:
                used_mouse = True
            else:
                used_kbd = True
        if used_kbd:
            self.uinput_kbd.syn()
        if used_mouse:
            self.uinput_mouse.syn()

    def process_timers(self, now):
        hold_s = max(0.2, self.settings.get("hold_ms", 700) / 1000.0)

        if (
            self.touch
            and not self.touch.get("has_btn", True)
            and now - self.touch.get("last_ev", now) >= NO_BTN_TOUCH_TIMEOUT
        ):
            self.touch_end(now)

        mode_btn = self.settings.get("mode_button")
        for key, st in list(self.btn.items()):
            name = key_name(key[1])
            if name == mode_btn:
                if not st["hold_fired"] and now - st["t0"] >= hold_s:
                    st["hold_fired"] = True
                    self.perform("mode:next")
            elif st["repeat_at"] is not None and now >= st["repeat_at"]:
                self.perform(st["action"])
                st["repeat_at"] = now + st.get("repeat_interval", REPEAT_INTERVAL)

        if (
            self.touch
            and not self.touch_hold_fired
            and not self.touch_scrolled
            and self.current_mode().get("touch", "gestures") != "off"
        ):
            action = self.current_mode().get("gestures", {}).get("hold", "none")
            if action and action != "none" and now - self.touch["t0"] >= hold_s and self.touch["path"] < HOLD_MAX_MOVE:
                self.touch_hold_fired = True
                self.perform(action)

        if self.pending_tap is not None and now >= self.pending_tap[0]:
            action = self.pending_tap[1]
            self.pending_tap = None
            if action and action != "none":
                self.perform(action)

        while self.pending_releases and self.pending_releases[0][0] <= now:
            _, _, codes = heapq.heappop(self.pending_releases)
            self._flush_releases(codes)

        if self.warp_saved is not None and now >= self.warp_due:
            self._warp_cursor(*self.warp_saved)
            self.warp_saved = None

    # --------------------------------------------------------------- actions
    def _spawn(self, argv):
        try:
            subprocess.Popen(
                argv,
                env=self.env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except FileNotFoundError:
            log(f"команда не найдена: {argv[0]}")
        except Exception as e:
            log(f"ошибка запуска {argv!r}: {e}")

    def _spawn_shell(self, cmd: str):
        try:
            subprocess.Popen(
                cmd,
                shell=True,
                env=self.env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except Exception as e:
            log(f"ошибка выполнения {cmd!r}: {e}")

    def _desktop_app_dirs(self):
        dirs = [Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share")) / "applications"]
        for part in os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":"):
            if part:
                dirs.append(Path(part) / "applications")
        dirs.append(Path.home() / ".local" / "share" / "flatpak" / "exports" / "share" / "applications")
        dirs.append(Path("/var/lib/flatpak/exports/share/applications"))
        seen = set()
        return [d for d in dirs if d not in seen and d.is_dir() and not seen.add(d)]

    def _find_desktop_file(self, app_id: str) -> Path | None:
        names = [app_id] if app_id.endswith(".desktop") else [app_id + ".desktop", app_id]
        for d in self._desktop_app_dirs():
            for n in names:
                p = d / n
                if p.is_file():
                    return p
        return None

    @staticmethod
    def _parse_desktop_exec(path: Path):
        exec_line = None
        is_terminal = False
        in_entry = False
        try:
            for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                if line.startswith("[") and line.endswith("]"):
                    if in_entry:
                        break
                    in_entry = line == "[Desktop Entry]"
                    continue
                if in_entry and "=" in line:
                    k, _, v = line.partition("=")
                    k = k.strip()
                    if k == "Exec" and exec_line is None:
                        exec_line = v.strip()
                    elif k == "Terminal":
                        is_terminal = v.strip().lower() == "true"
        except OSError:
            return None, False
        if not exec_line:
            return None, False
        try:
            parts = shlex.split(exec_line)
        except ValueError:
            parts = exec_line.split()
        argv = []
        for tok in parts:
            if tok == "%i" or tok in _DESKTOP_FIELD_CODES:
                continue
            tok = tok.replace("%%", "%")
            for fc in _DESKTOP_FIELD_CODES:
                tok = tok.replace(fc, "")
            if tok:
                argv.append(tok)
        return (argv or None), is_terminal

    def _launch_app(self, target: str):
        t = (target or "").strip()
        if not t:
            return
        desktop = self._find_desktop_file(t)
        if desktop is not None:
            argv, is_terminal = self._parse_desktop_exec(desktop)
            if argv:
                if is_terminal:
                    for term in _TERMINAL_CANDIDATES:
                        if shutil.which(term):
                            flag = "--" if term == "gnome-terminal" else "-e"
                            argv = [term, flag, *argv]
                            break
                log(f"приложение: {t} -> {argv!r}")
                self._spawn(argv)
                return
        if _SHELL_META_RE.search(t):
            self._spawn_shell(t)
        else:
            try:
                argv = shlex.split(t)
            except ValueError:
                argv = [t]
            if argv:
                self._spawn(argv)

    def _hypr(self, expr: str, legacy=None, sync_legacy: bool = False) -> bool:
        if not self.have_hyprctl:
            return False
        for attempt in (0, 1):
            try:
                r = subprocess.run(
                    ["hyprctl", "dispatch", expr],
                    env=self.env,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=1.0,
                )
                if r.returncode == 0:
                    return True
            except Exception:
                pass
            if attempt == 0:
                self.env = self._action_env(refresh=True)
        if legacy:
            if sync_legacy:
                try:
                    r = subprocess.run(
                        ["hyprctl", "dispatch", *legacy],
                        env=self.env,
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=1.0,
                    )
                    return r.returncode == 0
                except Exception:
                    return False
            else:
                self._spawn(["hyprctl", "dispatch", *legacy])
                return True
        return False

    def _qs_call(self, target: str, fn: str, args=()):
        if not self.have_qs:
            return False
        try:
            r = subprocess.run(
                ["qs", "-c", "caelestia", "ipc", "call", target, fn, *args],
                env=self.env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=2.0,
            )
            return r.returncode == 0
        except Exception:
            return False

    def _ui_key_press(self, codes, hold=0.04):
        codes = [c for c in codes if c is not None]
        if not codes:
            return
        used_kbd = False
        used_mouse = False
        for c in codes:
            ui = self._uinput_for_code(c)
            ui.write(ecodes.EV_KEY, c, 1)
            if ui is self.uinput_mouse:
                used_mouse = True
            else:
                used_kbd = True
        if used_kbd:
            self.uinput_kbd.syn()
        if used_mouse:
            self.uinput_mouse.syn()
        self._seq += 1
        heapq.heappush(
            self.pending_releases,
            (time.monotonic() + hold, self._seq, list(reversed(codes))),
        )

    def _ui_scroll(self, direction: str, amount: int):
        n = max(1, int(amount))
        if direction in ("up", "down"):
            sign = 1 if direction == "up" else -1
            log(f"скролл: {direction} x{n}")
            self._emit_wheel(wy=sign * n, hy=sign * n * HI_RES_STEP)
        elif direction in ("left", "right"):
            sign = 1 if direction == "right" else -1
            log(f"скролл: {direction} x{n}")
            self._emit_wheel(wx=sign * n, hx=sign * n * HI_RES_STEP)

    def _cursor_pos(self):
        try:
            r = subprocess.run(
                ["hyprctl", "cursorpos"],
                env=self.env,
                capture_output=True,
                text=True,
                timeout=0.5,
            )
            x, y = r.stdout.strip().split(",")
            return int(x), int(y)
        except Exception:
            return None

    def _warp_cursor(self, x: int, y: int):
        self._hypr(
            f"hl.dsp.cursor.move({{ x = {int(x)}, y = {int(y)} }})",
            ["movecursor", str(int(x)), str(int(y))],
            sync_legacy=True,
        )

    def _hypr_json(self, *args):
        if not self.have_hyprctl:
            return None
        try:
            r = subprocess.run(
                ["hyprctl", *args, "-j"],
                env=self.env,
                capture_output=True,
                text=True,
                timeout=0.8,
            )
            return json.loads(r.stdout or "null")
        except Exception:
            return None

    @staticmethod
    def _topmost_window_at(x: int, y: int, clients):
        best = None
        for c in clients:
            if not c.get("mapped") or c.get("hidden"):
                continue
            cx, cy = c.get("at", [0, 0])
            cw, ch = c.get("size", [0, 0])
            if cx <= x < cx + cw and cy <= y < cy + ch:
                if best is None or c.get("focusHistoryID", 999) < best.get("focusHistoryID", 999):
                    best = c
        return best

    def _scroll_warp(self):
        if not self.settings.get("scroll_focused") or not self.have_hyprctl:
            return
        now = time.monotonic()
        if self.warp_saved is None:
            pos = self._cursor_pos()
            act = self._hypr_json("activewindow")
            clients = self._hypr_json("clients")
            if pos is None or not act or not clients or not act.get("address"):
                return
            top = self._topmost_window_at(pos[0], pos[1], clients)
            if top is not None and top.get("address") == act.get("address"):
                return
            ax, ay = act.get("at", [0, 0])
            aw, ah = act.get("size", [0, 0])
            if aw <= 0 or ah <= 0:
                return
            cands = [(ax + aw // 2, ay + ah // 2)]
            cands += [(ax + aw * i // 4, ay + ah * j // 4) for i in (1, 2, 3) for j in (1, 2, 3)]
            target = None
            for x, y in cands:
                t = self._topmost_window_at(x, y, clients)
                if t is not None and t.get("address") == act.get("address"):
                    target = (x, y)
                    break
            if target is None:
                return
            self._warp_cursor(*target)
            self.warp_saved = pos
        self.warp_due = now + 0.07

    def perform(self, action: str, _depth: int = 0):
        a = (action or "none").strip()
        if not a or a == "none" or _depth > 3:
            return
        head, _, rest = a.partition(":")
        try:
            if head == "exec":
                self._spawn_shell(rest)
            elif head == "app":
                self._launch_app(rest)
            elif head == "url":
                url = rest.strip()
                if url:
                    self._spawn(["xdg-open", url if "://" in url else "https://" + url])
            elif head == "volume_up":
                if self.have_wpctl:
                    self._spawn(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "5%+"])
                elif self.have_pactl:
                    self._spawn(["pactl", "set-sink-volume", "@DEFAULT_SINK@", "+5%"])
                else:
                    self._ui_key_press([ecodes.KEY_VOLUMEUP], hold=0.04)
            elif head == "volume_down":
                if self.have_wpctl:
                    self._spawn(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "5%-"])
                elif self.have_pactl:
                    self._spawn(["pactl", "set-sink-volume", "@DEFAULT_SINK@", "-5%"])
                else:
                    self._ui_key_press([ecodes.KEY_VOLUMEDOWN], hold=0.04)
            elif head == "volume_mute":
                if self.have_wpctl:
                    self._spawn(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"])
                elif self.have_pactl:
                    self._spawn(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"])
                else:
                    self._ui_key_press([ecodes.KEY_MUTE], hold=0.04)
            elif head == "brightness_up":
                self._spawn(["brightnessctl", "-q", "set", "5%+"])
            elif head == "brightness_down":
                self._spawn(["brightnessctl", "-q", "set", "5%-"])
            elif head in ("media_play_pause", "media_next", "media_prev", "media_stop"):
                fn = {
                    "media_play_pause": "playPause",
                    "media_next": "next",
                    "media_prev": "previous",
                    "media_stop": "stop",
                }[head]
                if not self._qs_call("mpris", fn):
                    fb = {
                        "media_play_pause": "KEY_PLAYPAUSE",
                        "media_next": "KEY_NEXTSONG",
                        "media_prev": "KEY_PREVIOUSSONG",
                        "media_stop": "KEY_STOPCD",
                    }[head]
                    self._ui_key_press([key_code(fb)], hold=0.05)
            elif head == "key":
                self._ui_key_press([key_code(p) for p in rest.split("+")], hold=0.045)
            elif head == "text":
                if self.have_wtype:
                    self._spawn(["wtype", rest])
                elif self.have_ydotool:
                    self._spawn(["ydotool", "type", "--", rest])
                elif self.have_xdotool:
                    self._spawn(["xdotool", "type", "--clearmodifiers", "--", rest])
                else:
                    log("для ввода текста установите wtype, ydotool или xdotool")
            elif head == "click":
                btn = {
                    "left": ecodes.BTN_LEFT,
                    "right": ecodes.BTN_RIGHT,
                    "middle": ecodes.BTN_MIDDLE,
                }.get(rest, ecodes.BTN_LEFT)
                self._ui_key_press([btn], hold=0.04)
            elif head == "scroll":
                direction, _, amount = rest.partition(":")
                try:
                    n = int(amount) if amount else 3
                except ValueError:
                    n = 3
                self._ui_scroll(direction, max(1, n))
            elif head == "workspace":
                if rest == "next":
                    if not self._hypr('hl.dsp.focus({ workspace = "+1" })', ["workspace", "+1"]):
                        self._ui_key_press([ecodes.KEY_LEFTCTRL, ecodes.KEY_LEFTALT, ecodes.KEY_RIGHT], hold=0.05)
                elif rest == "prev":
                    if not self._hypr('hl.dsp.focus({ workspace = "-1" })', ["workspace", "-1"]):
                        self._ui_key_press([ecodes.KEY_LEFTCTRL, ecodes.KEY_LEFTALT, ecodes.KEY_LEFT], hold=0.05)
                elif rest.isdigit():
                    self._hypr(f'hl.dsp.focus({{ workspace = "{rest}" }})', ["workspace", rest])
            elif head == "window":
                table = {
                    "next": ("hl.dsp.window.cycle_next()", ["cyclenext"], [ecodes.KEY_LEFTALT, ecodes.KEY_TAB]),
                    "prev": ("hl.dsp.window.cycle_next({ next = false })", ["cyclenext", "prev"], [ecodes.KEY_LEFTALT, ecodes.KEY_LEFTSHIFT, ecodes.KEY_TAB]),
                    "close": ("hl.dsp.window.close()", ["killactive"], [ecodes.KEY_LEFTALT, ecodes.KEY_F4]),
                    "fullscreen": ('hl.dsp.window.fullscreen({ mode = "fullscreen" })', ["fullscreen"], [ecodes.KEY_F11]),
                    "float": ("hl.dsp.window.float()", ["togglefloating"], None),
                }
                if rest in table:
                    expr, legacy, fb_keys = table[rest]
                    if not self._hypr(expr, legacy) and fb_keys:
                        self._ui_key_press(fb_keys, hold=0.05)
            elif head == "drawer":
                sub, _, name = rest.partition(":")
                if sub == "toggle" and name:
                    if not self._qs_call("drawers", "toggle", [name]) and name == "launcher":
                        self._ui_key_press([ecodes.KEY_LEFTMETA], hold=0.05)
            elif head == "mode":
                if rest == "next":
                    self.mode_step(1)
                elif rest == "prev":
                    self.mode_step(-1)
                elif rest.startswith("set:"):
                    self.mode_set_by_id(rest[4:])
            else:
                log(f"неизвестное действие: {a!r}")
        except Exception as e:
            log(f"ошибка действия {a!r}: {e}")

    # ----------------------------------------------------------------- modes
    def mode_step(self, delta: int):
        self.set_mode_index((self.mode_index + delta) % len(self.modes))

    def mode_set_by_id(self, mid: str):
        for i, m in enumerate(self.modes):
            if m.get("id") == mid:
                self.set_mode_index(i)
                return
        log(f"режим {mid!r} не найден")

    def set_mode_index(self, idx: int, notify: bool = True):
        self.mode_index = idx % len(self.modes)
        m = self.current_mode()
        msg = (m.get("name") or "").strip()
        icon = m.get("icon") or "input-mouse-symbolic"
        log(f"режим: {msg}")
        if notify and self.settings.get("notify", True):
            if self.have_qs:
                self._spawn(["qs", "-c", "caelestia", "ipc", "call", "toaster", "info", C.APP_NAME, msg, icon])
            elif shutil.which("notify-send"):
                self._spawn(["notify-send", "-a", C.APP_NAME, "-i", icon, C.APP_NAME, msg])
        self.state_dirty = True
        self.write_state(force=True)

    # ----------------------------------------------------------------- state
    def write_state(self, force: bool = False):
        now = time.monotonic()
        if not force and not self.state_dirty and now - self.last_state_write < 1.5:
            return
        self.last_state_write = now
        self.state_dirty = False
        m = self.current_mode()
        state = {
            "pid": os.getpid(),
            "version": C.VERSION,
            "updated": time.time(),
            "connected": bool(self.devices),
            "devices": sorted(i["name"] for i in self.devices.values()),
            "mode_id": m.get("id"),
            "mode_name": m.get("name"),
            "mode_icon": m.get("icon", "input-mouse-symbolic"),
            "mode_emoji": "",
            "mode_index": self.mode_index,
            "modes_count": len(self.modes),
            "last_event": self.last_event,
            "event_seq": self.event_seq,
            "learning": self.learn_until > now,
            "learned_key": self.learned_key,
            "learned_seq": self.learned_seq,
        }
        try:
            C._write_atomic(C.STATE_PATH, json.dumps(state, ensure_ascii=False), mode=0o600)
        except Exception:
            pass

    def reload_if_needed(self):
        mt = self._config_mtime()
        if not self.force_reload and mt == self.cfg_mtime:
            return
        self.force_reload = False
        self.cfg_mtime = mt
        try:
            new_cfg = C.load_config()
        except Exception as e:
            log(f"ошибка чтения конфига: {e}")
            return
        cur_id = self.current_mode().get("id")
        self.cfg = new_cfg
        self.mode_index = self._mode_index_by_id(cur_id)
        self.state_dirty = True
        log("конфиг перезагружен")

    def run(self):
        self.write_state(force=True)
        while self.running:
            now = time.monotonic()
            if now - self.last_scan >= 1.0:
                self.scan(now)
            self.reload_if_needed()
            self.process_commands(now)
            self.process_timers(now)

            fds = list(self.devices.keys())
            if fds:
                try:
                    r, _, _ = select.select(fds, [], [], 0.05)
                except InterruptedError:
                    continue
                except OSError:
                    r = []
                    for fd in fds:
                        self.drop_device(fd)
                for fd in r:
                    info = self.devices.get(fd)
                    if not info:
                        continue
                    try:
                        for ev in info["dev"].read():
                            self.handle_event(info, ev, time.monotonic())
                    except OSError:
                        self.drop_device(fd)
            else:
                time.sleep(0.05)
            self.write_state()
        self.shutdown()

    def shutdown(self):
        log("остановка")
        # Гарантированно отпускаем все зажатые виртуальные клавиши
        while self.pending_releases:
            _, _, codes = heapq.heappop(self.pending_releases)
            try:
                self._flush_releases(codes)
            except Exception:
                pass
        if self.warp_saved is not None:
            self._warp_cursor(*self.warp_saved)
        for fd in list(self.devices.keys()):
            self.drop_device(fd)
        for ui in (self.uinput_kbd, self.uinput_mouse):
            try:
                ui.close()
            except Exception:
                pass
        try:
            C.STATE_PATH.unlink(missing_ok=True)
        except OSError:
            pass


def main():
    if "--version" in sys.argv:
        print(f"ringd {C.VERSION} (TL-X1 Ring Remote)")
        return 0
    if "--check" in sys.argv:
        return run_diagnostics()
    if InputDevice is None or UInput is None or ecodes is None:
        print("Ошибка: установите python-evdev (например: sudo pacman -S python-evdev / sudo apt install python3-evdev)", file=sys.stderr)
        return 1

    C.RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    lock = open(C.LOCK_PATH, "a+", encoding="utf-8")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("ringd уже запущен", file=sys.stderr)
        lock.close()
        return 1
    lock.seek(0)
    lock.truncate()
    lock.write(str(os.getpid()))
    lock.flush()

    daemon = RingDaemon()
    signal.signal(signal.SIGTERM, lambda *_: setattr(daemon, "running", False))
    signal.signal(signal.SIGINT, lambda *_: setattr(daemon, "running", False))
    signal.signal(signal.SIGHUP, lambda *_: setattr(daemon, "force_reload", True))

    try:
        daemon.run()
    finally:
        try:
            lock.close()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
