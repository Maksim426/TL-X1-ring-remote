"""Mock-based unit tests for the 7-button TL-X1 remote (Linux & Windows).

Strictly verifies the real TL-X1 hardware layout:
  D-pad: up (▲), left (◄), center (♡), right (►), down (▼)
  Bottom row: power (⏻), camera (CAM)
No touch surface, touchpad, or gesture logic exists in production code;
legacy touch/gesture fields are tested solely for soft migration on load.
"""
from __future__ import annotations

import importlib.util
import io
import json
import os
import sys
import tempfile
import time
import types
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent


def _load_module(mod_name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(mod_name, str(file_path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def _make_fake_evdev():
    """Minimal evdev mock with NO EV_ABS / BTN_TOUCH / ABS_MT_* / REL_X / REL_Y."""
    ec = types.SimpleNamespace(
        EV_SYN=0,
        EV_KEY=1,
        EV_REL=2,
        SYN_DROPPED=3,
        BUS_USB=3,
        INPUT_PROP_POINTER=0,
        REL_HWHEEL=6,
        REL_WHEEL=8,
        REL_WHEEL_HI_RES=11,
        REL_HWHEEL_HI_RES=12,
        BTN_LEFT=272,
        BTN_RIGHT=273,
        BTN_MIDDLE=274,
        BTN_SIDE=275,
        BTN_EXTRA=276,
        BTN_TOOL_FINGER=325,
        BTN_TOUCH=330,
        KEY_ESC=1,
        KEY_1=2,
        KEY_2=3,
        KEY_3=4,
        KEY_4=5,
        KEY_BACKSPACE=14,
        KEY_TAB=15,
        KEY_ENTER=28,
        KEY_LEFTCTRL=29,
        KEY_LEFTSHIFT=42,
        KEY_LEFTALT=56,
        KEY_SPACE=57,
        KEY_F4=62,
        KEY_F11=87,
        KEY_UP=103,
        KEY_PAGEUP=104,
        KEY_LEFT=105,
        KEY_RIGHT=106,
        KEY_DOWN=108,
        KEY_PAGEDOWN=109,
        KEY_DELETE=111,
        KEY_MUTE=113,
        KEY_VOLUMEDOWN=114,
        KEY_VOLUMEUP=115,
        KEY_POWER=116,
        KEY_LEFTMETA=125,
        KEY_STOPCD=166,
        KEY_NEXTSONG=163,
        KEY_PLAYPAUSE=164,
        KEY_PREVIOUSSONG=165,
        KEY_CAMERA=212,
        KEY_A=30,
    )
    key_map = {
        v: k for k, v in vars(ec).items() if k.startswith(("KEY_", "BTN_")) and isinstance(v, int)
    }
    ec.KEY = dict(key_map)
    ec.BTN = {v: k for k, v in vars(ec).items() if k.startswith("BTN_") and isinstance(v, int)}
    ec.bytype = {ec.EV_KEY: dict(key_map)}
    ec.ecodes = {k: v for k, v in vars(ec).items() if isinstance(v, int)}

    class FakeUInput:
        def __init__(self, events, name="fake", **kwargs):
            self.events = events
            self.name = name
            self.kwargs = kwargs
            self.writes: list[tuple[int, int, int]] = []
            self.syns = 0
            self.closed = False
            self.device = SimpleNamespace(path=f"/dev/input/{name}")

        def write(self, ev_type, code, value):
            self.writes.append((ev_type, code, value))

        def syn(self):
            self.syns += 1

        def close(self):
            self.closed = True

    class FakeInputDevice:
        def __init__(self, path):
            self.path = path
            self.fd = 10
            self.name = "TL-X1"
            self.phys = "bt/tlx1"
            self.info = SimpleNamespace(vendor=0x1111, product=0x2222)
            self._caps = {ec.EV_KEY: [ec.KEY_VOLUMEUP]}
            self.grabbed = False
            self.closed = False

        def capabilities(self, absinfo=False):
            return self._caps

        def grab(self):
            self.grabbed = True

        def ungrab(self):
            self.grabbed = False

        def close(self):
            self.closed = True

        def read(self):
            return []

    mod = types.ModuleType("evdev")
    mod.ecodes = ec
    mod.UInput = FakeUInput
    mod.InputDevice = FakeInputDevice
    return mod


def _make_fake_win_input():
    mod = types.ModuleType("win_input")
    mod.IS_WINDOWS = False
    mod.KEY_TO_VK = {
        "KEY_VOLUMEUP": 0xAF,
        "KEY_VOLUMEDOWN": 0xAE,
        "KEY_MUTE": 0xAD,
        "KEY_PLAYPAUSE": 0xB3,
        "KEY_NEXTSONG": 0xB0,
        "KEY_PREVIOUSSONG": 0xB1,
        "KEY_STOPCD": 0xB2,
        "KEY_UP": 0x26,
        "KEY_DOWN": 0x28,
        "KEY_LEFT": 0x25,
        "KEY_RIGHT": 0x27,
        "KEY_ENTER": 0x0D,
        "KEY_ESC": 0x1B,
        "KEY_SPACE": 0x20,
        "KEY_LEFTALT": 0xA4,
        "KEY_LEFTSHIFT": 0xA0,
        "KEY_LEFTCTRL": 0xA2,
        "KEY_LEFTMETA": 0x5B,
        "KEY_TAB": 0x09,
        "KEY_F4": 0x73,
        "KEY_F11": 0x7A,
        "KEY_L": 0x4C,
    }
    mod.sent_keys: list[list[str]] = []
    mod.sent_texts: list[str] = []
    mod.sent_clicks: list[str] = []
    mod.sent_scrolls: list[tuple[str, int, bool]] = []

    class FakeHook:
        def __init__(self, callback):
            self.callback = callback
            self.started = False

        def start(self):
            self.started = True

        def stop(self):
            self.started = False

    mod.KeyboardHook = FakeHook
    mod.detect_tlx1_devices = lambda: []
    mod.is_known_key = lambda k: k.strip().upper() in mod.KEY_TO_VK or (
        k.strip().upper().startswith("VK_") and len(k.strip()) > 3
    )
    mod.send_key_combo = lambda keys: mod.sent_keys.append(list(keys))
    mod.send_text = lambda text: mod.sent_texts.append(text)
    mod.send_click = lambda btn: mod.sent_clicks.append(btn)
    mod.send_scroll = lambda d, n, invert=False: mod.sent_scrolls.append((d, n, invert))
    return mod


def _legacy_toml() -> str:
    return """\
[settings]
mode_button = "KEY_NEXTSONG"
hold_ms = 50
touch_invert_x = true
touch_invert_y = true
scroll_sensitivity = 0.08
scroll_invert = true
default_mode = "legacy_mode"

[keymap]
up = "KEY_VOLUMEUP"
left = "KEY_PREVIOUSSONG"
center = "KEY_PLAYPAUSE"
right = "KEY_NEXTSONG"
down = "KEY_VOLUMEDOWN"
power = "KEY_POWER"
camera = "KEY_CAMERA"

[buttons]
KEY_VOLUMEUP = "Вверх"

[[modes]]
id = "legacy_mode"
name = "Старый режим"
emoji = "🎮"
touch = "scroll"

[modes.buttons]
KEY_VOLUMEUP = "key:KEY_A"
KEY_PLAYPAUSE = "media_play_pause"

[modes.gestures]
swipe_up = "volume_up"
swipe_down = "volume_down"
tap = "click:left"
double_tap = "media_play_pause"
hold = "mode:next"
"""


class ConfigCommonTests(unittest.TestCase):
    def setUp(self):
        self.linux_cfg = _load_module("tlx1_linux_config", ROOT / "linux" / "config.py")
        self.win_cfg = _load_module("tlx1_win_config", ROOT / "windows" / "config.py")

    def test_exact_seven_physical_buttons_and_glyphs(self):
        expected_ids = ["up", "left", "center", "right", "down", "power", "camera"]
        for mod in (self.linux_cfg, self.win_cfg):
            slots = mod.PHYSICAL_SLOTS
            self.assertEqual(len(slots), 7)
            self.assertEqual([s[0] for s in slots], expected_ids)
            glyphs = {s[0]: s[1] for s in slots}
            self.assertEqual(glyphs["center"], "♡")
            self.assertEqual(glyphs["power"], "⏻")
            self.assertEqual(len(mod.BUTTON_LABELS), 7)
            self.assertEqual(mod.default_config()["settings"]["default_mode"], "media")

    def test_no_touch_or_gesture_fields_in_defaults_or_dump(self):
        forbidden = ("touch_invert_x", "touch_invert_y", "scroll_sensitivity", "gestures", "touch =")
        for mod in (self.linux_cfg, self.win_cfg):
            cfg = mod.default_config()
            for key in ("touch_invert_x", "touch_invert_y", "scroll_sensitivity"):
                self.assertNotIn(key, cfg["settings"])
            for mode in cfg["modes"]:
                self.assertNotIn("touch", mode)
                self.assertNotIn("gestures", mode)
            dumped = mod.dumps_config(cfg)
            for token in forbidden:
                self.assertNotIn(token, dumped)

    def test_legacy_config_migration_drops_touch_and_gestures(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "legacy.toml"
            p.write_text(_legacy_toml(), encoding="utf-8")
            for mod in (self.linux_cfg, self.win_cfg):
                loaded = mod.load_config_file(p)
                self.assertEqual(loaded["settings"]["hold_ms"], 250)  # clamped from 50
                self.assertTrue(loaded["settings"]["scroll_invert"])
                self.assertNotIn("touch_invert_x", loaded["settings"])
                self.assertNotIn("touch_invert_y", loaded["settings"])
                self.assertNotIn("scroll_sensitivity", loaded["settings"])
                mode = loaded["modes"][0]
                self.assertEqual(mode["id"], "legacy_mode")
                self.assertEqual(mode["icon"], "applications-games-symbolic")
                self.assertNotIn("touch", mode)
                self.assertNotIn("gestures", mode)
                self.assertEqual(mode["buttons"]["KEY_VOLUMEUP"], "key:KEY_A")
                dumped = mod.dumps_config(loaded)
                for old in ("touch_invert", "scroll_sensitivity", "gestures", "swipe_up", "double_tap", "touch ="):
                    self.assertNotIn(old, dumped)

    def test_action_parse_and_build_edge_cases(self):
        for mod in (self.linux_cfg, self.win_cfg):
            self.assertEqual(mod.parse_action(""), ("none", None))
            self.assertEqual(mod.parse_action("none"), ("none", None))
            self.assertEqual(mod.parse_action("media_play_pause"), ("media_play_pause", None))
            self.assertEqual(mod.parse_action("click:left"), ("click_left", None))
            self.assertEqual(mod.parse_action("exec:"), ("none", None))
            self.assertEqual(mod.parse_action("exec:echo ok"), ("exec", "echo ok"))
            self.assertEqual(mod.parse_action("workspace:0"), ("workspace_num", 1))
            self.assertEqual(mod.parse_action("workspace:250"), ("workspace_num", 99))
            self.assertEqual(mod.parse_action("scroll:up:0"), ("scroll_up", 1))
            self.assertEqual(mod.parse_action("scroll:up:999"), ("scroll_up", 50))
            self.assertEqual(mod.parse_action("scroll:up:bad"), ("scroll_up", 3))
            self.assertEqual(mod.parse_action("mode:set:game"), ("mode_set", "game"))
            self.assertEqual(mod.build_action("mode_set", "   "), "none")
            self.assertEqual(mod.build_action("workspace_num", 0), "workspace:1")
            self.assertEqual(mod.build_action("workspace_num", 250), "workspace:99")
            self.assertEqual(mod.build_action("scroll_down", 999), "scroll:down:50")
            self.assertEqual(mod.build_action("exec", "   "), "none")
            self.assertEqual(mod.build_action("raw", "custom:act"), "custom:act")

    def test_bom_corrupt_backup_profile_sanitization_and_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            bom_file = tdir / "bom.toml"
            text = self.linux_cfg.dumps_config(self.linux_cfg.default_config())
            bom_file.write_bytes(b"\xef\xbb\xbf" + text.encode("utf-8"))

            from_linux = self.linux_cfg.load_config_file(bom_file)
            win_file = tdir / "win.toml"
            win_file.write_text(self.win_cfg.dumps_config(from_linux), encoding="utf-8")
            from_win = self.win_cfg.load_config_file(win_file)
            back_linux = self.linux_cfg.normalize(from_win)
            self.assertEqual(back_linux["keymap"], self.linux_cfg.DEFAULT_KEYMAP)
            self.assertEqual(len(back_linux["modes"]), len(from_linux["modes"]))

            for mod in (self.linux_cfg, self.win_cfg):
                self.assertEqual(mod.sanitize_profile_name(' ../bad:name*"? '), "bad name")
                self.assertEqual(len(mod.sanitize_profile_name("a" * 100)), 64)

            corrupt = tdir / "config.toml"
            corrupt.write_text("[settings\nbroken", encoding="utf-8")
            with patch.object(self.linux_cfg, "CONFIG_DIR", tdir), \
                 patch.object(self.linux_cfg, "CONFIG_PATH", corrupt):
                cfg, err = self.linux_cfg.load_config_safe()
                self.assertIsNotNone(err)
                self.assertEqual(cfg["settings"]["default_mode"], "media")
                bak = self.linux_cfg.backup_corrupt_config()
                self.assertIsNotNone(bak)
                assert bak is not None
                self.assertTrue(bak.exists())
                self.assertEqual(bak.read_text(encoding="utf-8"), "[settings\nbroken")

    def test_linux_ipc_queue_and_legacy_cmd_path(self):
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            cmd_dir = tdir / "cmds"
            cmd_path = tdir / "cmd.json"
            with patch.object(self.linux_cfg, "CMD_DIR", cmd_dir), \
                 patch.object(self.linux_cfg, "CMD_PATH", cmd_path):
                cmd_path.write_text(json.dumps({"cmd": "prev_mode"}), encoding="utf-8")
                self.linux_cfg.send_cmd({"cmd": "next_mode"})
                self.linux_cfg.send_cmd({"cmd": "set_mode", "mode_id": "game"})
                cmds = self.linux_cfg.pop_cmds()
                self.assertEqual([c["cmd"] for c in cmds], ["prev_mode", "next_mode", "set_mode"])
                self.assertEqual(self.linux_cfg.pop_cmds(), [])
                self.assertFalse(cmd_path.exists())

    def test_duplicate_btn_touch_and_forbidden_mode_button_auto_repair(self):
        broken = {
            "settings": {"mode_button": "BTN_TOUCH", "default_mode": "media"},
            "keymap": {
                "up": "BTN_TOUCH",
                "left": "BTN_TOOL_FINGER",
                "center": "KEY_PLAYPAUSE",
                "right": "BTN_TOUCH",
                "down": "BTN_TOUCH",
                "power": "KEY_POWER",
                "camera": "KEY_CAMERA",
            },
            "buttons": {"BTN_TOUCH": "Вверх", "BTN_TOOL_FINGER": "Влево", "KEY_PLAYPAUSE": "Центр (♡)"},
            "modes": [
                {
                    "id": "media",
                    "name": "Медиа",
                    "icon": "audio-headphones-symbolic",
                    "buttons": {"BTN_TOUCH": "scroll:up:1", "KEY_PLAYPAUSE": "media_play_pause"},
                }
            ],
        }
        for mod in (self.linux_cfg, self.win_cfg):
            repaired = mod.normalize(broken)
            km = repaired["keymap"]
            self.assertEqual(km["up"], "TLX1_UP")
            self.assertEqual(km["left"], "TLX1_LEFT")
            self.assertEqual(km["right"], "TLX1_RIGHT")
            self.assertEqual(km["down"], "TLX1_DOWN")
            self.assertEqual(km["center"], "KEY_PLAYPAUSE")
            self.assertEqual(km["camera"], "KEY_CAMERA")
            self.assertEqual(repaired["settings"]["mode_button"], "KEY_NEXTSONG")
            self.assertNotIn("BTN_TOUCH", repaired["buttons"])
            self.assertNotIn("BTN_TOOL_FINGER", repaired["buttons"])
            btns = repaired["modes"][0]["buttons"]
            self.assertEqual(btns["TLX1_UP"], "volume_up")
            self.assertEqual(btns["TLX1_DOWN"], "volume_down")
            self.assertEqual(btns["TLX1_LEFT"], "media_prev")
            self.assertEqual(btns["TLX1_RIGHT"], "media_next")
            self.assertEqual(btns["KEY_PLAYPAUSE"], "media_play_pause")

        # BTN_TOOL_FINGER as mode_button also resets to KEY_NEXTSONG
        for mod in (self.linux_cfg, self.win_cfg):
            c2 = mod.normalize({"settings": {"mode_button": "BTN_TOOL_FINGER"}})
            self.assertEqual(c2["settings"]["mode_button"], "KEY_NEXTSONG")
            c3 = mod.normalize({"settings": {"mode_button": "BTN_TLX1_RIGHT"}})
            self.assertEqual(c3["settings"]["mode_button"], "TLX1_RIGHT")


@unittest.skipUnless(sys.platform != "win32", "Linux-only daemon tests (uses fcntl/grp/pwd)")
class LinuxRingDaemonTests(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.tdir = Path(self.td.name)
        self.fake_evdev = _make_fake_evdev()
        self.orig_evdev = sys.modules.get("evdev")
        self.orig_config = sys.modules.get("config")
        sys.modules["evdev"] = self.fake_evdev

        self.cfg_mod = _load_module("config", ROOT / "linux" / "config.py")
        self.cfg_mod.CONFIG_DIR = self.tdir
        self.cfg_mod.CONFIG_PATH = self.tdir / "config.toml"
        self.cfg_mod.RUNTIME_DIR = self.tdir / "run"
        self.cfg_mod.STATE_PATH = self.cfg_mod.RUNTIME_DIR / "state.json"
        self.cfg_mod.CMD_PATH = self.cfg_mod.RUNTIME_DIR / "cmd.json"
        self.cfg_mod.CMD_DIR = self.cfg_mod.RUNTIME_DIR / "cmds"
        self.cfg_mod.LOCK_PATH = self.cfg_mod.RUNTIME_DIR / "daemon.lock"
        self.cfg_mod.save_config(self.cfg_mod.default_config())

        self.ringd = _load_module("tlx1_ringd", ROOT / "linux" / "ringd.py")
        self.ec = self.fake_evdev.ecodes
        buf = io.StringIO()
        with redirect_stderr(buf):
            self.daemon = self.ringd.RingDaemon()
        self.daemon.have_wpctl = False
        self.daemon.have_pactl = False
        self.daemon.have_qs = False
        self.daemon.have_notify_send = False
        self.daemon.have_hyprctl = False

    def tearDown(self):
        if self.orig_evdev is None:
            sys.modules.pop("evdev", None)
        else:
            sys.modules["evdev"] = self.orig_evdev
        if self.orig_config is None:
            sys.modules.pop("config", None)
        else:
            sys.modules["config"] = self.orig_config
        self.td.cleanup()

    def _dev_info(self, fd=10, role="keys", has_hires_v=False, has_hires_h=False):
        dev = self.fake_evdev.InputDevice(f"/dev/input/event{fd}")
        dev.fd = fd
        info = {
            "dev": dev,
            "role": role,
            "name": "TL-X1",
            "ident": (1, fd),
            "has_hires_wheel": has_hires_v,
            "has_hires_hwheel": has_hires_h,
        }
        self.daemon.devices[fd] = info
        self.daemon.tracked.add((1, fd))
        return info

    def test_uinput_mouse_has_no_pointer_xy_or_abs(self):
        ev = self.daemon.uinput_mouse.events
        self.assertIn(self.ec.EV_KEY, ev)
        self.assertIn(self.ec.EV_REL, ev)
        self.assertEqual(len(ev), 2)
        self.assertEqual(
            set(ev[self.ec.EV_REL]),
            {
                self.ec.REL_WHEEL,
                self.ec.REL_HWHEEL,
                self.ec.REL_WHEEL_HI_RES,
                self.ec.REL_HWHEEL_HI_RES,
            },
        )

    def test_self_device_and_role_filtering(self):
        self_dev = SimpleNamespace(
            phys="ring-remote/keyboard",
            name="TL-X1 fake",
            info=SimpleNamespace(vendor=0x1209, product=0x5252),
            capabilities=lambda absinfo=False: {self.ec.EV_KEY: [self.ec.KEY_A]},
        )
        self.assertTrue(self.daemon._is_self_device(self_dev))
        self.assertIsNone(self.daemon._ring_role(self_dev))

        abs_only = SimpleNamespace(
            phys="bt/tlx1",
            name="TL-X1",
            info=SimpleNamespace(vendor=1, product=2),
            capabilities=lambda absinfo=False: {3: [0, 1]},  # EV_ABS only
        )
        self.assertIsNone(self.daemon._ring_role(abs_only))

        hid_ptr_dev = SimpleNamespace(
            phys="bt/tlx1",
            name="TL-X1 Pointer",
            info=SimpleNamespace(vendor=1, product=2),
            capabilities=lambda absinfo=False: {self.ec.EV_KEY: [330], 3: [0, 1]},
        )
        self.assertEqual(self.daemon._ring_role(hid_ptr_dev), "hid_pointer")

        hid_mt_dev = SimpleNamespace(
            phys="bt/tlx1",
            name="TL-X1 Touch",
            info=SimpleNamespace(vendor=1, product=2),
            capabilities=lambda absinfo=False: {self.ec.EV_KEY: [330], 3: [53, 54]},
        )
        self.assertEqual(self.daemon._ring_role(hid_mt_dev), "hid_pointer")

        keys_dev = SimpleNamespace(
            phys="bt/tlx1",
            name="TL-X1 Consumer Control",
            info=SimpleNamespace(vendor=1, product=2),
            capabilities=lambda absinfo=False: {self.ec.EV_KEY: [self.ec.KEY_VOLUMEUP]},
        )
        self.assertEqual(self.daemon._ring_role(keys_dev), "keys")

        wheel_dev = SimpleNamespace(
            phys="bt/tlx1",
            name="TL-X1 Mouse",
            info=SimpleNamespace(vendor=1, product=2),
            capabilities=lambda absinfo=False: {self.ec.EV_REL: [self.ec.REL_WHEEL]},
        )
        self.assertEqual(self.daemon._ring_role(wheel_dev), "wheel")

        other_dev = SimpleNamespace(
            phys="usb/kbd",
            name="Logitech Keyboard",
            info=SimpleNamespace(vendor=1, product=2),
            capabilities=lambda absinfo=False: {self.ec.EV_KEY: [self.ec.KEY_A]},
        )
        self.assertIsNone(self.daemon._ring_role(other_dev))

        tlx1_variants = SimpleNamespace(
            phys="bt/tlx1",
            name="BLE TLX1 Remote",
            info=SimpleNamespace(vendor=1, product=2),
            capabilities=lambda absinfo=False: {self.ec.EV_KEY: [self.ec.KEY_VOLUMEUP]},
        )
        self.assertEqual(self.daemon._ring_role(tlx1_variants), "keys")
        self.assertTrue(self.daemon._matches_prefix("tl-x1 shutter"))
        self.assertFalse(self.daemon._matches_prefix("Logitech MX Keys"))

    def test_handle_rel_hires_no_double_count_and_per_fd_detent(self):
        info_a = self._dev_info(fd=10, role="wheel", has_hires_v=True)
        info_b = self._dev_info(fd=11, role="wheel", has_hires_v=True)

        # Low-res REL_WHEEL must be ignored when HI_RES is present
        self.daemon.handle_rel(SimpleNamespace(code=self.ec.REL_WHEEL, value=1), info_a)
        self.assertEqual(self.daemon.uinput_mouse.writes, [])

        # Accumulate 60 + 60 per-fd; only fd 10 hits detent (120)
        self.daemon.handle_rel(SimpleNamespace(code=self.ec.REL_WHEEL_HI_RES, value=60), info_a)
        self.daemon.handle_rel(SimpleNamespace(code=self.ec.REL_WHEEL_HI_RES, value=60), info_b)
        self.assertEqual(self.daemon.wheel_detent_y[10], 60)
        self.assertEqual(self.daemon.wheel_detent_y[11], 60)
        self.assertFalse(any(c == self.ec.REL_WHEEL for _, c, _ in self.daemon.uinput_mouse.writes))

        self.daemon.handle_rel(SimpleNamespace(code=self.ec.REL_WHEEL_HI_RES, value=60), info_a)
        self.assertEqual(self.daemon.wheel_detent_y[10], 0)
        self.assertTrue(any(c == self.ec.REL_WHEEL and v == 1 for _, c, v in self.daemon.uinput_mouse.writes))

    def test_button_state_machine_repeat_mode_hold_and_learn(self):
        info = self._dev_info(fd=10, role="keys")
        actions: list[str] = []
        self.daemon.perform = actions.append  # type: ignore[method-assign]

        # Normal button press fires immediately and ignores val==2 autorepeat
        self.daemon.handle_button(info, self.ec.KEY_VOLUMEUP, 1, 1.0)
        self.daemon.handle_button(info, self.ec.KEY_VOLUMEUP, 2, 1.1)
        self.assertEqual(actions, ["volume_up"])

        # Timer triggers repeat after REPEAT_DELAY
        self.daemon.process_timers(1.0 + self.ringd.REPEAT_DELAY + 0.01)
        self.assertEqual(actions, ["volume_up", "volume_up"])

        # Release cancels repeat
        self.daemon.handle_button(info, self.ec.KEY_VOLUMEUP, 0, 1.5)
        self.daemon.process_timers(2.5)
        self.assertEqual(len(actions), 2)

        # Short press on mode_button runs mapped action on release
        actions.clear()
        self.daemon.handle_button(info, self.ec.KEY_NEXTSONG, 1, 3.0)
        self.assertEqual(actions, [])
        self.daemon.handle_button(info, self.ec.KEY_NEXTSONG, 0, 3.2)
        self.assertEqual(actions, ["media_next"])

        # Hold on mode_button switches mode and suppresses short-press action on release
        actions.clear()
        self.daemon.handle_button(info, self.ec.KEY_NEXTSONG, 1, 4.0)
        self.daemon.process_timers(4.8)
        self.assertEqual(actions, ["mode:next"])
        self.daemon.handle_button(info, self.ec.KEY_NEXTSONG, 0, 5.0)
        self.assertEqual(actions, ["mode:next"])

        # Learn mode captures next button press
        self.daemon.learn_until = 6.0 + self.ringd.LEARN_TIMEOUT
        self.daemon.handle_button(info, self.ec.KEY_CAMERA, 1, 6.5)
        self.assertEqual(self.daemon.learned_key, "KEY_CAMERA")
        self.assertEqual(self.daemon.learned_seq, 1)
        self.assertEqual(self.daemon.learn_until, 0.0)

        # Learn timeout clears learn_until cleanly
        self.daemon.learn_until = 10.0
        self.daemon.process_timers(10.0)
        self.assertEqual(self.daemon.learn_until, 0.0)
        self.assertIn("истекло", self.daemon.last_event)

    def test_syn_dropped_and_drop_device_clear_only_target_fd(self):
        info_a = self._dev_info(fd=10, role="wheel", has_hires_v=True)
        info_b = self._dev_info(fd=11, role="wheel", has_hires_v=True)
        self.daemon.btn[(10, self.ec.KEY_VOLUMEUP)] = {"t0": 1.0}
        self.daemon.btn[(11, self.ec.KEY_VOLUMEDOWN)] = {"t0": 1.0}
        self.daemon.wheel_detent_y[10] = 80
        self.daemon.wheel_detent_y[11] = 40

        syn_dropped = SimpleNamespace(type=self.ec.EV_SYN, code=self.ec.SYN_DROPPED, value=0)
        with redirect_stderr(io.StringIO()):
            self.daemon.handle_event(info_a, syn_dropped, 2.0)

        self.assertNotIn((10, self.ec.KEY_VOLUMEUP), self.daemon.btn)
        self.assertNotIn(10, self.daemon.wheel_detent_y)
        self.assertIn((11, self.ec.KEY_VOLUMEDOWN), self.daemon.btn)
        self.assertEqual(self.daemon.wheel_detent_y[11], 40)

        with redirect_stderr(io.StringIO()):
            self.daemon.drop_device(11)
        self.assertNotIn((11, self.ec.KEY_VOLUMEDOWN), self.daemon.btn)
        self.assertNotIn(11, self.daemon.wheel_detent_y)
        self.assertTrue(info_b["dev"].closed)
        self.assertNotIn((1, 11), self.daemon.tracked)

    def test_held_counts_refcount_and_shutdown_cleanup(self):
        self.daemon._ui_key_press([self.ec.KEY_A], hold=0.05)
        self.daemon._ui_key_press([self.ec.KEY_A], hold=0.05)
        self.assertEqual(self.daemon._held_counts[self.ec.KEY_A], 2)

        self.daemon._flush_releases([self.ec.KEY_A])
        self.assertEqual(self.daemon._held_counts[self.ec.KEY_A], 1)
        self.assertFalse(any(c == self.ec.KEY_A and v == 0 for _, c, v in self.daemon.uinput_kbd.writes))

        self.daemon.write_state(force=True)
        self.assertTrue(self.cfg_mod.STATE_PATH.exists())
        with redirect_stderr(io.StringIO()):
            self.daemon.shutdown()
        self.assertEqual(self.daemon._held_counts, {})
        self.assertTrue(any(c == self.ec.KEY_A and v == 0 for _, c, v in self.daemon.uinput_kbd.writes))
        self.assertTrue(self.daemon.uinput_kbd.closed)
        self.assertTrue(self.daemon.uinput_mouse.closed)
        self.assertFalse(self.cfg_mod.STATE_PATH.exists())

    def test_reload_keeps_previous_config_on_corrupt_toml(self):
        original_mode = self.daemon.current_mode()["id"]
        self.cfg_mod.CONFIG_PATH.write_text("[settings\ninvalid", encoding="utf-8")
        self.daemon.force_reload = True
        with redirect_stderr(io.StringIO()):
            self.daemon.reload_if_needed()
        self.assertEqual(self.daemon.current_mode()["id"], original_mode)
        self.assertTrue(self.daemon.last_error)

    def test_empty_and_unknown_actions_log_without_crashing(self):
        buf = io.StringIO()
        with redirect_stderr(buf):
            self.daemon.perform("exec:   ")
            self.daemon.perform("app:")
            self.daemon.perform("url:")
            self.daemon.perform("key:KEY_DOES_NOT_EXIST")
            self.daemon.perform("scroll:diagonal:3")
            self.daemon.perform("unknown:thing")
        out = buf.getvalue()
        self.assertIn("exec: пустая команда", out)
        self.assertIn("app: пустое имя", out)
        self.assertIn("url: пустой адрес", out)
        self.assertIn("неизвестные клавиши", out)
        self.assertIn("неверное направление", out)
        self.assertIn("неизвестное действие", out)

    def test_uinput_permission_error_resilience(self):
        with patch.object(
            self.ringd,
            "UInput",
            side_effect=PermissionError("Permission denied: '/dev/uinput'"),
        ):
            with redirect_stderr(io.StringIO()):
                d = self.ringd.RingDaemon()
            self.assertIsNone(d.uinput_kbd)
            self.assertIsNone(d.uinput_mouse)
            self.assertIn("uinput", d.last_error.lower())
            # Must not crash when emitting keys/wheels or shutting down without uinput
            d._ui_key_press([self.ec.KEY_A], hold=0.01)
            d._flush_releases([self.ec.KEY_A])
            d._emit_wheel(self.ec.REL_WHEEL, 1)
            with redirect_stderr(io.StringIO()):
                d.shutdown()

    def test_custom_device_match_min_len_and_scan_drops_unmatched(self):
        self.assertFalse(self.daemon._matches_prefix("AB Shutter3"))
        # Shorter than 3 characters must be ignored
        self.daemon.cfg["settings"]["device_match"] = "AB"
        self.assertFalse(self.daemon._matches_prefix("AB Shutter3"))
        self.daemon.cfg["settings"]["device_match"] = "AB "
        self.assertFalse(self.daemon._matches_prefix("AB Shutter3"))
        # >= 3 characters matches
        self.daemon.cfg["settings"]["device_match"] = "AB Shutter3"
        self.assertTrue(self.daemon._matches_prefix("AB Shutter3"))
        self.assertTrue(self.daemon._matches_prefix("ab shutter3 remote"))
        self.assertFalse(self.daemon._matches_prefix("Logitech MX Keys"))

        # scan() drops previously connected device if it stops matching device_match
        info = self._dev_info(fd=31, role="keys")
        info["name"] = "Custom Remote"
        self.daemon.cfg["settings"]["device_match"] = "Custom Remote"
        self.assertTrue(self.daemon._matches_prefix(info["name"]))
        self.daemon.cfg["settings"]["device_match"] = ""
        with patch.object(self.daemon, "_ring_event_paths", return_value=[]), redirect_stderr(io.StringIO()):
            self.daemon.scan(5.0)
        self.assertNotIn(31, self.daemon.devices)
        self.assertTrue(info["dev"].closed)

    def test_reload_preserves_uinput_and_input_errors_and_hypr_checks_signature(self):
        # Reloading valid config must not erase active /dev/uinput or /dev/input errors
        for err in (
            "Нет доступа к /dev/uinput (Permission denied)",
            "Нет доступа к /dev/input/event5 (Permission denied)",
            "Не удалось захватить TL-X1: busy",
        ):
            self.daemon.last_error = err
            self.daemon.force_reload = True
            with redirect_stderr(io.StringIO()):
                self.daemon.reload_if_needed()
            self.assertEqual(self.daemon.last_error, err)

        # _hypr() checks HYPRLAND_INSTANCE_SIGNATURE and skips hyprctl if absent
        self.daemon.have_hyprctl = True
        self.daemon.env = {}
        with patch.object(self.daemon, "_action_env", return_value={}), \
             patch.object(self.ringd.subprocess, "run") as m_run:
            self.assertFalse(self.daemon._hypr("hl.dsp.window.close()"))
            m_run.assert_not_called()

    def test_hid_pointer_all_directions_instant_trigger_and_invert(self):
        info = self._dev_info(fd=20, role="hid_pointer")
        info["has_mt"] = False
        actions: list[str] = []
        self.daemon.perform = actions.append  # type: ignore[method-assign]

        # Default mapping: dx<0 -> TLX1_RIGHT, dx>0 -> TLX1_LEFT, dy<0 -> TLX1_DOWN, dy>0 -> TLX1_UP
        # Trigger MUST fire IMMEDIATELY when exceeding hid_threshold (50), BEFORE BTN_TOUCH=0!
        cases = [
            (0, 80, "TLX1_UP", "volume_up"),
            (0, -80, "TLX1_DOWN", "volume_down"),
            (80, 0, "TLX1_LEFT", "media_prev"),
            (-80, 0, "TLX1_RIGHT", "media_next"),
        ]
        t = 1.0
        for dx, dy, exp_key, exp_act in cases:
            actions.clear()
            self.daemon.learn_until = t + 5.0
            with redirect_stderr(io.StringIO()):
                self.daemon.handle_event(info, SimpleNamespace(type=self.ec.EV_KEY, code=330, value=1), t)
                self.daemon.handle_event(info, SimpleNamespace(type=3, code=0, value=500), t + 0.01)
                self.daemon.handle_event(info, SimpleNamespace(type=3, code=1, value=500), t + 0.01)
                self.daemon.handle_event(info, SimpleNamespace(type=3, code=0, value=500 + dx), t + 0.02)
                self.daemon.handle_event(info, SimpleNamespace(type=3, code=1, value=500 + dy), t + 0.02)
            # Instantaneous learn BEFORE release
            self.assertEqual(self.daemon.learned_key, exp_key)
            self.assertEqual(self.daemon.learn_until, 0.0)
            self.daemon.handle_event(info, SimpleNamespace(type=self.ec.EV_KEY, code=330, value=0), t + 0.05)

            # Action test: note TLX1_RIGHT falls back to keymap["right"] = KEY_NEXTSONG (mode_button!),
            # so non-mode directions fire on press BEFORE release while mode_button fires on short release.
            with redirect_stderr(io.StringIO()):
                self.daemon.handle_event(info, SimpleNamespace(type=self.ec.EV_KEY, code=330, value=1), t + 0.2)
                self.daemon.handle_event(info, SimpleNamespace(type=3, code=0, value=500), t + 0.21)
                self.daemon.handle_event(info, SimpleNamespace(type=3, code=1, value=500), t + 0.21)
                self.daemon.handle_event(info, SimpleNamespace(type=3, code=0, value=500 + dx), t + 0.22)
                self.daemon.handle_event(info, SimpleNamespace(type=3, code=1, value=500 + dy), t + 0.22)
                if exp_key != "TLX1_RIGHT":
                    self.assertEqual(actions, [exp_act])
                else:
                    self.assertEqual(actions, [])
                self.daemon.handle_event(info, SimpleNamespace(type=self.ec.EV_KEY, code=330, value=0), t + 0.25)
                self.assertEqual(actions, [exp_act])
            t += 1.0

        # Invert flags reverse X and Y signs
        self.daemon.cfg["settings"]["hid_invert_x"] = True
        self.daemon.cfg["settings"]["hid_invert_y"] = True
        self.daemon.learned_key = ""
        self.daemon.learn_until = 30.0
        with redirect_stderr(io.StringIO()):
            self.daemon.handle_event(info, SimpleNamespace(type=self.ec.EV_KEY, code=330, value=1), 20.0)
            self.daemon.handle_event(info, SimpleNamespace(type=3, code=0, value=500), 20.01)
            self.daemon.handle_event(info, SimpleNamespace(type=3, code=1, value=500), 20.01)
            self.daemon.handle_event(info, SimpleNamespace(type=3, code=1, value=420), 20.02)  # dy=-80 inverted -> TLX1_UP
        self.assertEqual(self.daemon.learned_key, "TLX1_UP")
        self.daemon.handle_event(info, SimpleNamespace(type=self.ec.EV_KEY, code=330, value=0), 20.05)

    def test_hid_pointer_center_zero_reset_has_mt_and_syn_dropped(self):
        info = self._dev_info(fd=21, role="hid_pointer")
        info["has_mt"] = True
        actions: list[str] = []
        self.daemon.perform = actions.append  # type: ignore[method-assign]

        # Explicit bind overrides fallback slot
        self.daemon.current_mode()["buttons"]["TLX1_CENTER"] = "window:close"
        # has_mt=True: ABS_X/Y (code 0/1) with huge jump MUST be ignored; ABS_MT_POSITION_X/Y (53/54) + reset to 0 on release -> TLX1_CENTER
        with redirect_stderr(io.StringIO()):
            self.daemon.handle_event(info, SimpleNamespace(type=3, code=57, value=1), 1.0)
            self.daemon.handle_event(info, SimpleNamespace(type=3, code=53, value=2000), 1.0)
            self.daemon.handle_event(info, SimpleNamespace(type=3, code=54, value=2000), 1.0)
            self.daemon.handle_event(info, SimpleNamespace(type=3, code=0, value=100), 1.0)  # ignored ABS_X
            self.daemon.handle_event(info, SimpleNamespace(type=self.ec.EV_KEY, code=330, value=1), 1.0)
            self.daemon.handle_event(info, SimpleNamespace(type=self.ec.EV_SYN, code=0, value=0), 1.0)

            self.daemon.handle_event(info, SimpleNamespace(type=3, code=53, value=2010), 1.02)
            self.daemon.handle_event(info, SimpleNamespace(type=3, code=54, value=1990), 1.02)
            self.daemon.handle_event(info, SimpleNamespace(type=3, code=0, value=4000), 1.02)  # ignored ABS_X
            self.daemon.handle_event(info, SimpleNamespace(type=self.ec.EV_SYN, code=0, value=0), 1.02)

            # Release frame resets coords to (0, 0) BEFORE BTN_TOUCH=0 / TRACKING_ID=-1
            self.daemon.handle_event(info, SimpleNamespace(type=3, code=53, value=0), 1.05)
            self.daemon.handle_event(info, SimpleNamespace(type=3, code=54, value=0), 1.05)
            self.daemon.handle_event(info, SimpleNamespace(type=3, code=57, value=-1), 1.05)
            self.daemon.handle_event(info, SimpleNamespace(type=self.ec.EV_KEY, code=330, value=0), 1.05)
            self.daemon.handle_event(info, SimpleNamespace(type=self.ec.EV_SYN, code=0, value=0), 1.05)
        self.assertEqual(actions, ["window:close"])

        # Removing explicit bind falls back to keymap["center"] -> media_play_pause
        del self.daemon.current_mode()["buttons"]["TLX1_CENTER"]
        actions.clear()
        with redirect_stderr(io.StringIO()):
            self.daemon.handle_event(info, SimpleNamespace(type=self.ec.EV_KEY, code=272, value=1), 2.0)  # BTN_LEFT
            self.daemon.handle_event(info, SimpleNamespace(type=3, code=53, value=1000), 2.01)
            self.daemon.handle_event(info, SimpleNamespace(type=3, code=54, value=1000), 2.01)
            self.daemon.handle_event(info, SimpleNamespace(type=self.ec.EV_KEY, code=272, value=0), 2.05)
        self.assertEqual(actions, ["media_play_pause"])

        # Raw BTN_TOUCH / BTN_LEFT / BTN_TOOL_FINGER never enter learn mode on keys OR hid_pointer
        keys_info = self._dev_info(fd=25, role="keys")
        self.daemon.learned_key = ""
        self.daemon.learn_until = 10.0
        with redirect_stderr(io.StringIO()):
            self.daemon.handle_event(info, SimpleNamespace(type=self.ec.EV_KEY, code=330, value=1), 3.0)
            self.assertEqual(self.daemon.learned_key, "")
            self.daemon.handle_event(keys_info, SimpleNamespace(type=self.ec.EV_KEY, code=325, value=1), 3.1)  # BTN_TOOL_FINGER
            self.assertEqual(self.daemon.learned_key, "")
            self.daemon.handle_event(info, SimpleNamespace(type=self.ec.EV_SYN, code=self.ec.SYN_DROPPED, value=0), 3.2)
            self.assertNotIn(21, self.daemon._hid_ptr)

    def test_hid_pointer_mode_button_hold_and_syn_dropped(self):
        info = self._dev_info(fd=22, role="hid_pointer")
        info["has_mt"] = False
        actions: list[str] = []
        self.daemon.perform = actions.append  # type: ignore[method-assign]
        self.daemon.cfg["settings"]["mode_button"] = "TLX1_RIGHT"
        self.daemon.cfg["settings"]["hold_ms"] = 600

        with redirect_stderr(io.StringIO()):
            self.daemon.handle_event(info, SimpleNamespace(type=self.ec.EV_KEY, code=330, value=1), 1.0)
            self.daemon.handle_event(info, SimpleNamespace(type=3, code=0, value=500), 1.0)
            self.daemon.handle_event(info, SimpleNamespace(type=3, code=0, value=400), 1.02)  # dx=-100 -> TLX1_RIGHT
            self.assertEqual(actions, [])  # mode_button waits for hold or release
            self.daemon.process_timers(1.70)  # >= 600ms while still held!
            self.assertEqual(actions, ["mode:next"])
            self.daemon.handle_event(info, SimpleNamespace(type=self.ec.EV_KEY, code=330, value=0), 1.80)
            self.assertEqual(actions, ["mode:next"])  # release does NOT trigger short action after hold

    def test_hid_pointer_fallback_none_explicit_mode_btn_and_no_btn_timeout(self):
        info = self._dev_info(fd=24, role="hid_pointer")
        info["has_mt"] = False
        actions: list[str] = []
        self.daemon.perform = actions.append  # type: ignore[method-assign]

        # Explicit "TLX1_UP": "none" still falls back to keymap["up"] ("volume_up")
        self.daemon.current_mode()["buttons"]["TLX1_UP"] = "none"
        with redirect_stderr(io.StringIO()):
            self.daemon.handle_event(info, SimpleNamespace(type=self.ec.EV_KEY, code=330, value=1), 1.0)
            self.daemon.handle_event(info, SimpleNamespace(type=3, code=1, value=500), 1.0)
            self.daemon.handle_event(info, SimpleNamespace(type=3, code=1, value=580), 1.01)  # dy=+80 -> TLX1_UP
            self.assertEqual(actions, ["volume_up"])
            self.daemon.handle_event(info, SimpleNamespace(type=self.ec.EV_KEY, code=330, value=0), 1.05)

        # Explicit TLX1_RIGHT bind still honors mode_button = KEY_NEXTSONG (keymap["right"]) on hold
        actions.clear()
        self.daemon.cfg["settings"]["mode_button"] = "KEY_NEXTSONG"
        self.daemon.cfg["settings"]["hold_ms"] = 500
        self.daemon.current_mode()["buttons"]["TLX1_RIGHT"] = "window:next"
        with redirect_stderr(io.StringIO()):
            self.daemon.handle_event(info, SimpleNamespace(type=self.ec.EV_KEY, code=330, value=1), 2.0)
            self.daemon.handle_event(info, SimpleNamespace(type=3, code=0, value=500), 2.0)
            self.daemon.handle_event(info, SimpleNamespace(type=3, code=0, value=400), 2.01)  # dx=-100 -> TLX1_RIGHT
            self.assertEqual(actions, [])
            self.daemon.process_timers(2.6)
            self.assertEqual(actions, ["mode:next"])
            self.daemon.handle_event(info, SimpleNamespace(type=self.ec.EV_KEY, code=330, value=0), 2.7)
            self.assertEqual(actions, ["mode:next"])

        # Buttonless ABS-only HID bursts (has_hid_btn=False) open without BTN_TOUCH and finalize on timeout
        actions.clear()
        info_nobtn = self._dev_info(fd=26, role="hid_pointer")
        info_nobtn["has_mt"] = False
        info_nobtn["has_hid_btn"] = False
        with redirect_stderr(io.StringIO()):
            self.daemon.handle_event(info_nobtn, SimpleNamespace(type=3, code=0, value=1000), 5.0)
            self.daemon.handle_event(info_nobtn, SimpleNamespace(type=3, code=1, value=1000), 5.0)
            self.daemon.process_timers(5.25)  # >= NO_BTN_HID_TIMEOUT
        self.assertEqual(actions, ["media_play_pause"])

    def test_msc_scan_disambiguates_unknown_keys(self):
        info = self._dev_info(fd=23, role="keys")
        results = []
        with redirect_stderr(io.StringIO()):
            for idx, scan in enumerate((0x101, 0x102), start=1):
                self.daemon.learn_until = float(idx) + 5.0
                self.daemon.handle_event(info, SimpleNamespace(type=4, code=4, value=scan), float(idx))
                self.daemon.handle_event(info, SimpleNamespace(type=self.ec.EV_KEY, code=240, value=1), float(idx) + 0.01)
                results.append(self.daemon.learned_key)
                self.daemon.handle_event(info, SimpleNamespace(type=self.ec.EV_KEY, code=240, value=0), float(idx) + 0.05)
        self.assertEqual(results, ["KEY_SCAN_0101", "KEY_SCAN_0102"])

        # Verify resolved name stays pinned in self.btn across release for mode_button
        actions = []
        self.daemon.perform = actions.append  # type: ignore[method-assign]
        self.daemon.cfg["settings"]["mode_button"] = "KEY_SCAN_0202"
        self.daemon.current_mode()["buttons"]["KEY_SCAN_0202"] = "media_next"
        with redirect_stderr(io.StringIO()):
            self.daemon.handle_event(info, SimpleNamespace(type=4, code=4, value=0x202), 10.0)
            self.daemon.handle_event(info, SimpleNamespace(type=self.ec.EV_KEY, code=240, value=1), 10.01)
            self.daemon.handle_event(info, SimpleNamespace(type=self.ec.EV_KEY, code=240, value=0), 10.10)
        self.assertEqual(actions, ["media_next"])


class WindowsServiceTests(unittest.TestCase):
    def setUp(self):
        self.orig_config = sys.modules.get("config")
        self.orig_win_input = sys.modules.get("win_input")
        self.cfg_mod = _load_module("config", ROOT / "windows" / "config.py")
        self.fake_wi = _make_fake_win_input()
        sys.modules["win_input"] = self.fake_wi
        self.svc_mod = _load_module("tlx1_win_service", ROOT / "windows" / "service.py")
        self.svc = self.svc_mod.WindowsRingService(self.cfg_mod.default_config())

    def tearDown(self):
        if self.orig_config is None:
            sys.modules.pop("config", None)
        else:
            sys.modules["config"] = self.orig_config
        if self.orig_win_input is None:
            sys.modules.pop("win_input", None)
        else:
            sys.modules["win_input"] = self.orig_win_input

    def test_passthrough_and_interception(self):
        self.assertFalse(self.svc._on_key_event("KEY_A", True))
        with patch.object(self.svc, "perform") as perf:
            self.assertTrue(self.svc._on_key_event("KEY_VOLUMEUP", True))
            self.assertTrue(self.svc._on_key_event("KEY_VOLUMEUP", False))
            time.sleep(0.05)
            perf.assert_called_once_with("volume_up")

    def test_mode_button_short_and_hold(self):
        # Short press
        with patch.object(self.svc, "perform") as perf:
            self.assertTrue(self.svc._on_key_event("KEY_NEXTSONG", True))
            self.assertTrue(self.svc._on_key_event("KEY_NEXTSONG", False))
            time.sleep(0.05)
            perf.assert_called_once_with("media_next")

        # Hold fires mode:next via timer loop
        self.svc._running = True
        self.assertTrue(self.svc._on_key_event("KEY_NEXTSONG", True))
        self.svc._pressed["KEY_NEXTSONG"]["t0"] = time.monotonic() - 2.0
        t = self.svc_mod.threading.Thread(target=self.svc._timer_loop, daemon=True)
        t.start()
        time.sleep(0.08)
        self.svc._running = False
        t.join(timeout=1.0)
        self.assertEqual(self.svc.current_mode()["id"], "arrows")

        # Releasing after hold must not fire short action
        with patch.object(self.svc, "perform") as perf:
            self.assertTrue(self.svc._on_key_event("KEY_NEXTSONG", False))
            time.sleep(0.03)
            perf.assert_not_called()

    def test_repeat_and_stuck_key_timeout(self):
        fired: list[str] = []
        self.svc.perform = fired.append  # type: ignore[method-assign]
        now = time.monotonic()
        self.svc._pressed["KEY_VOLUMEUP"] = {
            "t0": now - 0.5,
            "hold_fired": False,
            "repeat_at": now - 0.01,
            "action": "volume_up",
        }
        self.svc._pressed["KEY_VOLUMEDOWN"] = {
            "t0": now - (self.svc_mod.STUCK_KEY_TIMEOUT + 1.0),
            "hold_fired": False,
            "repeat_at": now - 0.01,
            "action": "volume_down",
        }
        self.svc._running = True
        t = self.svc_mod.threading.Thread(target=self.svc._timer_loop, daemon=True)
        t.start()
        time.sleep(0.08)
        self.svc._running = False
        t.join(timeout=1.0)
        self.assertIn("volume_up", fired)
        self.assertNotIn("volume_down", fired)
        self.assertNotIn("KEY_VOLUMEDOWN", self.svc._pressed)

    def test_learn_capture_cancel_and_timeout(self):
        captured: list[str] = []
        self.svc.start_learn(captured.append)
        self.assertTrue(self.svc._on_key_event("KEY_CAMERA", True))
        time.sleep(0.05)
        self.assertEqual(captured, ["KEY_CAMERA"])
        self.assertIsNone(self.svc.learn_callback)

        self.svc.start_learn(captured.append)
        self.svc.cancel_learn()
        self.assertIsNone(self.svc.learn_callback)

        self.svc.start_learn(captured.append)
        self.svc.learn_until = time.monotonic() - 1.0
        self.svc._running = True
        t = self.svc_mod.threading.Thread(target=self.svc._timer_loop, daemon=True)
        t.start()
        time.sleep(0.08)
        self.svc._running = False
        t.join(timeout=1.0)
        self.assertIsNone(self.svc.learn_callback)
        self.assertIn("истекло", self.svc.last_event)

        # Learn mode must capture button even if background interception is paused
        captured.clear()
        self.svc.cfg["settings"]["intercept_enabled"] = False
        self.svc.start_learn(captured.append)
        self.assertTrue(self.svc._on_key_event("KEY_PAUSE", True))
        time.sleep(0.05)
        self.assertEqual(captured, ["KEY_PAUSE"])
        self.assertIsNone(self.svc.learn_callback)

    def test_empty_and_unknown_actions_set_error_event(self):
        self.svc.perform("exec:   ")
        self.assertIn("exec", self.svc.last_event)
        self.svc.perform("app:   ")
        self.assertIn("приложени", self.svc.last_event)
        self.svc.perform("url:   ")
        self.assertIn("URL", self.svc.last_event)
        self.svc.perform("key:KEY_NO_SUCH")
        self.assertIn("KEY_NO_SUCH", self.svc.last_event)

    def test_hook_error_exposed_and_intercept_pause_clears_pressed(self):
        states: list[dict] = []
        self.svc.on_state = states.append
        self.svc._hook.error = "SetWindowsHookExW failed (err=5)"
        self.svc._pressed["KEY_VOLUMEUP"] = {
            "t0": time.monotonic(),
            "hold_fired": False,
            "repeat_at": None,
            "action": "volume_up",
        }
        cfg = self.cfg_mod.default_config()
        cfg["settings"]["intercept_enabled"] = False
        self.svc.update_config(cfg)
        self.assertEqual(self.svc._pressed, {})
        self.assertTrue(states)
        self.assertEqual(states[-1]["error"], "SetWindowsHookExW failed (err=5)")

    def test_burst_event_learns_and_runs_mapped_action(self):
        captured = []
        self.svc.start_learn(captured.append)
        self.svc._on_burst_event("TLX1_UP", "dx=0, dy=-80", 0.12)
        time.sleep(0.05)
        self.assertEqual(captured, ["TLX1_UP"])
        self.assertTrue(self.svc.recent_events)

        cfg = self.cfg_mod.default_config()
        cfg["settings"]["mode_button"] = "SC_1E"
        cfg["keymap"]["up"] = "TLX1_UP"
        cfg["modes"][0]["buttons"]["TLX1_UP"] = "volume_up"
        cfg["settings"]["mouse_decode"] = False
        self.svc.update_config(cfg)
        self.assertEqual(self.svc.cfg["settings"]["mode_button"], "SC_1E")

        with patch.object(self.svc, "perform") as perf:
            self.svc._on_burst_event("TLX1_UP", "dx=0, dy=-80", 0.12)
            time.sleep(0.04)
            perf.assert_not_called()

        cfg["settings"]["mouse_decode"] = True
        self.svc.update_config(cfg)
        with patch.object(self.svc, "perform") as perf:
            self.svc._on_burst_event("TLX1_UP", "dx=0, dy=-80", 0.12)
            time.sleep(0.05)
            perf.assert_called_once_with("volume_up")

        # Fresh default config without explicit TLX1_* bindings falls back to slot action
        fresh_cfg = self.cfg_mod.default_config()
        fresh_cfg["settings"]["mouse_decode"] = True
        self.svc.update_config(fresh_cfg)
        with patch.object(self.svc, "perform") as perf:
            self.svc._on_burst_event("TLX1_DOWN", "dx=0, dy=60", 0.10)
            time.sleep(0.05)
            perf.assert_called_once_with("volume_down")


class WindowsInputModuleTests(unittest.TestCase):
    def setUp(self):
        self.wi = _load_module("tlx1_real_win_input", ROOT / "windows" / "win_input.py")

    def test_vk_mappings_and_hex_resolution(self):
        self.assertEqual(self.wi.VK_TO_KEY[0xB4], "KEY_CAMERA")
        self.assertEqual(self.wi.VK_TO_KEY[0x5F], "KEY_POWER")
        self.assertEqual(self.wi.resolve_vk("KEY_PAUSE"), 0x13)
        self.assertEqual(self.wi.resolve_vk("VK_5D"), 0x5D)
        self.assertTrue(self.wi.is_known_key("VK_AA"))
        self.assertFalse(self.wi.is_known_key("KEY_NO_SUCH"))

    def test_detect_tlx1_devices_hid_variants(self):
        fake_hid = types.ModuleType("hid")
        fake_hid.enumerate = lambda: [
            {"product_string": "Logitech Mouse", "manufacturer_string": "Logitech"},
            {"product_string": "BLE TLX1 Shutter", "manufacturer_string": ""},
            {"product_string": "Consumer Control", "manufacturer_string": "TL-X1 Remote"},
        ]
        orig_hid = sys.modules.get("hid")
        sys.modules["hid"] = fake_hid
        try:
            with patch.object(self.wi, "_detect_bluetooth_connected_tlx1", return_value=[]):
                devs = self.wi.detect_tlx1_devices()
        finally:
            if orig_hid is None:
                sys.modules.pop("hid", None)
            else:
                sys.modules["hid"] = orig_hid
        self.assertEqual(devs, ["BLE TLX1 Shutter", "Consumer Control"])

    def test_hook_key_scancode_fallback_and_pointer_burst(self):
        self.assertEqual(self.wi.resolve_hook_key_name(0x00, 0x1E, 0), "SC_1E")
        self.assertEqual(self.wi.resolve_hook_key_name(0xFF, 0x48, 1), "SC_48_E")
        self.assertEqual(self.wi.resolve_hook_key_name(0xE7, 0x33, 0), "SC_33")
        self.assertEqual(self.wi.resolve_hook_key_name(0xAF, 0x30, 1), "KEY_VOLUMEUP")
        self.assertEqual(self.wi.classify_pointer_burst(0, -80), "TLX1_UP")
        self.assertEqual(self.wi.classify_pointer_burst(0, 80), "TLX1_DOWN")
        self.assertEqual(self.wi.classify_pointer_burst(-80, 0), "TLX1_LEFT")
        self.assertEqual(self.wi.classify_pointer_burst(80, 0), "TLX1_RIGHT")
        self.assertEqual(self.wi.classify_pointer_burst(5, -4), "TLX1_CENTER")

    def test_windows_autostart_command_and_minimize_to_tray_setting(self):
        self.assertEqual(
            self.wi.build_autostart_command(True, r"C:\Apps\TL-X1.exe", r"C:\Apps\main.py"),
            r'"C:\Apps\TL-X1.exe" --tray',
        )
        self.assertEqual(
            self.wi.build_autostart_command(False, r"C:\Py\python.exe", r"C:\App\main.py", pythonw_exists=True),
            r'"C:\Py\pythonw.exe" "C:\App\main.py" --tray',
        )
        self.assertEqual(
            self.wi.build_autostart_command(False, r"C:\Py\python.exe", r"C:\App\main.py", pythonw_exists=False),
            r'"C:\Py\python.exe" "C:\App\main.py" --tray',
        )
        win_cfg = _load_module("tlx1_win_config_bg", ROOT / "windows" / "config.py")
        d = win_cfg.default_config()
        self.assertTrue(d["settings"]["minimize_to_tray"])
        self.assertFalse(win_cfg.normalize({"settings": {"minimize_to_tray": False}})["settings"]["minimize_to_tray"])


class LinuxBackgroundAutostartTests(unittest.TestCase):
    def setUp(self):
        self.linux_cfg = _load_module("tlx1_linux_config_bg", ROOT / "linux" / "config.py")

    def test_xdg_autostart_create_disable_and_system_override(self):
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            xdg_cfg = tdir / "xdg_cfg"
            sys_desktop = tdir / "etc_autostart.desktop"
            with patch.dict(os.environ, {"XDG_CONFIG_HOME": str(xdg_cfg)}), \
                 patch.object(self.linux_cfg, "SYSTEM_AUTOSTART_DESKTOP", sys_desktop):
                self.assertFalse(self.linux_cfg.is_xdg_daemon_autostart_enabled())
                self.assertTrue(self.linux_cfg.set_xdg_daemon_autostart(True, "/usr/bin/ring-remote --daemon"))
                self.assertTrue(self.linux_cfg.is_xdg_daemon_autostart_enabled())
                txt = self.linux_cfg.autostart_desktop_path().read_text(encoding="utf-8")
                self.assertIn("Exec=/usr/bin/ring-remote --daemon", txt)
                self.assertNotIn("Hidden=true", txt)

                # Without system-wide file, disabling unlinks user file
                self.assertTrue(self.linux_cfg.set_xdg_daemon_autostart(False, "/usr/bin/ring-remote --daemon"))
                self.assertFalse(self.linux_cfg.autostart_desktop_path().exists())
                self.assertFalse(self.linux_cfg.is_xdg_daemon_autostart_enabled())

                # With system-wide file, disabling writes Hidden=true override
                sys_desktop.write_text("[Desktop Entry]\n", encoding="utf-8")
                self.assertTrue(self.linux_cfg.is_xdg_daemon_autostart_enabled())
                self.assertTrue(self.linux_cfg.set_xdg_daemon_autostart(False, "/usr/bin/ring-remote --daemon"))
                self.assertTrue(self.linux_cfg.autostart_desktop_path().exists())
                self.assertFalse(self.linux_cfg.is_xdg_daemon_autostart_enabled())


if __name__ == "__main__":
    unittest.main(verbosity=2)

