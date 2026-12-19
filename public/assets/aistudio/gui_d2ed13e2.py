#!/usr/bin/env python3
"""gui.py — монохромный GUI (GTK4 + libadwaita) для 7-кнопочного пульта TL-X1."""
from __future__ import annotations

import shlex
import subprocess
import sys#!/usr/bin/env python3
"""gui.py — монохромный GUI (GTK4 + libadwaita) для 7-кнопочного пульта TL-X1."""
from __future__ import annotations

import shlex
import subprocess
import sys
import threading
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango  # noqa: E402
from evdev import ecodes  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402

KEYSYM_MAP = {
    "space": "KEY_SPACE",
    "Return": "KEY_ENTER",
    "KP_Enter": "KEY_KPENTER",
    "Escape": "KEY_ESC",
    "BackSpace": "KEY_BACKSPACE",
    "Tab": "KEY_TAB",
    "ISO_Left_Tab": "KEY_TAB",
    "Delete": "KEY_DELETE",
    "Insert": "KEY_INSERT",
    "Home": "KEY_HOME",
    "End": "KEY_END",
    "Page_Up": "KEY_PAGEUP",
    "Page_Down": "KEY_PAGEDOWN",
    "Left": "KEY_LEFT",
    "Right": "KEY_RIGHT",
    "Up": "KEY_UP",
    "Down": "KEY_DOWN",
    "minus": "KEY_MINUS",
    "equal": "KEY_EQUAL",
    "bracketleft": "KEY_LEFTBRACE",
    "bracketright": "KEY_RIGHTBRACE",
    "backslash": "KEY_BACKSLASH",
    "semicolon": "KEY_SEMICOLON",
    "apostrophe": "KEY_APOSTROPHE",
    "grave": "KEY_GRAVE",
    "comma": "KEY_COMMA",
    "period": "KEY_DOT",
    "slash": "KEY_SLASH",
    "underscore": "KEY_MINUS",
    "plus": "KEY_EQUAL",
    "braceleft": "KEY_LEFTBRACE",
    "braceright": "KEY_RIGHTBRACE",
    "bar": "KEY_BACKSLASH",
    "colon": "KEY_SEMICOLON",
    "quotedbl": "KEY_APOSTROPHE",
    "asciitilde": "KEY_GRAVE",
    "less": "KEY_COMMA",
    "greater": "KEY_DOT",
    "question": "KEY_SLASH",
    "exclam": "KEY_1",
    "at": "KEY_2",
    "numbersign": "KEY_3",
    "dollar": "KEY_4",
    "percent": "KEY_5",
    "asciicircum": "KEY_6",
    "ampersand": "KEY_7",
    "asterisk": "KEY_8",
    "parenleft": "KEY_9",
    "parenright": "KEY_0",
    "Print": "KEY_SYSRQ",
    "Menu": "KEY_MENU",
    "Caps_Lock": "KEY_CAPSLOCK",
    "KP_0": "KEY_KP0",
    "KP_1": "KEY_KP1",
    "KP_2": "KEY_KP2",
    "KP_3": "KEY_KP3",
    "KP_4": "KEY_KP4",
    "KP_5": "KEY_KP5",
    "KP_6": "KEY_KP6",
    "KP_7": "KEY_KP7",
    "KP_8": "KEY_KP8",
    "KP_9": "KEY_KP9",
    "KP_Add": "KEY_KPPLUS",
    "KP_Subtract": "KEY_KPMINUS",
    "KP_Multiply": "KEY_KPASTERISK",
    "KP_Divide": "KEY_KPSLASH",
    "KP_Decimal": "KEY_KPDOT",
}
for _i in range(1, 13):
    KEYSYM_MAP[f"F{_i}"] = f"KEY_F{_i}"


def keyname_from_keyval(keyval, keycode: int = 0):
    name = Gdk.keyval_name(keyval) or ""
    if name in KEYSYM_MAP:
        return KEYSYM_MAP[name]
    if len(name) == 1 and name.isascii() and name.isalnum():
        return "KEY_" + name.upper()
    if keycode and keycode > 8:
        n = ecodes.bytype[ecodes.EV_KEY].get(keycode - 8)
        if isinstance(n, (list, tuple)):
            names = list(n)
            n = next((x for x in names if x in C.BUTTON_LABELS), None)
            if n is None:
                n = next(
                    (x for x in names if x.startswith("KEY_") and x != "KEY_MIN_INTERESTING"),
                    names[0] if names else None,
                )
        if n and n.startswith("KEY_"):
            return n
    return None


def mod_ev_name(sym: str):
    return {
        "Control_L": "KEY_LEFTCTRL",
        "Control_R": "KEY_RIGHTCTRL",
        "Alt_L": "KEY_LEFTALT",
        "Alt_R": "KEY_RIGHTALT",
        "Shift_L": "KEY_LEFTSHIFT",
        "Shift_R": "KEY_RIGHTSHIFT",
        "Super_L": "KEY_LEFTMETA",
        "Super_R": "KEY_RIGHTMETA",
        "Meta_L": "KEY_LEFTMETA",
        "Meta_R": "KEY_RIGHTMETA",
    }.get(sym)


def _is_daemon_fresh() -> bool:
    st = C.read_state()
    if not isinstance(st, dict):
        return False
    try:
        return time.time() - float(st.get("updated", 0)) < 5.0
    except (TypeError, ValueError):
        return False


def action_summary(raw: str, app_names=None) -> str:
    preset, param = C.parse_action(raw)
    table = {
        "none": "—",
        "volume_up": "Звук +",
        "volume_down": "Звук −",
        "volume_mute": "Mute",
        "media_play_pause": "Play/Pause",
        "media_next": "След.",
        "media_prev": "Пред.",
        "media_stop": "Стоп",
        "brightness_up": "Ярк. +",
        "brightness_down": "Ярк. −",
        "click_left": "ЛКМ",
        "click_right": "ПКМ",
        "click_middle": "СКМ",
        "workspace_next": "Стол →",
        "workspace_prev": "← Стол",
        "window_next": "Окно →",
        "window_prev": "← Окно",
        "window_close": "Закрыть",
        "window_fullscreen": "Полн. экр.",
        "window_float": "Плавающее",
        "launcher": "Лаунчер",
        "dashboard": "Дашборд",
        "session": "Сессия",
        "mode_next": "Режим →",
        "mode_prev": "← Режим",
    }
    if preset in table:
        return table[preset]
    if preset == "exec":
        return (str(param or "").split(" ", 1)[0])[:14] or "Команда"
    if preset == "app":
        p = str(param or "").strip()
        if app_names and p in app_names:
            return app_names[p][:14]
        return (p[:-8].split(".")[-1] if p.endswith(".desktop") else p)[:14] or "Приложение"
    if preset == "url":
        p = str(param or "").strip()
        for pref in ("https://", "http://", "www."):
            if p.startswith(pref):
                p = p[len(pref):]
        return p.split("/", 1)[0][:14] or "Сайт"
    if preset.startswith("scroll_"):
        arrow = {"up": "↑", "down": "↓", "left": "←", "right": "→"}.get(preset.split("_", 1)[1], "")
        return f"Скролл {arrow} {param}"
    if preset == "workspace_num":
        return f"Стол {param}"
    if preset == "mode_set":
        return "Режим..."
    if preset == "key":
        return str(param or "").replace("KEY_", "")[:14]
    if preset == "text":
        return "Текст"
    return (str(param) if param else "—")[:14]


APP_CSS = """
.ring-card {
    background-color: alpha(@window_fg_color, 0.05);
    border: 1px solid alpha(@window_fg_color, 0.14);
    border-radius: 16px;
    padding: 16px;
}
.ring-pad-btn {
    min-width: 74px;
    min-height: 74px;
    border-radius: 37px;
    padding: 2px;
    border: 1px solid alpha(@window_fg_color, 0.25);
}
.ring-heart-btn {
    min-width: 72px;
    min-height: 72px;
    border-radius: 36px;
    padding: 2px;
    border: 2px solid alpha(@window_fg_color, 0.35);
}
.ring-bot-btn {
    min-width: 84px;
    min-height: 56px;
    border-radius: 20px;
    padding: 4px 8px;
    border: 1px solid alpha(@window_fg_color, 0.25);
}
.ring-pad-btn:checked, .ring-heart-btn:checked, .ring-bot-btn:checked {
    background-color: @window_fg_color;
    color: @window_bg_color;
    border-color: @window_fg_color;
}
.ring-glyph { font-size: 18px; font-weight: 800; }
.ring-btn-summary { font-size: 10px; opacity: 0.72; }
.ring-icon-btn { min-width: 34px; min-height: 34px; padding: 4px; border-radius: 8px; }
.ring-icon-btn:checked { background-color: @window_fg_color; color: @window_bg_color; }
.ring-flash {
    background-color: alpha(@window_fg_color, 0.92);
    color: @window_bg_color;
    border-radius: 14px;
    padding: 14px 28px;
    font-size: 18px;
    font-weight: 700;
}
"""

_CSS_INSTALLED = False


def install_css():
    global _CSS_INSTALLED
    if _CSS_INSTALLED:
        return
    display = Gdk.Display.get_default()
    if display is None:
        return
    provider = Gtk.CssProvider()
    try:
        provider.load_from_data(APP_CSS)
    except Exception:
        encoded = APP_CSS.encode("utf-8")
        provider.load_from_data(encoded, len(encoded))
    Gtk.StyleContext.add_provider_for_display(
        display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )
    _CSS_INSTALLED = True


def _load_installed_apps():
    apps = []
    seen = set()
    try:
        all_apps = Gio.AppInfo.get_all()
    except Exception:
        all_apps = []
    for info in all_apps:
        try:
            if not info.should_show():
                continue
            aid = (info.get_id() or info.get_executable() or "").strip()
            if not aid or aid in seen:
                continue
            seen.add(aid)
            name = (info.get_display_name() or info.get_name() or aid).strip()
            exe = (info.get_executable() or "").strip()
            apps.append({
                "id": aid,
                "name": name,
                "info": info,
                "search": f"{name} {aid} {exe}".lower(),
            })
        except Exception:
            continue
    apps.sort(key=lambda a: a["name"].lower())
    return apps


def _make_icon_strip(selected_icon: str, on_pick):
    box = Gtk.FlowBox(
        selection_mode=Gtk.SelectionMode.NONE,
        max_children_per_line=6,
        column_spacing=4,
        row_spacing=4,
    )
    btns = []
    guard = [False]

    def set_selected(icon_name: str):
        guard[0] = True
        for ic, b in btns:
            b.set_active(ic == icon_name)
        guard[0] = False

    for icon_name, tip in C.MONO_ICONS:
        b = Gtk.ToggleButton(tooltip_text=tip)
        b.add_css_class("flat")
        b.add_css_class("ring-icon-btn")
        b.set_child(Gtk.Image.new_from_icon_name(icon_name))
        b.set_active(icon_name == selected_icon)
        btns.append((icon_name, b))

        def on_toggled(btn, ic=icon_name):
            if guard[0]:
                return
            set_selected(ic)
            on_pick(ic)

        b.connect("toggled", on_toggled)
        box.append(b)

    return box, set_selected


class ActionPicker(Gtk.Box):
    def __init__(self, app, container: dict, key: str, raw: str, on_change=None):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.app = app
        self.container = container
        self.key = key
        self.on_change = on_change
        self._loading = True
        self.held_mods = set()
        self.mode_dd = None
        self._mode_ids = []
        self.presets = {p[0]: p for p in C.ACTION_PRESETS}
        self.preset_ids = [p[0] for p in C.ACTION_PRESETS]

        self.dropdown = Gtk.DropDown.new_from_strings([p[1] for p in C.ACTION_PRESETS])
        self.dropdown.set_valign(Gtk.Align.CENTER)
        self.append(self.dropdown)

        self.entry = Gtk.Entry(width_chars=20, max_width_chars=48, hexpand=True, valign=Gtk.Align.CENTER)
        self.append(self.entry)

        self.app_btn = Gtk.Button(valign=Gtk.Align.CENTER, tooltip_text="Выбрать установленное приложение")
        self.app_btn.set_child(Gtk.Image.new_from_icon_name("view-list-symbolic"))
        self.app_btn.connect("clicked", lambda *_: self.app.open_app_chooser(self._on_app_picked))
        self.append(self.app_btn)

        self.test_btn = Gtk.Button(label="Тест", valign=Gtk.Align.CENTER, tooltip_text="Выполнить сейчас")
        self.test_btn.connect("clicked", lambda *_: self._test_action())
        self.append(self.test_btn)

        self.spin = Gtk.SpinButton.new_with_range(1, 50, 1)
        self.spin.set_valign(Gtk.Align.CENTER)
        self.append(self.spin)

        self.capture_btn = Gtk.ToggleButton(
            valign=Gtk.Align.CENTER,
            tooltip_text="Записать клавишу или сочетание (Esc — отмена)",
        )
        self.capture_btn.set_child(Gtk.Image.new_from_icon_name("input-keyboard-symbolic"))
        self.append(self.capture_btn)

        self.dropdown.connect("notify::selected", self._on_preset_changed)
        self.entry.connect("changed", self._on_changed)
        self.spin.connect("value-changed", self._on_changed)
        self.capture_btn.connect("toggled", self._on_capture_toggled)

        self._loading = False
        self.set_raw(raw)

    def _on_app_picked(self, item):
        self.entry.set_text(item["id"])
        self._store()

    def _configure(self, preset_id: str, param):
        kind = self.presets[preset_id][2]
        for w in (self.entry, self.app_btn, self.test_btn, self.capture_btn, self.spin):
            w.set_visible(False)
        if self.mode_dd is not None:
            self.mode_dd.set_visible(False)

        if kind == "command":
            self.entry.set_placeholder_text("вставь команду как для терминала")
            self.entry.set_text(str(param or ""))
            self.entry.set_visible(True)
            self.test_btn.set_visible(True)
        elif kind == "app":
            self.entry.set_placeholder_text("firefox.desktop или команда")
            self.entry.set_text(str(param or ""))
            self.entry.set_visible(True)
            self.app_btn.set_visible(True)
            self.test_btn.set_visible(True)
        elif kind == "url":
            self.entry.set_placeholder_text("https://youtube.com")
            self.entry.set_text(str(param or ""))
            self.entry.set_visible(True)
            self.test_btn.set_visible(True)
        elif kind in ("scroll_amount", "workspace_num"):
            hi = 50 if kind == "scroll_amount" else 99
            self.spin.set_range(1, hi)
            self.spin.set_increments(1, 5)
            try:
                default = 3 if kind == "scroll_amount" else 1
                self.spin.set_value(float(max(1, min(hi, int(param if param is not None else default)))))
            except (TypeError, ValueError):
                self.spin.set_value(3.0 if kind == "scroll_amount" else 1.0)
            self.spin.set_visible(True)
        elif kind == "key":
            self.entry.set_placeholder_text("KEY_UP или KEY_LEFTCTRL+KEY_C")
            self.entry.set_text(str(param or ""))
            self.entry.set_visible(True)
            self.capture_btn.set_visible(True)
        elif kind in ("text", "raw"):
            self.entry.set_placeholder_text("текст для ввода" if kind == "text" else "exec:...")
            self.entry.set_text(str(param or ""))
            self.entry.set_visible(True)
        elif kind == "mode_id":
            if self.mode_dd is None:
                self.mode_dd = Gtk.DropDown.new_from_strings(["(нет)"])
                self.mode_dd.set_valign(Gtk.Align.CENTER)
                self.mode_dd.connect("notify::selected", self._on_changed)
                self.append(self.mode_dd)
            modes = self.app.cfg["modes"]
            self._mode_ids = [m["id"] for m in modes]
            self.mode_dd.set_model(Gtk.StringList.new([m.get("name", "") for m in modes] or ["(нет)"]))
            self.mode_dd.set_selected(self._mode_ids.index(param) if param in self._mode_ids else 0)
            self.mode_dd.set_visible(True)

    def _test_action(self):
        raw = self.container.get(self.key, "none")
        preset, param = C.parse_action(raw)
        val = (str(param or "")).strip()
        if preset in ("exec", "app", "url", "text") and not val:
            self.app.set_subtitle("Сначала заполните поле команды / адреса")
            return
        if not raw or raw == "none":
            self.app.set_subtitle("Действие не выбрано")
            return
        if _is_daemon_fresh():
            C.send_cmd({"cmd": "run_action", "action": raw})
            self.app.set_subtitle(f"Отправлено демону: {raw}")
            return
        try:
            if preset == "exec" and val:
                subprocess.Popen(
                    val,
                    shell=True,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
            elif preset == "url" and val:
                Gio.AppInfo.launch_default_for_uri(val if "://" in val else "https://" + val, None)
            elif preset == "app" and val:
                item = self.app.find_app_by_id(val)
                if item is not None:
                    item["info"].launch([], None)
                else:
                    subprocess.Popen(
                        shlex.split(val),
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        start_new_session=True,
                    )
            else:
                self.app.set_subtitle("Для теста клавиши/скролла запустите демон ringd")
                return
            self.app.set_subtitle(f"Запуск: {val}")
        except Exception as e:
            self.app.set_subtitle(f"Ошибка: {e}")

    def set_raw(self, raw: str):
        preset, param = C.parse_action(raw)
        if preset not in self.presets:
            preset, param = "raw", (raw if raw and raw != "none" else "")
        self._loading = True
        self.dropdown.set_selected(self.preset_ids.index(preset))
        self._configure(preset, param)
        self._loading = False

    def refresh_mode_list(self):
        sel = self.dropdown.get_selected()
        if sel < 0 or sel >= len(self.preset_ids):
            return
        if self.presets[self.preset_ids[sel]][2] != "mode_id" or self.mode_dd is None:
            return
        self._loading = True
        modes = self.app.cfg["modes"]
        self._mode_ids = [m["id"] for m in modes]
        prev = self.mode_dd.get_selected()
        self.mode_dd.set_model(Gtk.StringList.new([m.get("name", "") for m in modes] or ["(нет)"]))
        self.mode_dd.set_selected(min(max(prev, 0), max(0, len(modes) - 1)))
        self._loading = False

    def _on_preset_changed(self, *_):
        if self._loading:
            return
        sel = self.dropdown.get_selected()
        if sel < 0 or sel >= len(self.preset_ids):
            return
        preset = self.preset_ids[sel]
        kind = self.presets[preset][2]
        if kind == "scroll_amount":
            default = 3
        elif kind == "workspace_num":
            default = 1
        elif kind == "mode_id":
            modes = self.app.cfg["modes"]
            default = modes[0]["id"] if modes else ""
        else:
            default = ""
        self._loading = True
        self._configure(preset, default)
        self._loading = False
        self._store()

    def _on_changed(self, *_):
        if not self._loading:
            self._store()

    def _store(self):
        sel = self.dropdown.get_selected()
        if sel < 0 or sel >= len(self.preset_ids):
            return
        preset = self.preset_ids[sel]
        kind = self.presets[preset][2]
        param = None
        if kind in ("scroll_amount", "workspace_num"):
            param = int(self.spin.get_value())
        elif kind in ("command", "app", "url", "key", "text", "raw"):
            param = self.entry.get_text()
        elif kind == "mode_id" and self.mode_dd is not None:
            idx = self.mode_dd.get_selected()
            param = self._mode_ids[idx] if 0 <= idx < len(self._mode_ids) else ""
        self.container[self.key] = C.build_action(preset, param)
        if self.on_change is not None:
            try:
                self.on_change(self.container[self.key])
            except Exception:
                pass
        self.app.schedule_save()

    def _on_capture_toggled(self, btn):
        if self._loading:
            return
        if btn.get_active():
            self.held_mods.clear()
            self.app.set_capture(self)
        else:
            self.app.clear_capture(self)

    def capture_press(self, keyval, keycode, state):
        mod = mod_ev_name(Gdk.keyval_name(keyval) or "")
        if mod:
            self.held_mods.add(mod)
            return True
        kn = keyname_from_keyval(keyval, keycode)
        if not kn:
            return True
        mods = []
        for names, attr in (
            (("KEY_LEFTCTRL", "KEY_RIGHTCTRL"), "CONTROL_MASK"),
            (("KEY_LEFTALT", "KEY_RIGHTALT"), "ALT_MASK"),
            (("KEY_LEFTSHIFT", "KEY_RIGHTSHIFT"), "SHIFT_MASK"),
            (("KEY_LEFTMETA", "KEY_RIGHTMETA"), "SUPER_MASK"),
        ):
            mask = int(getattr(Gdk.ModifierType, attr, 0))
            held = [n for n in names if n in self.held_mods]
            if held:
                mods.append(held[0])
            elif state & mask:
                mods.append(names[0])
        if kn == "KEY_ESC" and not mods:
            self.held_mods.clear()
            self.capture_btn.set_active(False)
            return True
        self.held_mods.clear()
        self.entry.set_text("+".join(mods + [kn]))
        self._store()
        self.capture_btn.set_active(False)
        return True

    def capture_release(self, keyval):
        mod = mod_ev_name(Gdk.keyval_name(keyval) or "")
        if mod:
            self.held_mods.discard(mod)


class RingApp(Adw.Application):
    def __init__(self, open_settings: bool = False):
        super().__init__(
            application_id="io.github.ringremote.RingRemote",
            flags=Gio.ApplicationFlags.DEFAULT_FLAGS,
        )
        self.open_settings = open_settings
        self.win = None
        self.cfg = None
        self.sel_mode = 0
        self.active_mode_id = ""
        self.capturing = None
        self._save_src = 0
        self._sub_src = 0
        self._flash_src = 0
        self._status_src = 0
        self._config_error = None
        self._backed_up_corrupt = False
        self._rebuilding = False
        self._selecting = False
        self._syncing_dd = False
        self._mode_rows = {}
        self._profiles_row = None
        self._settings_row = None
        self._mode_dd_ids = []
        self._apps_cache = None
        self._app_names = {}
        self._flash_inited = False
        self._last_flash = None
        self._learn_slot = None
        self._learn_started_at = 0.0
        self._learn_seen_active = False
        self._last_learned_seq = 0
        self._dpad_cells = {}
        self._dpad_slot = None
        self._learn_btn = None
        self._slot_title = None
        self.connect("activate", self.on_activate)

    def get_installed_apps(self, refresh: bool = False):
        if self._apps_cache is None or refresh:
            self._apps_cache = _load_installed_apps()
            self._app_names = {a["id"]: a["name"] for a in self._apps_cache}
        return self._apps_cache

    def find_app_by_id(self, app_id: str):
        return next((a for a in self.get_installed_apps() if a["id"] in (app_id, app_id + ".desktop")), None)

    def open_app_chooser(self, on_pick):
        apps = self.get_installed_apps(refresh=True)
        dlg = Gtk.Window(
            title="Выбор приложения",
            transient_for=self.win,
            modal=True,
            default_width=440,
            default_height=520,
        )
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        hb = Adw.HeaderBar()
        cb = Gtk.Button(label="Отмена")
        cb.connect("clicked", lambda *_: dlg.close())
        ok = Gtk.Button(label="Выбрать", sensitive=False)
        ok.add_css_class("suggested-action")
        hb.pack_start(cb)
        hb.pack_end(ok)
        root.append(hb)

        search = Gtk.SearchEntry(
            placeholder_text="Поиск по названию или команде...",
            margin_start=12,
            margin_end=12,
            margin_top=10,
            margin_bottom=8,
        )
        root.append(search)

        lb = Gtk.ListBox(
            selection_mode=Gtk.SelectionMode.SINGLE,
            margin_start=12,
            margin_end=12,
            margin_bottom=12,
        )
        lb.add_css_class("boxed-list")
        for a in apps:
            row = Gtk.ListBoxRow()
            bx = Gtk.Box(spacing=10, margin_start=10, margin_end=10, margin_top=7, margin_bottom=7)
            bx.append(Gtk.Image.new_from_icon_name("application-x-executable-symbolic"))
            tx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
            tx.append(Gtk.Label(label=a["name"], xalign=0, ellipsize=Pango.EllipsizeMode.END))
            il = Gtk.Label(label=a["id"], xalign=0, ellipsize=Pango.EllipsizeMode.END)
            il.add_css_class("dim-label")
            il.add_css_class("caption")
            tx.append(il)
            bx.append(tx)
            row.set_child(bx)
            row._app_item = a
            lb.append(row)

        lb.set_filter_func(lambda r: search.get_text().strip().lower() in r._app_item["search"])
        search.connect("search-changed", lambda *_: lb.invalidate_filter())

        def finish():
            r = lb.get_selected_row()
            if r is not None:
                item = r._app_item
                dlg.close()
                on_pick(item)

        lb.connect("row-selected", lambda _, r: ok.set_sensitive(r is not None))
        lb.connect("row-activated", lambda *_: finish())
        ok.connect("clicked", lambda *_: finish())

        sw = Gtk.ScrolledWindow(vexpand=True, hexpand=True)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_child(lb)
        root.append(sw)

        dlg.set_content(root)
        dlg.present()
        search.grab_focus()

    def on_activate(self, *_):
        if self.win is not None:
            if self.open_settings and self._settings_row is not None:
                self._select_row(self._settings_row)
                self.show_settings()
            self.win.present()
            return

        Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK)
        install_css()
        self.get_installed_apps()

        self.cfg, self._config_error = C.load_config_safe()
        self._backed_up_corrupt = False

        dm = self.cfg["settings"].get("default_mode", "")
        self.sel_mode = next((i for i, m in enumerate(self.cfg["modes"]) if m["id"] == dm), 0)
        self.active_mode_id = self.cfg["modes"][self.sel_mode]["id"]

        self.win = Adw.ApplicationWindow(
            application=self,
            title=C.APP_NAME,
            default_width=940,
            default_height=700,
        )
        self.win.set_size_request(720, 480)
        self.win.connect("close-request", self._on_close_request)

        header = Adw.HeaderBar()
        self.title_widget = Adw.WindowTitle(title=C.APP_NAME, subtitle=C.APP_SUBTITLE)
        header.set_title_widget(self.title_widget)

        mode_box = Gtk.Box(spacing=6, valign=Gtk.Align.CENTER)
        ml = Gtk.Label(label="Режим:")
        ml.add_css_class("dim-label")
        self.header_mode_dd = Gtk.DropDown.new_from_strings(["—"])
        self.header_mode_dd.set_tooltip_text("Переключить активный режим на пульте")
        self.header_mode_dd.connect("notify::selected", self._on_header_mode_changed)
        mode_box.append(ml)
        mode_box.append(self.header_mode_dd)
        header.pack_start(mode_box)

        reload_btn = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text="Перечитать конфиг с диска")
        reload_btn.connect("clicked", lambda *_: self.reload_from_disk())
        header.pack_end(reload_btn)

        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(header)

        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL, vexpand=True, hexpand=True, position=235)
        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.sidebar = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        self.sidebar.add_css_class("navigation-sidebar")
        self.sidebar.connect("row-selected", self._on_row_selected)

        sw = Gtk.ScrolledWindow(vexpand=True, hexpand=True)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_child(self.sidebar)
        side.append(sw)

        add_btn = Gtk.Button(
            label="+ Добавить режим",
            margin_top=8,
            margin_bottom=8,
            margin_start=10,
            margin_end=10,
        )
        add_btn.connect("clicked", lambda *_: self.open_new_mode_dialog())
        side.append(add_btn)
        paned.set_start_child(side)
        paned.set_shrink_start_child(False)

        self.content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, vexpand=True)
        paned.set_end_child(self.content)
        paned.set_shrink_end_child(False)
        toolbar.set_content(paned)

        self.overlay = Gtk.Overlay(child=toolbar)
        self.flash_label = Gtk.Label(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, visible=False)
        self.flash_label.add_css_class("ring-flash")
        self.overlay.add_overlay(self.flash_label)

        status_bar = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=8,
            margin_top=4,
            margin_bottom=4,
            margin_start=12,
            margin_end=12,
        )
        self.status_label = Gtk.Label(xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END)
        self.status_label.add_css_class("dim-label")
        self.status_label.add_css_class("caption")
        self.start_daemon_btn = Gtk.Button(label="Запустить демон", visible=False)
        self.start_daemon_btn.add_css_class("suggested-action")
        self.start_daemon_btn.connect("clicked", lambda *_: self._start_daemon_now())
        status_bar.append(self.status_label)
        status_bar.append(self.start_daemon_btn)
        toolbar.add_bottom_bar(status_bar)
        self.win.set_content(self.overlay)

        kc = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        kc.connect("key-pressed", self._on_key_pressed)
        kc.connect("key-released", self._on_key_released)
        self.win.add_controller(kc)

        self.win.present()
        if self.open_settings:
            self.rebuild_sidebar("settings")
        else:
            self.rebuild_sidebar(self.sel_mode)
            self.show_mode(self.sel_mode)
        self.update_status()
        self._status_src = GLib.timeout_add(300, self.update_status)
        if self._config_error:
            self.set_subtitle(f"Внимание: {self._config_error}")

    def _on_key_pressed(self, controller, keyval, keycode, state):
        if self.capturing is None:
            return False
        return self.capturing.capture_press(keyval, keycode, state)

    def _on_key_released(self, controller, keyval, keycode, state):
        if self.capturing is None:
            return False
        self.capturing.capture_release(keyval)
        return True

    def _save_config_guarded(self):
        if self._config_error and not self._backed_up_corrupt:
            C.backup_corrupt_config()
            self._backed_up_corrupt = True
            self._config_error = None
        C.save_config(self.cfg)

    def _cancel_learn_if_active(self):
        if self._learn_slot is not None:
            self._learn_slot = None
            self._learn_seen_active = False
            self._learn_started_at = 0.0
            C.send_cmd({"cmd": "learn_cancel"})

    def _on_close_request(self, *_):
        self._cancel_learn_if_active()
        for attr in ("_status_src", "_sub_src", "_flash_src"):
            src = getattr(self, attr, 0)
            if src:
                GLib.source_remove(src)
                setattr(self, attr, 0)
        if self._save_src:
            GLib.source_remove(self._save_src)
            self._save_src = 0
            try:
                self._save_config_guarded()
            except Exception as e:
                print(f"ошибка сохранения при закрытии: {e}", file=sys.stderr)
        return False

    def _sync_header_dd(self):
        self._syncing_dd = True
        modes = self.cfg["modes"]
        self._mode_dd_ids = [m["id"] for m in modes]
        self.header_mode_dd.set_model(Gtk.StringList.new([m.get("name", "") for m in modes] or ["—"]))
        if self.active_mode_id in self._mode_dd_ids:
            self.header_mode_dd.set_selected(self._mode_dd_ids.index(self.active_mode_id))
        self._syncing_dd = False

    def _on_header_mode_changed(self, dd, _):
        if self._syncing_dd:
            return
        sel = dd.get_selected()
        if 0 <= sel < len(self._mode_dd_ids):
            mid = self._mode_dd_ids[sel]
            self.active_mode_id = mid
            C.send_cmd({"cmd": "set_mode", "mode_id": mid})
            self._refresh_active_dots()
            self.set_subtitle(f"Активный режим: {self.cfg['modes'][sel]['name']}")

    def _refresh_active_dots(self):
        for mid, row in self._mode_rows.items():
            row._dot.set_text("●" if mid == self.active_mode_id else "")

    def set_capture(self, p):
        old = self.capturing
        self.capturing = p
        if old is not None and old is not p:
            old.capture_btn.set_active(False)

    def clear_capture(self, p):
        if self.capturing is p:
            self.capturing = None

    def stop_capture(self):
        p = self.capturing
        self.capturing = None
        if p is not None:
            try:
                p.capture_btn.set_active(False)
            except Exception:
                pass

    def _make_nav_row(self, icon_name: str, label: str, kind: str, mode_id=None):
        row = Gtk.ListBoxRow()
        box = Gtk.Box(spacing=10, margin_start=12, margin_end=12, margin_top=9, margin_bottom=9)
        img = Gtk.Image.new_from_icon_name(icon_name)
        lbl = Gtk.Label(label=label, xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END)
        dot = Gtk.Label(label="●" if mode_id and mode_id == self.active_mode_id else "")
        box.append(img)
        box.append(lbl)
        box.append(dot)
        row.set_child(box)
        row._kind = kind
        row._mode_id = mode_id
        row._img = img
        row._lbl = lbl
        row._dot = dot
        return row

    def rebuild_sidebar(self, select_idx=None):
        self._rebuilding = True
        child = self.sidebar.get_row_at_index(0)
        while child is not None:
            self.sidebar.remove(child)
            child = self.sidebar.get_row_at_index(0)

        self._mode_rows = {}
        for m in self.cfg["modes"]:
            r = self._make_nav_row(m.get("icon", "audio-headphones-symbolic"), m.get("name", ""), "mode", m["id"])
            self.sidebar.append(r)
            self._mode_rows[m["id"]] = r

        self._profiles_row = self._make_nav_row("folder-documents-symbolic", "Конфиги", "profiles")
        self._settings_row = self._make_nav_row("emblem-system-symbolic", "Настройки", "settings")
        self.sidebar.append(self._profiles_row)
        self.sidebar.append(self._settings_row)
        self._rebuilding = False
        self._sync_header_dd()

        if select_idx == "settings":
            self._select_row(self._settings_row)
            self.show_settings()
        elif select_idx == "profiles":
            self._select_row(self._profiles_row)
            self.show_profiles()
        elif self.cfg["modes"]:
            self.sel_mode = max(0, min(int(select_idx or 0), len(self.cfg["modes"]) - 1))
            self._select_row(self._mode_rows[self.cfg["modes"][self.sel_mode]["id"]])

    def _select_row(self, row):
        self._selecting = True
        self.sidebar.select_row(row)
        self._selecting = False

    def _on_row_selected(self, _, row):
        if row is None or self._rebuilding or self._selecting:
            return
        if row._kind == "settings":
            self.show_settings()
            return
        if row._kind == "profiles":
            self.show_profiles()
            return
        for i, m in enumerate(self.cfg["modes"]):
            if m["id"] == row._mode_id:
                self.sel_mode = i
                self.show_mode(i)
                return

    def _set_page(self, widget):
        self.stop_capture()
        self._cancel_learn_if_active()
        old = self.content.get_first_child()
        while old is not None:
            self.content.remove(old)
            old = self.content.get_first_child()
        self.content.append(widget)

    def _wrap(self, box):
        sw = Gtk.ScrolledWindow(vexpand=True, hexpand=True)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        clamp = Adw.Clamp(
            child=box,
            maximum_size=900,
            margin_top=16,
            margin_bottom=24,
            margin_start=12,
            margin_end=12,
        )
        sw.set_child(clamp)
        return sw

    def show_mode(self, idx: int):
        modes = self.cfg["modes"]
        if not modes:
            return
        idx = max(0, min(idx, len(modes) - 1))
        mode = modes[idx]
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)

        g_mode = Adw.PreferencesGroup(title="Режим")
        name_row = Adw.EntryRow(title="Название режима")
        name_row.set_text(mode.get("name", ""))

        def on_name(row, _):
            mode["name"] = row.get_text()
            if mode["id"] in self._mode_rows:
                self._mode_rows[mode["id"]]._lbl.set_text(mode["name"])
            self._sync_header_dd()
            for p in self._all_pickers():
                p.refresh_mode_list()
            self.schedule_save()

        name_row.connect("notify::text", on_name)
        g_mode.add(name_row)

        def on_icon_pick(ic: str):
            mode["icon"] = ic
            if mode["id"] in self._mode_rows:
                self._mode_rows[mode["id"]]._img.set_from_icon_name(ic)
            self.schedule_save()

        icon_strip, _ = _make_icon_strip(mode.get("icon", "audio-headphones-symbolic"), on_icon_pick)
        ir = Adw.ActionRow(title="Иконка (ч/б)")
        ir.add_suffix(icon_strip)
        g_mode.add(ir)

        act_row = Adw.ActionRow(title="Активировать на пульте")
        act_btn = Gtk.Button(label="Включить этот режим", valign=Gtk.Align.CENTER)
        act_btn.add_css_class("suggested-action")
        act_btn.connect("clicked", lambda *_: self._activate_mode(mode["id"], mode["name"]))
        act_row.add_suffix(act_btn)
        g_mode.add(act_row)
        page.append(g_mode)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        card.add_css_class("ring-card")
        grid = Gtk.Grid(halign=Gtk.Align.CENTER, column_spacing=12, row_spacing=12)
        self._dpad_mode = mode
        self._dpad_cells = {}
        self._dpad_slot = None
        self._dpad_loading = False

        for slot, glyph, sym_icon, label, (r, c), _ in C.PHYSICAL_SLOTS:
            ev_key = self.cfg["keymap"][slot]
            btn = Gtk.ToggleButton(tooltip_text=f"{label} ({ev_key})")
            if slot == "center":
                btn.add_css_class("ring-heart-btn")
            elif slot in ("power", "camera"):
                btn.add_css_class("ring-bot-btn")
            else:
                btn.add_css_class("ring-pad-btn")

            inner = Gtk.Box(
                orientation=Gtk.Orientation.VERTICAL,
                spacing=2,
                halign=Gtk.Align.CENTER,
                valign=Gtk.Align.CENTER,
            )
            if sym_icon:
                inner.append(Gtk.Image.new_from_icon_name(sym_icon))
            else:
                gl = Gtk.Label(label=glyph)
                gl.add_css_class("ring-glyph")
                inner.append(gl)
            sl = Gtk.Label(
                label=action_summary(mode["buttons"].get(ev_key, "none"), self._app_names),
                ellipsize=Pango.EllipsizeMode.END,
                max_width_chars=12,
            )
            sl.add_css_class("ring-btn-summary")
            inner.append(sl)
            btn.set_child(inner)
            self._dpad_cells[slot] = {"btn": btn, "summary": sl, "label": label}

            def on_t(b, s=slot):
                if self._dpad_loading:
                    return
                if b.get_active() and self._dpad_slot != s:
                    self._select_slot(s)
                elif not b.get_active() and self._dpad_slot == s:
                    self._dpad_loading = True
                    b.set_active(True)
                    self._dpad_loading = False

            btn.connect("toggled", on_t)
            grid.attach(btn, c, r, 1, 1)

        card.append(grid)
        card.append(Gtk.Separator())

        info_bar = Gtk.Box(spacing=8)
        self._slot_title = Gtk.Label(xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END)
        self._learn_btn = Gtk.Button(
            label="Определить кнопку с пульта",
            tooltip_text="Нажмите физическую кнопку на пульте TL-X1, чтобы привязать её код к этой кнопке",
        )
        self._learn_btn.connect("clicked", lambda *_: self._start_learn())
        info_bar.append(self._slot_title)
        info_bar.append(self._learn_btn)
        card.append(info_bar)

        self._slot_picker_holder = Gtk.Box(spacing=6)
        card.append(self._slot_picker_holder)
        page.append(card)
        self._select_slot("up")

        g_mgmt = Adw.PreferencesGroup(title="Управление режимом")
        ar = Adw.ActionRow(title="Порядок и копирование")
        bb = Gtk.Box(spacing=6, valign=Gtk.Align.CENTER)
        for lbl, sens, fn in (
            ("↑ Выше", idx > 0, lambda *_: self.move_mode(idx, -1)),
            ("↓ Ниже", idx < len(modes) - 1, lambda *_: self.move_mode(idx, 1)),
            ("Копия", True, lambda *_: self.duplicate_mode(idx)),
        ):
            b = Gtk.Button(label=lbl, sensitive=sens)
            b.connect("clicked", fn)
            bb.append(b)
        del_b = Gtk.Button(label="Удалить", sensitive=len(modes) > 1)
        del_b.add_css_class("destructive-action")
        del_b.connect("clicked", lambda *_: self.delete_mode(idx))
        bb.append(del_b)
        ar.add_suffix(bb)
        g_mgmt.add(ar)
        page.append(g_mgmt)

        self._set_page(self._wrap(page))

    def _activate_mode(self, mid: str, name: str):
        self.active_mode_id = mid
        C.send_cmd({"cmd": "set_mode", "mode_id": mid})
        self._sync_header_dd()
        self._refresh_active_dots()
        self.set_subtitle(f"Активирован режим: {name}")

    def _select_slot(self, slot: str):
        self.stop_capture()
        self._cancel_learn_if_active()
        self._dpad_slot = slot
        self._dpad_loading = True
        for s, c in self._dpad_cells.items():
            c["btn"].set_active(s == slot)
        self._dpad_loading = False

        ch = self._slot_picker_holder.get_first_child()
        while ch is not None:
            self._slot_picker_holder.remove(ch)
            ch = self._slot_picker_holder.get_first_child()

        ev_key = self.cfg["keymap"][slot]
        lbl = self._dpad_cells[slot]["label"]
        self._dpad_cells[slot]["btn"].set_tooltip_text(f"{lbl} ({ev_key})")
        self._slot_title.set_text(f"Кнопка: {lbl}  [{ev_key}]")
        self._learn_btn.set_label("Определить кнопку с пульта")

        def on_ch(raw: str, ek=ev_key):
            txt = action_summary(raw, self._app_names)
            for s, cell in self._dpad_cells.items():
                if self.cfg["keymap"].get(s) == ek:
                    cell["summary"].set_text(txt)

        picker = ActionPicker(
            self,
            self._dpad_mode["buttons"],
            ev_key,
            self._dpad_mode["buttons"].get(ev_key, "none"),
            on_change=on_ch,
        )
        picker.set_hexpand(True)
        self._slot_picker_holder.append(picker)

    def _start_learn(self):
        if not self._dpad_slot:
            return
        if self._learn_slot is not None:
            self._cancel_learn_if_active()
            self._learn_btn.set_label("Определить кнопку с пульта")
            self.set_subtitle("Определение кнопки отменено")
            return
        if not _is_daemon_fresh():
            self.set_subtitle("Сначала запустите демон (Настройки -> Автозапуск вкл.)")
            return
        self._learn_slot = self._dpad_slot
        self._learn_started_at = time.monotonic()
        self._learn_seen_active = False
        self._learn_btn.set_label("Отмена (нажмите на пульте...)")
        C.send_cmd({"cmd": "learn_once"})

    def _all_pickers(self):
        out = []

        def walk(w):
            if isinstance(w, ActionPicker):
                out.append(w)
                return
            c = w.get_first_child()
            while c is not None:
                walk(c)
                c = c.get_next_sibling()

        walk(self.content)
        return out

    def show_profiles(self):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)

        g_save = Adw.PreferencesGroup(title="Сохранить текущий конфиг", description=str(C.CONFIG_PATH))
        sr = Adw.ActionRow(title="Имя профиля")
        ne = Gtk.Entry(placeholder_text="Работа / Дом / Игры", valign=Gtk.Align.CENTER, width_chars=20)
        sb = Gtk.Button(label="Сохранить", valign=Gtk.Align.CENTER)
        sb.add_css_class("suggested-action")

        def do_save(*_):
            try:
                nm = C.save_profile(ne.get_text(), self.cfg)
                ne.set_text("")
                self.set_subtitle(f"Сохранён «{nm}»")
                self.show_profiles()
            except Exception as e:
                self.set_subtitle(f"Ошибка: {e}")

        sb.connect("clicked", do_save)
        ne.connect("activate", do_save)
        bx = Gtk.Box(spacing=6)
        bx.append(ne)
        bx.append(sb)
        sr.add_suffix(bx)
        g_save.add(sr)
        page.append(g_save)

        g_list = Adw.PreferencesGroup(title="Сохранённые профили", description=str(C.PROFILES_DIR))
        profiles = C.list_profiles()
        if not profiles:
            g_list.add(Adw.ActionRow(title="Пока пусто"))
        for pname in profiles:
            r = Adw.ActionRow(title=pname)
            try:
                pc = C.load_profile(pname)
                r.set_subtitle(" / ".join(m.get("name", "") for m in pc["modes"][:5]))
            except Exception:
                r.set_subtitle("Ошибка чтения")

            bb = Gtk.Box(spacing=6, valign=Gtk.Align.CENTER)

            def apply_p(_, n=pname):
                try:
                    self._replace_cfg(C.load_profile(n), f"Применён «{n}»")
                except Exception as e:
                    self.set_subtitle(f"Ошибка: {e}")

            def del_p(_, n=pname):
                C.delete_profile(n)
                self.set_subtitle(f"Удалён «{n}»")
                self.show_profiles()

            ab = Gtk.Button(label="Применить")
            ab.connect("clicked", apply_p)
            db = Gtk.Button(icon_name="user-trash-symbolic", tooltip_text="Удалить профиль")
            db.add_css_class("destructive-action")
            db.connect("clicked", del_p)
            bb.append(ab)
            bb.append(db)
            r.add_suffix(bb)
            g_list.add(r)
        page.append(g_list)

        g_io = Adw.PreferencesGroup(title="Файл и сброс")
        for title, lbl, fn, destructive in (
            ("Экспорт .toml", "Экспортировать", lambda *_: self._file_dialog(True), False),
            ("Импорт .toml", "Импортировать", lambda *_: self._file_dialog(False), False),
            ("Сброс к стандартным режимам", "Сбросить", lambda *_: self._confirm_reset(), True),
        ):
            r = Adw.ActionRow(title=title)
            b = Gtk.Button(label=lbl, valign=Gtk.Align.CENTER)
            if destructive:
                b.add_css_class("destructive-action")
            b.connect("clicked", fn)
            r.add_suffix(b)
            g_io.add(r)
        page.append(g_io)

        self._set_page(self._wrap(page))

    def _confirm_reset(self):
        dlg = Gtk.Window(
            title="Сбросить конфиг?",
            transient_for=self.win,
            modal=True,
            default_width=360,
            resizable=False,
        )
        root = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=14,
            margin_top=18,
            margin_bottom=18,
            margin_start=18,
            margin_end=18,
        )
        root.append(Gtk.Label(
            label="Активный конфиг будет заменён стандартными режимами. Сохранённые профили не удалятся.",
            wrap=True,
            xalign=0,
        ))
        btns = Gtk.Box(spacing=8, halign=Gtk.Align.END)
        cb = Gtk.Button(label="Отмена")
        cb.connect("clicked", lambda *_: dlg.close())
        ok = Gtk.Button(label="Сбросить")
        ok.add_css_class("destructive-action")

        def do_reset(*_):
            dlg.close()
            self._replace_cfg(C.default_config(), "Сброшено к стандарту")

        ok.connect("clicked", do_reset)
        btns.append(cb)
        btns.append(ok)
        root.append(btns)
        dlg.set_content(root)
        dlg.present()

    def _replace_cfg(self, new_cfg, msg: str):
        if self._save_src:
            GLib.source_remove(self._save_src)
            self._save_src = 0
        self.cfg = C.normalize(new_cfg)
        C.save_config(self.cfg)
        self.active_mode_id = self.cfg["modes"][0]["id"]
        C.send_cmd({"cmd": "reload"})
        self.sel_mode = 0
        self.rebuild_sidebar(0)
        self.show_mode(0)
        self.set_subtitle(msg)

    def _file_dialog(self, save: bool):
        if hasattr(Gtk, "FileDialog"):
            filt = Gtk.FileFilter()
            filt.set_name("TOML (*.toml)")
            filt.add_pattern("*.toml")
            store = Gio.ListStore.new(Gtk.FileFilter)
            store.append(filt)
            dlg = Gtk.FileDialog(
                title="Экспорт конфига" if save else "Импорт конфига",
                initial_name="ring-remote.toml" if save else None,
            )
            dlg.set_filters(store)

            def done(d, res):
                try:
                    f = d.save_finish(res) if save else d.open_finish(res)
                except GLib.Error:
                    return
                if f and f.get_path():
                    try:
                        if save:
                            C.export_config(self.cfg, Path(f.get_path()))
                            self.set_subtitle("Экспортировано")
                        else:
                            self._replace_cfg(C.import_config(Path(f.get_path())), "Импортировано")
                    except Exception as e:
                        self.set_subtitle(f"Ошибка: {e}")

            dlg.save(self.win, None, done) if save else dlg.open(self.win, None, done)
        else:
            action = Gtk.FileChooserAction.SAVE if save else Gtk.FileChooserAction.OPEN
            ok_lbl = "Сохранить" if save else "Открыть"
            native = Gtk.FileChooserNative.new("Конфиг TOML", self.win, action, ok_lbl, "Отмена")
            if save:
                native.set_current_name("ring-remote.toml")

            def on_resp(d, resp):
                if resp == Gtk.ResponseType.ACCEPT and d.get_file() and d.get_file().get_path():
                    try:
                        if save:
                            C.export_config(self.cfg, Path(d.get_file().get_path()))
                            self.set_subtitle("Экспортировано")
                        else:
                            self._replace_cfg(C.import_config(Path(d.get_file().get_path())), "Импортировано")
                    except Exception as e:
                        self.set_subtitle(f"Ошибка: {e}")
                d.destroy()

            native.connect("response", on_resp)
            native.show()

    def show_settings(self):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        s = self.cfg["settings"]

        g1 = Adw.PreferencesGroup(title="Переключение режимов")
        btn_opts = [("", "— выключено —")] + [
            (c, lbl) for c, lbl in self.cfg["buttons"].items() if c not in C.FORBIDDEN_BUTTON_CODES
        ]
        mb_ids = [c for c, _ in btn_opts]
        mb_row = Adw.ComboRow(title="Кнопка смены режима (долгое удержание)")
        mb_row.set_model(Gtk.StringList.new([lbl for _, lbl in btn_opts]))
        mb_row.set_selected(mb_ids.index(s.get("mode_button", "")) if s.get("mode_button", "") in mb_ids else 0)

        def on_mb(r, _):
            i = r.get_selected()
            if 0 <= i < len(mb_ids):
                s["mode_button"] = mb_ids[i]
                self.schedule_save()

        mb_row.connect("notify::selected", on_mb)
        g1.add(mb_row)

        h_row = Adw.SpinRow.new_with_range(250, 3000, 50)
        h_row.set_title("Длительность удержания, мс")
        h_row.set_value(float(s.get("hold_ms", 700)))
        h_row.connect("notify::value", lambda r, _: (s.__setitem__("hold_ms", int(r.get_value())), self.schedule_save()))
        g1.add(h_row)

        n_row = Adw.SwitchRow(title="Уведомления о смене режима", active=bool(s.get("notify", True)))
        n_row.connect("notify::active", lambda r, _: (s.__setitem__("notify", bool(r.get_active())), self.schedule_save()))
        g1.add(n_row)

        modes = self.cfg["modes"]
        d_ids = [m["id"] for m in modes]
        d_row = Adw.ComboRow(title="Режим при запуске демона")
        d_row.set_model(Gtk.StringList.new([m.get("name", "") for m in modes]))
        d_row.set_selected(d_ids.index(s.get("default_mode", "")) if s.get("default_mode", "") in d_ids else 0)

        def on_dm(r, _):
            i = r.get_selected()
            if 0 <= i < len(d_ids):
                s["default_mode"] = d_ids[i]
                self.schedule_save()

        d_row.connect("notify::selected", on_dm)
        g1.add(d_row)
        page.append(g1)

        g2 = Adw.PreferencesGroup(
            title="Направления кнопок и прокрутка",
            description="Если перепутаны влево/вправо или вверх/вниз на HID-ревизии TL-X1",
        )
        ix_row = Adw.SwitchRow(title="Поменять местами ◄ и ► (HID)", active=bool(s.get("hid_invert_x", False)))
        ix_row.connect("notify::active", lambda r, _: (s.__setitem__("hid_invert_x", bool(r.get_active())), self.schedule_save()))
        g2.add(ix_row)

        iy_row = Adw.SwitchRow(title="Поменять местами ▲ и ▼ (HID)", active=bool(s.get("hid_invert_y", False)))
        iy_row.connect("notify::active", lambda r, _: (s.__setitem__("hid_invert_y", bool(r.get_active())), self.schedule_save()))
        g2.add(iy_row)

        i_row = Adw.SwitchRow(title="Инвертировать прокрутку", active=bool(s.get("scroll_invert", False)))
        i_row.connect("notify::active", lambda r, _: (s.__setitem__("scroll_invert", bool(r.get_active())), self.schedule_save()))
        g2.add(i_row)

        f_row = Adw.SwitchRow(title="Листать активное окно (Hyprland)", active=bool(s.get("scroll_focused", False)))
        f_row.connect("notify::active", lambda r, _: (s.__setitem__("scroll_focused", bool(r.get_active())), self.schedule_save()))
        g2.add(f_row)
        page.append(g2)

        g3 = Adw.PreferencesGroup(title="Работа в фоне (systemd --user)")
        dm_entry = Adw.EntryRow(title="Фильтр имени устройства (минимум 3 символа)")
        dm_entry.set_text(str(s.get("device_match") or ""))
        dm_entry.set_show_apply_button(True)

        def on_dm_apply(r):
            val = r.get_text().strip()
            if val and len(val) < 3:
                self.set_subtitle("Фильтр слишком короткий (минимум 3 символа)")
                return
            s["device_match"] = val
            self.schedule_save()
            C.send_cmd({"cmd": "reload"})
            self.set_subtitle("Фильтр устройства применён")

        dm_entry.connect("apply", on_dm_apply)
        g3.add(dm_entry)

        sr = Adw.ActionRow(title="ring-remote.service", subtitle=f"Версия {C.VERSION} · демон работает в фоне")
        bb = Gtk.Box(spacing=6, valign=Gtk.Align.CENTER)
        en = Gtk.Button(label="Автозапуск вкл.")
        en.connect("clicked", lambda *_: self._svc("enable", "--now"))
        rs = Gtk.Button(label="Перезапустить")
        rs.connect("clicked", lambda *_: self._svc("restart"))
        st_b = Gtk.Button(label="Диагностика")
        st_b.connect("clicked", lambda *_: self._show_diagnostics())
        bb.append(en)
        bb.append(rs)
        bb.append(st_b)
        sr.add_suffix(bb)
        g3.add(sr)
        page.append(g3)

        self._set_page(self._wrap(page))

    def _show_diagnostics(self):
        ringd_py = Path(__file__).resolve().parent / "ringd.py"

        def worker():
            try:
                r = subprocess.run(
                    [sys.executable, str(ringd_py), "--check"],
                    capture_output=True,
                    text=True,
                    timeout=4.0,
                )
                txt = (r.stdout or "") + ("\n" + r.stderr if r.stderr else "")
            except Exception as e:
                txt = f"Не удалось выполнить диагностику: {e}"
            GLib.idle_add(self._present_diagnostics_dialog, txt.strip())

        threading.Thread(target=worker, daemon=True).start()

    def _present_diagnostics_dialog(self, txt: str):
        dlg = Gtk.Window(
            title="Диагностика TL-X1",
            transient_for=self.win,
            modal=True,
            default_width=560,
            default_height=420,
        )
        root = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12,
            margin_top=14,
            margin_bottom=14,
            margin_start=14,
            margin_end=14,
        )
        tv = Gtk.TextView(editable=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        tv.get_buffer().set_text(txt)
        sw = Gtk.ScrolledWindow(vexpand=True, hexpand=True)
        sw.set_child(tv)
        root.append(sw)
        cb = Gtk.Button(label="Закрыть", halign=Gtk.Align.END)
        cb.connect("clicked", lambda *_: dlg.close())
        root.append(cb)
        dlg.set_content(root)
        dlg.present()
        return False

    def _svc(self, *args):
        def worker():
            try:
                r = subprocess.run(
                    ["systemctl", "--user", *args, "ring-remote.service"],
                    capture_output=True,
                    text=True,
                    timeout=5.0,
                )
                if r.returncode == 0:
                    msg = "Служба ring-remote.service обновлена"
                else:
                    err = (r.stderr or r.stdout or f"код {r.returncode}").strip().splitlines()[0]
                    msg = f"Ошибка службы: {err[:60]}"
            except FileNotFoundError:
                msg = "systemctl не найден в системе"
            except Exception as e:
                msg = f"Ошибка службы: {e}"
            GLib.idle_add(self.set_subtitle, msg)

        threading.Thread(target=worker, daemon=True).start()

    def _start_daemon_now(self):
        ringd_py = Path(__file__).resolve().parent / "ringd.py"
        self.start_daemon_btn.set_sensitive(False)

        def worker():
            msg = "Демон запущен"
            started = False
            try:
                r = subprocess.run(
                    ["systemctl", "--user", "start", "ring-remote.service"],
                    capture_output=True,
                    text=True,
                    timeout=4.0,
                )
                started = r.returncode == 0
            except Exception:
                started = False
            if not started:
                try:
                    subprocess.Popen(
                        [sys.executable, str(ringd_py)],
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        start_new_session=True,
                    )
                    msg = "Демон ringd запущен в фоне"
                except Exception as e:
                    msg = f"Не удалось запустить демон: {e}"
            GLib.idle_add(self.start_daemon_btn.set_sensitive, True)
            GLib.idle_add(self.set_subtitle, msg)

        threading.Thread(target=worker, daemon=True).start()

    def open_new_mode_dialog(self):
        dlg = Gtk.Window(
            title="Новый режим",
            transient_for=self.win,
            modal=True,
            default_width=440,
            resizable=False,
        )
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        hb = Adw.HeaderBar()
        cb = Gtk.Button(label="Отмена")
        cb.connect("clicked", lambda *_: dlg.close())
        ok = Gtk.Button(label="Создать")
        ok.add_css_class("suggested-action")
        hb.pack_start(cb)
        hb.pack_end(ok)
        root.append(hb)

        body = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12,
            margin_top=14,
            margin_bottom=16,
            margin_start=16,
            margin_end=16,
        )
        grp = Adw.PreferencesGroup()
        nr = Adw.EntryRow(title="Название")
        nr.set_text(f"Режим {len(self.cfg['modes']) + 1}")
        grp.add(nr)

        tpl_row = Adw.ComboRow(title="Шаблон")
        tpl_row.set_model(Gtk.StringList.new([t[1] for t in C.MODE_TEMPLATES]))
        tpl_row.set_selected(3)
        tpl_row.set_subtitle(C.MODE_TEMPLATES[3][3])
        picked = [C.MODE_TEMPLATES[3][2]]
        strip, set_ic = _make_icon_strip(picked[0], lambda ic: picked.__setitem__(0, ic))

        def on_tpl(r, _):
            i = r.get_selected()
            if 0 <= i < len(C.MODE_TEMPLATES):
                r.set_subtitle(C.MODE_TEMPLATES[i][3])
                picked[0] = C.MODE_TEMPLATES[i][2]
                set_ic(picked[0])

        tpl_row.connect("notify::selected", on_tpl)
        grp.add(tpl_row)

        ir = Adw.ActionRow(title="Иконка (ч/б)")
        ir.add_suffix(strip)
        grp.add(ir)
        body.append(grp)
        root.append(body)

        def create(*_):
            i = tpl_row.get_selected()
            tpl = C.MODE_TEMPLATES[i][0] if 0 <= i < len(C.MODE_TEMPLATES) else "empty"
            nm = nr.get_text().strip() or f"Режим {len(self.cfg['modes']) + 1}"
            self.cfg["modes"].append(
                C.make_mode(name=nm, icon=picked[0], modes_existing=self.cfg["modes"], template=tpl, keymap=self.cfg["keymap"])
            )
            idx = len(self.cfg["modes"]) - 1
            dlg.close()
            self.rebuild_sidebar(idx)
            self.show_mode(idx)
            self.schedule_save()

        ok.connect("clicked", create)
        nr.connect("entry-activated", create)
        dlg.set_content(root)
        dlg.present()

    def move_mode(self, idx: int, delta: int):
        modes = self.cfg["modes"]
        new_idx = idx + delta
        if 0 <= idx < len(modes) and 0 <= new_idx < len(modes):
            modes[idx], modes[new_idx] = modes[new_idx], modes[idx]
            self.sel_mode = new_idx
            self.rebuild_sidebar(new_idx)
            self.show_mode(new_idx)
            self.schedule_save()

    def duplicate_mode(self, idx: int):
        modes = self.cfg["modes"]
        if 0 <= idx < len(modes):
            modes.insert(idx + 1, C.duplicate_mode(modes[idx], modes))
            self.sel_mode = idx + 1
            self.rebuild_sidebar(idx + 1)
            self.show_mode(idx + 1)
            self.schedule_save()

    def delete_mode(self, idx: int):
        modes = self.cfg["modes"]
        if len(modes) <= 1 or not (0 <= idx < len(modes)):
            return
        removed = modes.pop(idx)
        if self.cfg["settings"].get("default_mode") == removed["id"]:
            self.cfg["settings"]["default_mode"] = modes[0]["id"]
        ni = min(idx, len(modes) - 1)
        self.sel_mode = ni
        self.rebuild_sidebar(ni)
        self.show_mode(ni)
        self.schedule_save()

    def reload_from_disk(self):
        had_unsaved = bool(self._save_src)
        if self._save_src:
            GLib.source_remove(self._save_src)
            self._save_src = 0
        prev_id = self.cfg["modes"][self.sel_mode]["id"] if self.cfg and self.cfg["modes"] else ""
        try:
            self.cfg = C.load_config()
            self._config_error = None
            idx = next((i for i, m in enumerate(self.cfg["modes"]) if m["id"] == prev_id), 0)
            self.sel_mode = idx
            self.rebuild_sidebar(idx)
            self.show_mode(idx)
            C.send_cmd({"cmd": "reload"})
            self.set_subtitle("Конфиг перечитан" + (" (несохранённые правки сброшены)" if had_unsaved else ""))
        except Exception as e:
            self.set_subtitle(f"Ошибка чтения конфига: {e}")

    def schedule_save(self):
        if self._save_src:
            GLib.source_remove(self._save_src)
        self._save_src = GLib.timeout_add(300, self._do_save)

    def _do_save(self):
        self._save_src = 0
        try:
            self._save_config_guarded()
            self.set_subtitle("Сохранено " + time.strftime("%H:%M:%S"))
        except Exception as e:
            self.set_subtitle(f"Ошибка сохранения: {e}")
        return False

    def set_subtitle(self, text: str):
        self.title_widget.set_subtitle(text)
        if self._sub_src:
            GLib.source_remove(self._sub_src)

        def reset():
            self._sub_src = 0
            self.title_widget.set_subtitle(C.APP_SUBTITLE)
            return False

        self._sub_src = GLib.timeout_add_seconds(2, reset)

    def _flash(self, text: str):
        self.flash_label.set_text(text)
        self.flash_label.set_visible(True)
        if self._flash_src:
            GLib.source_remove(self._flash_src)

        def hide():
            self._flash_src = 0
            self.flash_label.set_visible(False)
            return False

        self._flash_src = GLib.timeout_add(850, hide)

    def update_status(self):
        st = C.read_state()
        try:
            fresh = isinstance(st, dict) and (time.time() - float(st.get("updated", 0)) < 5.0)
        except (TypeError, ValueError):
            fresh = False
        if not fresh:
            msg = "○ Демон не запущен — нажмите «Запустить демон» справа"
            if self._config_error:
                msg = f"○ {self._config_error} (сделаем .bak при сохранении)"
            self.status_label.set_text(msg)
            self.start_daemon_btn.set_visible(True)
            return True

        self.start_daemon_btn.set_visible(False)
        mid = st.get("mode_id") or ""
        if mid and mid != self.active_mode_id:
            self.active_mode_id = mid
            self._sync_header_dd()
            self._refresh_active_dots()

        err = st.get("error") or ""
        if err:
            self.status_label.set_text(f"○ Ошибка демона: {err}")
        elif not st.get("connected"):
            self.status_label.set_text("◌ Демон в фоне, пульт TL-X1 не виден (нажмите кнопку на пульте)")
        else:
            dev_info = ", ".join(st.get("devices") or [])
            txt = f"● Подключено ({dev_info}) | режим: {st.get('mode_name', '')}"
            if st.get("last_event"):
                txt += f" | {st['last_event']}"
            self.status_label.set_text(txt)

        lseq = st.get("learned_seq", 0)
        if self._learn_slot and st.get("learning"):
            self._learn_seen_active = True

        if self._learn_slot and lseq != self._last_learned_seq and st.get("learned_key"):
            self._last_learned_seq = lseq
            new_key = st["learned_key"]
            if new_key in C.FORBIDDEN_BUTTON_CODES:
                self._learn_slot = None
                self._learn_seen_active = False
                self._learn_started_at = 0.0
                if self._learn_btn is not None:
                    self._learn_btn.set_label("Определить кнопку с пульта")
                self.set_subtitle(f"Код {new_key} зарезервирован (используется декодером)")
                return True
            slot = self._learn_slot
            self._learn_slot = None
            self._learn_seen_active = False
            self._learn_started_at = 0.0
            old_key = self.cfg["keymap"][slot]
            dup_slot = next((s for s, k in self.cfg["keymap"].items() if s != slot and k == new_key), None)
            self.cfg["keymap"][slot] = new_key
            if slot in self._dpad_cells:
                self.cfg["buttons"].setdefault(new_key, self._dpad_cells[slot]["label"])
            if self.cfg["settings"].get("mode_button") == old_key and not dup_slot:
                self.cfg["settings"]["mode_button"] = new_key
            for m in self.cfg["modes"]:
                if new_key not in m["buttons"] or m["buttons"][new_key] == "none":
                    m["buttons"][new_key] = m["buttons"].get(old_key, "none")
            if self._save_src:
                GLib.source_remove(self._save_src)
                self._save_src = 0
            try:
                self._save_config_guarded()
                C.send_cmd({"cmd": "reload"})
            except Exception as e:
                self.set_subtitle(f"Ошибка сохранения: {e}")
            if slot in self._dpad_cells:
                self._select_slot(slot)
                self._dpad_cells[slot]["summary"].set_text(
                    action_summary(self._dpad_mode["buttons"].get(new_key, "none"), self._app_names)
                )
            if dup_slot:
                self.set_subtitle(f"Привязано к {new_key} (совпадает со слотом {dup_slot})")
            else:
                self.set_subtitle(f"Кнопка привязана к {new_key}")
        elif self._learn_slot and not st.get("learning") and (
            self._learn_seen_active or (time.monotonic() - self._learn_started_at > 2.5)
        ):
            self._learn_slot = None
            self._learn_seen_active = False
            self._learn_started_at = 0.0
            if self._learn_btn is not None:
                self._learn_btn.set_label("Определить кнопку с пульта")
            self.set_subtitle("Ожидание кнопки завершено")
        elif not self._flash_inited:
            self._last_learned_seq = lseq

        seq = st.get("event_seq")
        if not self._flash_inited:
            self._flash_inited = True
            self._last_flash = seq
        elif st.get("last_event") and seq != self._last_flash:
            self._last_flash = seq
            self._flash(st["last_event"])
        return True


def main():
    app = RingApp(open_settings="--settings" in sys.argv)
    return app.run([a for a in sys.argv if a != "--settings"])


if __name__ == "__main__":
    sys.exit(main())
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango  # noqa: E402
from evdev import ecodes  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402

KEYSYM_MAP = {
    "space": "KEY_SPACE",
    "Return": "KEY_ENTER",
    "KP_Enter": "KEY_KPENTER",
    "Escape": "KEY_ESC",
    "BackSpace": "KEY_BACKSPACE",
    "Tab": "KEY_TAB",
    "ISO_Left_Tab": "KEY_TAB",
    "Delete": "KEY_DELETE",
    "Insert": "KEY_INSERT",
    "Home": "KEY_HOME",
    "End": "KEY_END",
    "Page_Up": "KEY_PAGEUP",
    "Page_Down": "KEY_PAGEDOWN",
    "Left": "KEY_LEFT",
    "Right": "KEY_RIGHT",
    "Up": "KEY_UP",
    "Down": "KEY_DOWN",
    "minus": "KEY_MINUS",
    "equal": "KEY_EQUAL",
    "bracketleft": "KEY_LEFTBRACE",
    "bracketright": "KEY_RIGHTBRACE",
    "backslash": "KEY_BACKSLASH",
    "semicolon": "KEY_SEMICOLON",
    "apostrophe": "KEY_APOSTROPHE",
    "grave": "KEY_GRAVE",
    "comma": "KEY_COMMA",
    "period": "KEY_DOT",
    "slash": "KEY_SLASH",
    "underscore": "KEY_MINUS",
    "plus": "KEY_EQUAL",
    "braceleft": "KEY_LEFTBRACE",
    "braceright": "KEY_RIGHTBRACE",
    "bar": "KEY_BACKSLASH",
    "colon": "KEY_SEMICOLON",
    "quotedbl": "KEY_APOSTROPHE",
    "asciitilde": "KEY_GRAVE",
    "less": "KEY_COMMA",
    "greater": "KEY_DOT",
    "question": "KEY_SLASH",
    "exclam": "KEY_1",
    "at": "KEY_2",
    "numbersign": "KEY_3",
    "dollar": "KEY_4",
    "percent": "KEY_5",
    "asciicircum": "KEY_6",
    "ampersand": "KEY_7",
    "asterisk": "KEY_8",
    "parenleft": "KEY_9",
    "parenright": "KEY_0",
    "Print": "KEY_SYSRQ",
    "Menu": "KEY_MENU",
    "Caps_Lock": "KEY_CAPSLOCK",
    "KP_0": "KEY_KP0",
    "KP_1": "KEY_KP1",
    "KP_2": "KEY_KP2",
    "KP_3": "KEY_KP3",
    "KP_4": "KEY_KP4",
    "KP_5": "KEY_KP5",
    "KP_6": "KEY_KP6",
    "KP_7": "KEY_KP7",
    "KP_8": "KEY_KP8",
    "KP_9": "KEY_KP9",
    "KP_Add": "KEY_KPPLUS",
    "KP_Subtract": "KEY_KPMINUS",
    "KP_Multiply": "KEY_KPASTERISK",
    "KP_Divide": "KEY_KPSLASH",
    "KP_Decimal": "KEY_KPDOT",
}
for _i in range(1, 13):
    KEYSYM_MAP[f"F{_i}"] = f"KEY_F{_i}"


def keyname_from_keyval(keyval, keycode: int = 0):
    name = Gdk.keyval_name(keyval) or ""
    if name in KEYSYM_MAP:
        return KEYSYM_MAP[name]
    if len(name) == 1 and name.isascii() and name.isalnum():
        return "KEY_" + name.upper()
    if keycode and keycode > 8:
        n = ecodes.bytype[ecodes.EV_KEY].get(keycode - 8)
        if isinstance(n, (list, tuple)):
            names = list(n)
            n = next((x for x in names if x in C.BUTTON_LABELS), None)
            if n is None:
                n = next(
                    (x for x in names if x.startswith("KEY_") and x != "KEY_MIN_INTERESTING"),
                    names[0] if names else None,
                )
        if n and n.startswith("KEY_"):
            return n
    return None


def mod_ev_name(sym: str):
    return {
        "Control_L": "KEY_LEFTCTRL",
        "Control_R": "KEY_RIGHTCTRL",
        "Alt_L": "KEY_LEFTALT",
        "Alt_R": "KEY_RIGHTALT",
        "Shift_L": "KEY_LEFTSHIFT",
        "Shift_R": "KEY_RIGHTSHIFT",
        "Super_L": "KEY_LEFTMETA",
        "Super_R": "KEY_RIGHTMETA",
        "Meta_L": "KEY_LEFTMETA",
        "Meta_R": "KEY_RIGHTMETA",
    }.get(sym)


def _is_daemon_fresh() -> bool:
    st = C.read_state()
    if not isinstance(st, dict):
        return False
    try:
        return time.time() - float(st.get("updated", 0)) < 5.0
    except (TypeError, ValueError):
        return False


def action_summary(raw: str, app_names=None) -> str:
    preset, param = C.parse_action(raw)
    table = {
        "none": "—",
        "volume_up": "Звук +",
        "volume_down": "Звук −",
        "volume_mute": "Mute",
        "media_play_pause": "Play/Pause",
        "media_next": "След.",
        "media_prev": "Пред.",
        "media_stop": "Стоп",
        "brightness_up": "Ярк. +",
        "brightness_down": "Ярк. −",
        "click_left": "ЛКМ",
        "click_right": "ПКМ",
        "click_middle": "СКМ",
        "workspace_next": "Стол →",
        "workspace_prev": "← Стол",
        "window_next": "Окно →",
        "window_prev": "← Окно",
        "window_close": "Закрыть",
        "window_fullscreen": "Полн. экр.",
        "window_float": "Плавающее",
        "launcher": "Лаунчер",
        "dashboard": "Дашборд",
        "session": "Сессия",
        "mode_next": "Режим →",
        "mode_prev": "← Режим",
    }
    if preset in table:
        return table[preset]
    if preset == "exec":
        return (str(param or "").split(" ", 1)[0])[:14] or "Команда"
    if preset == "app":
        p = str(param or "").strip()
        if app_names and p in app_names:
            return app_names[p][:14]
        return (p[:-8].split(".")[-1] if p.endswith(".desktop") else p)[:14] or "Приложение"
    if preset == "url":
        p = str(param or "").strip()
        for pref in ("https://", "http://", "www."):
            if p.startswith(pref):
                p = p[len(pref):]
        return p.split("/", 1)[0][:14] or "Сайт"
    if preset.startswith("scroll_"):
        arrow = {"up": "↑", "down": "↓", "left": "←", "right": "→"}.get(preset.split("_", 1)[1], "")
        return f"Скролл {arrow} {param}"
    if preset == "workspace_num":
        return f"Стол {param}"
    if preset == "mode_set":
        return "Режим..."
    if preset == "key":
        return str(param or "").replace("KEY_", "")[:14]
    if preset == "text":
        return "Текст"
    return (str(param) if param else "—")[:14]


APP_CSS = """
.ring-card {
    background-color: alpha(@window_fg_color, 0.05);
    border: 1px solid alpha(@window_fg_color, 0.14);
    border-radius: 16px;
    padding: 16px;
}
.ring-pad-btn {
    min-width: 74px;
    min-height: 74px;
    border-radius: 37px;
    padding: 2px;
    border: 1px solid alpha(@window_fg_color, 0.25);
}
.ring-heart-btn {
    min-width: 72px;
    min-height: 72px;
    border-radius: 36px;
    padding: 2px;
    border: 2px solid alpha(@window_fg_color, 0.35);
}
.ring-bot-btn {
    min-width: 84px;
    min-height: 56px;
    border-radius: 20px;
    padding: 4px 8px;
    border: 1px solid alpha(@window_fg_color, 0.25);
}
.ring-pad-btn:checked, .ring-heart-btn:checked, .ring-bot-btn:checked {
    background-color: @window_fg_color;
    color: @window_bg_color;
    border-color: @window_fg_color;
}
.ring-glyph { font-size: 18px; font-weight: 800; }
.ring-btn-summary { font-size: 10px; opacity: 0.72; }
.ring-icon-btn { min-width: 34px; min-height: 34px; padding: 4px; border-radius: 8px; }
.ring-icon-btn:checked { background-color: @window_fg_color; color: @window_bg_color; }
.ring-flash {
    background-color: alpha(@window_fg_color, 0.92);
    color: @window_bg_color;
    border-radius: 14px;
    padding: 14px 28px;
    font-size: 18px;
    font-weight: 700;
}
"""

_CSS_INSTALLED = False


def install_css():
    global _CSS_INSTALLED
    if _CSS_INSTALLED:
        return
    display = Gdk.Display.get_default()
    if display is None:
        return
    provider = Gtk.CssProvider()
    try:
        provider.load_from_data(APP_CSS)
    except Exception:
        encoded = APP_CSS.encode("utf-8")
        provider.load_from_data(encoded, len(encoded))
    Gtk.StyleContext.add_provider_for_display(
        display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )
    _CSS_INSTALLED = True


def _load_installed_apps():
    apps = []
    seen = set()
    try:
        all_apps = Gio.AppInfo.get_all()
    except Exception:
        all_apps = []
    for info in all_apps:
        try:
            if not info.should_show():
                continue
            aid = (info.get_id() or info.get_executable() or "").strip()
            if not aid or aid in seen:
                continue
            seen.add(aid)
            name = (info.get_display_name() or info.get_name() or aid).strip()
            exe = (info.get_executable() or "").strip()
            apps.append({
                "id": aid,
                "name": name,
                "info": info,
                "search": f"{name} {aid} {exe}".lower(),
            })
        except Exception:
            continue
    apps.sort(key=lambda a: a["name"].lower())
    return apps


def _make_icon_strip(selected_icon: str, on_pick):
    box = Gtk.FlowBox(
        selection_mode=Gtk.SelectionMode.NONE,
        max_children_per_line=6,
        column_spacing=4,
        row_spacing=4,
    )
    btns = []
    guard = [False]

    def set_selected(icon_name: str):
        guard[0] = True
        for ic, b in btns:
            b.set_active(ic == icon_name)
        guard[0] = False

    for icon_name, tip in C.MONO_ICONS:
        b = Gtk.ToggleButton(tooltip_text=tip)
        b.add_css_class("flat")
        b.add_css_class("ring-icon-btn")
        b.set_child(Gtk.Image.new_from_icon_name(icon_name))
        b.set_active(icon_name == selected_icon)
        btns.append((icon_name, b))

        def on_toggled(btn, ic=icon_name):
            if guard[0]:
                return
            set_selected(ic)
            on_pick(ic)

        b.connect("toggled", on_toggled)
        box.append(b)

    return box, set_selected


class ActionPicker(Gtk.Box):
    def __init__(self, app, container: dict, key: str, raw: str, on_change=None):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.app = app
        self.container = container
        self.key = key
        self.on_change = on_change
        self._loading = True
        self.held_mods = set()
        self.mode_dd = None
        self._mode_ids = []
        self.presets = {p[0]: p for p in C.ACTION_PRESETS}
        self.preset_ids = [p[0] for p in C.ACTION_PRESETS]

        self.dropdown = Gtk.DropDown.new_from_strings([p[1] for p in C.ACTION_PRESETS])
        self.dropdown.set_valign(Gtk.Align.CENTER)
        self.append(self.dropdown)

        self.entry = Gtk.Entry(width_chars=20, max_width_chars=48, hexpand=True, valign=Gtk.Align.CENTER)
        self.append(self.entry)

        self.app_btn = Gtk.Button(valign=Gtk.Align.CENTER, tooltip_text="Выбрать установленное приложение")
        self.app_btn.set_child(Gtk.Image.new_from_icon_name("view-list-symbolic"))
        self.app_btn.connect("clicked", lambda *_: self.app.open_app_chooser(self._on_app_picked))
        self.append(self.app_btn)

        self.test_btn = Gtk.Button(label="Тест", valign=Gtk.Align.CENTER, tooltip_text="Выполнить сейчас")
        self.test_btn.connect("clicked", lambda *_: self._test_action())
        self.append(self.test_btn)

        self.spin = Gtk.SpinButton.new_with_range(1, 50, 1)
        self.spin.set_valign(Gtk.Align.CENTER)
        self.append(self.spin)

        self.capture_btn = Gtk.ToggleButton(
            valign=Gtk.Align.CENTER,
            tooltip_text="Записать клавишу или сочетание (Esc — отмена)",
        )
        self.capture_btn.set_child(Gtk.Image.new_from_icon_name("input-keyboard-symbolic"))
        self.append(self.capture_btn)

        self.dropdown.connect("notify::selected", self._on_preset_changed)
        self.entry.connect("changed", self._on_changed)
        self.spin.connect("value-changed", self._on_changed)
        self.capture_btn.connect("toggled", self._on_capture_toggled)

        self._loading = False
        self.set_raw(raw)

    def _on_app_picked(self, item):
        self.entry.set_text(item["id"])
        self._store()

    def _configure(self, preset_id: str, param):
        kind = self.presets[preset_id][2]
        for w in (self.entry, self.app_btn, self.test_btn, self.capture_btn, self.spin):
            w.set_visible(False)
        if self.mode_dd is not None:
            self.mode_dd.set_visible(False)

        if kind == "command":
            self.entry.set_placeholder_text("вставь команду как для терминала")
            self.entry.set_text(str(param or ""))
            self.entry.set_visible(True)
            self.test_btn.set_visible(True)
        elif kind == "app":
            self.entry.set_placeholder_text("firefox.desktop или команда")
            self.entry.set_text(str(param or ""))
            self.entry.set_visible(True)
            self.app_btn.set_visible(True)
            self.test_btn.set_visible(True)
        elif kind == "url":
            self.entry.set_placeholder_text("https://youtube.com")
            self.entry.set_text(str(param or ""))
            self.entry.set_visible(True)
            self.test_btn.set_visible(True)
        elif kind in ("scroll_amount", "workspace_num"):
            hi = 50 if kind == "scroll_amount" else 99
            self.spin.set_range(1, hi)
            self.spin.set_increments(1, 5)
            try:
                default = 3 if kind == "scroll_amount" else 1
                self.spin.set_value(float(max(1, min(hi, int(param if param is not None else default)))))
            except (TypeError, ValueError):
                self.spin.set_value(3.0 if kind == "scroll_amount" else 1.0)
            self.spin.set_visible(True)
        elif kind == "key":
            self.entry.set_placeholder_text("KEY_UP или KEY_LEFTCTRL+KEY_C")
            self.entry.set_text(str(param or ""))
            self.entry.set_visible(True)
            self.capture_btn.set_visible(True)
        elif kind in ("text", "raw"):
            self.entry.set_placeholder_text("текст для ввода" if kind == "text" else "exec:...")
            self.entry.set_text(str(param or ""))
            self.entry.set_visible(True)
        elif kind == "mode_id":
            if self.mode_dd is None:
                self.mode_dd = Gtk.DropDown.new_from_strings(["(нет)"])
                self.mode_dd.set_valign(Gtk.Align.CENTER)
                self.mode_dd.connect("notify::selected", self._on_changed)
                self.append(self.mode_dd)
            modes = self.app.cfg["modes"]
            self._mode_ids = [m["id"] for m in modes]
            self.mode_dd.set_model(Gtk.StringList.new([m.get("name", "") for m in modes] or ["(нет)"]))
            self.mode_dd.set_selected(self._mode_ids.index(param) if param in self._mode_ids else 0)
            self.mode_dd.set_visible(True)

    def _test_action(self):
        raw = self.container.get(self.key, "none")
        preset, param = C.parse_action(raw)
        val = (str(param or "")).strip()
        if preset in ("exec", "app", "url", "text") and not val:
            self.app.set_subtitle("Сначала заполните поле команды / адреса")
            return
        if not raw or raw == "none":
            self.app.set_subtitle("Действие не выбрано")
            return
        if _is_daemon_fresh():
            C.send_cmd({"cmd": "run_action", "action": raw})
            self.app.set_subtitle(f"Отправлено демону: {raw}")
            return
        try:
            if preset == "exec" and val:
                subprocess.Popen(
                    val,
                    shell=True,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
            elif preset == "url" and val:
                Gio.AppInfo.launch_default_for_uri(val if "://" in val else "https://" + val, None)
            elif preset == "app" and val:
                item = self.app.find_app_by_id(val)
                if item is not None:
                    item["info"].launch([], None)
                else:
                    subprocess.Popen(
                        shlex.split(val),
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        start_new_session=True,
                    )
            else:
                self.app.set_subtitle("Для теста клавиши/скролла запустите демон ringd")
                return
            self.app.set_subtitle(f"Запуск: {val}")
        except Exception as e:
            self.app.set_subtitle(f"Ошибка: {e}")

    def set_raw(self, raw: str):
        preset, param = C.parse_action(raw)
        if preset not in self.presets:
            preset, param = "raw", (raw if raw and raw != "none" else "")
        self._loading = True
        self.dropdown.set_selected(self.preset_ids.index(preset))
        self._configure(preset, param)
        self._loading = False

    def refresh_mode_list(self):
        sel = self.dropdown.get_selected()
        if sel < 0 or sel >= len(self.preset_ids):
            return
        if self.presets[self.preset_ids[sel]][2] != "mode_id" or self.mode_dd is None:
            return
        self._loading = True
        modes = self.app.cfg["modes"]
        self._mode_ids = [m["id"] for m in modes]
        prev = self.mode_dd.get_selected()
        self.mode_dd.set_model(Gtk.StringList.new([m.get("name", "") for m in modes] or ["(нет)"]))
        self.mode_dd.set_selected(min(max(prev, 0), max(0, len(modes) - 1)))
        self._loading = False

    def _on_preset_changed(self, *_):
        if self._loading:
            return
        sel = self.dropdown.get_selected()
        if sel < 0 or sel >= len(self.preset_ids):
            return
        preset = self.preset_ids[sel]
        kind = self.presets[preset][2]
        if kind == "scroll_amount":
            default = 3
        elif kind == "workspace_num":
            default = 1
        elif kind == "mode_id":
            modes = self.app.cfg["modes"]
            default = modes[0]["id"] if modes else ""
        else:
            default = ""
        self._loading = True
        self._configure(preset, default)
        self._loading = False
        self._store()

    def _on_changed(self, *_):
        if not self._loading:
            self._store()

    def _store(self):
        sel = self.dropdown.get_selected()
        if sel < 0 or sel >= len(self.preset_ids):
            return
        preset = self.preset_ids[sel]
        kind = self.presets[preset][2]
        param = None
        if kind in ("scroll_amount", "workspace_num"):
            param = int(self.spin.get_value())
        elif kind in ("command", "app", "url", "key", "text", "raw"):
            param = self.entry.get_text()
        elif kind == "mode_id" and self.mode_dd is not None:
            idx = self.mode_dd.get_selected()
            param = self._mode_ids[idx] if 0 <= idx < len(self._mode_ids) else ""
        self.container[self.key] = C.build_action(preset, param)
        if self.on_change is not None:
            try:
                self.on_change(self.container[self.key])
            except Exception:
                pass
        self.app.schedule_save()

    def _on_capture_toggled(self, btn):
        if self._loading:
            return
        if btn.get_active():
            self.held_mods.clear()
            self.app.set_capture(self)
        else:
            self.app.clear_capture(self)

    def capture_press(self, keyval, keycode, state):
        mod = mod_ev_name(Gdk.keyval_name(keyval) or "")
        if mod:
            self.held_mods.add(mod)
            return True
        kn = keyname_from_keyval(keyval, keycode)
        if not kn:
            return True
        mods = []
        for names, attr in (
            (("KEY_LEFTCTRL", "KEY_RIGHTCTRL"), "CONTROL_MASK"),
            (("KEY_LEFTALT", "KEY_RIGHTALT"), "ALT_MASK"),
            (("KEY_LEFTSHIFT", "KEY_RIGHTSHIFT"), "SHIFT_MASK"),
            (("KEY_LEFTMETA", "KEY_RIGHTMETA"), "SUPER_MASK"),
        ):
            mask = int(getattr(Gdk.ModifierType, attr, 0))
            held = [n for n in names if n in self.held_mods]
            if held:
                mods.append(held[0])
            elif state & mask:
                mods.append(names[0])
        if kn == "KEY_ESC" and not mods:
            self.held_mods.clear()
            self.capture_btn.set_active(False)
            return True
        self.held_mods.clear()
        self.entry.set_text("+".join(mods + [kn]))
        self._store()
        self.capture_btn.set_active(False)
        return True

    def capture_release(self, keyval):
        mod = mod_ev_name(Gdk.keyval_name(keyval) or "")
        if mod:
            self.held_mods.discard(mod)


class RingApp(Adw.Application):
    def __init__(self, open_settings: bool = False):
        super().__init__(
            application_id="io.github.ringremote.RingRemote",
            flags=Gio.ApplicationFlags.DEFAULT_FLAGS,
        )
        self.open_settings = open_settings
        self.win = None
        self.cfg = None
        self.sel_mode = 0
        self.active_mode_id = ""
        self.capturing = None
        self._save_src = 0
        self._sub_src = 0
        self._flash_src = 0
        self._status_src = 0
        self._config_error = None
        self._backed_up_corrupt = False
        self._rebuilding = False
        self._selecting = False
        self._syncing_dd = False
        self._mode_rows = {}
        self._profiles_row = None
        self._settings_row = None
        self._mode_dd_ids = []
        self._apps_cache = None
        self._app_names = {}
        self._flash_inited = False
        self._last_flash = None
        self._learn_slot = None
        self._learn_started_at = 0.0
        self._learn_seen_active = False
        self._last_learned_seq = 0
        self._dpad_cells = {}
        self._dpad_slot = None
        self._learn_btn = None
        self._slot_title = None
        self.connect("activate", self.on_activate)

    def get_installed_apps(self, refresh: bool = False):
        if self._apps_cache is None or refresh:
            self._apps_cache = _load_installed_apps()
            self._app_names = {a["id"]: a["name"] for a in self._apps_cache}
        return self._apps_cache

    def find_app_by_id(self, app_id: str):
        return next((a for a in self.get_installed_apps() if a["id"] in (app_id, app_id + ".desktop")), None)

    def open_app_chooser(self, on_pick):
        apps = self.get_installed_apps(refresh=True)
        dlg = Gtk.Window(
            title="Выбор приложения",
            transient_for=self.win,
            modal=True,
            default_width=440,
            default_height=520,
        )
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        hb = Adw.HeaderBar()
        cb = Gtk.Button(label="Отмена")
        cb.connect("clicked", lambda *_: dlg.close())
        ok = Gtk.Button(label="Выбрать", sensitive=False)
        ok.add_css_class("suggested-action")
        hb.pack_start(cb)
        hb.pack_end(ok)
        root.append(hb)

        search = Gtk.SearchEntry(
            placeholder_text="Поиск по названию или команде...",
            margin_start=12,
            margin_end=12,
            margin_top=10,
            margin_bottom=8,
        )
        root.append(search)

        lb = Gtk.ListBox(
            selection_mode=Gtk.SelectionMode.SINGLE,
            margin_start=12,
            margin_end=12,
            margin_bottom=12,
        )
        lb.add_css_class("boxed-list")
        for a in apps:
            row = Gtk.ListBoxRow()
            bx = Gtk.Box(spacing=10, margin_start=10, margin_end=10, margin_top=7, margin_bottom=7)
            bx.append(Gtk.Image.new_from_icon_name("application-x-executable-symbolic"))
            tx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
            tx.append(Gtk.Label(label=a["name"], xalign=0, ellipsize=Pango.EllipsizeMode.END))
            il = Gtk.Label(label=a["id"], xalign=0, ellipsize=Pango.EllipsizeMode.END)
            il.add_css_class("dim-label")
            il.add_css_class("caption")
            tx.append(il)
            bx.append(tx)
            row.set_child(bx)
            row._app_item = a
            lb.append(row)

        lb.set_filter_func(lambda r: search.get_text().strip().lower() in r._app_item["search"])
        search.connect("search-changed", lambda *_: lb.invalidate_filter())

        def finish():
            r = lb.get_selected_row()
            if r is not None:
                item = r._app_item
                dlg.close()
                on_pick(item)

        lb.connect("row-selected", lambda _, r: ok.set_sensitive(r is not None))
        lb.connect("row-activated", lambda *_: finish())
        ok.connect("clicked", lambda *_: finish())

        sw = Gtk.ScrolledWindow(vexpand=True, hexpand=True)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_child(lb)
        root.append(sw)

        dlg.set_content(root)
        dlg.present()
        search.grab_focus()

    def on_activate(self, *_):
        if self.win is not None:
            if self.open_settings and self._settings_row is not None:
                self._select_row(self._settings_row)
                self.show_settings()
            self.win.present()
            return

        Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK)
        install_css()
        self.get_installed_apps()

        self.cfg, self._config_error = C.load_config_safe()
        self._backed_up_corrupt = False

        dm = self.cfg["settings"].get("default_mode", "")
        self.sel_mode = next((i for i, m in enumerate(self.cfg["modes"]) if m["id"] == dm), 0)
        self.active_mode_id = self.cfg["modes"][self.sel_mode]["id"]

        self.win = Adw.ApplicationWindow(
            application=self,
            title=C.APP_NAME,
            default_width=940,
            default_height=700,
        )
        self.win.set_size_request(720, 480)
        self.win.connect("close-request", self._on_close_request)

        header = Adw.HeaderBar()
        self.title_widget = Adw.WindowTitle(title=C.APP_NAME, subtitle=C.APP_SUBTITLE)
        header.set_title_widget(self.title_widget)

        mode_box = Gtk.Box(spacing=6, valign=Gtk.Align.CENTER)
        ml = Gtk.Label(label="Режим:")
        ml.add_css_class("dim-label")
        self.header_mode_dd = Gtk.DropDown.new_from_strings(["—"])
        self.header_mode_dd.set_tooltip_text("Переключить активный режим на пульте")
        self.header_mode_dd.connect("notify::selected", self._on_header_mode_changed)
        mode_box.append(ml)
        mode_box.append(self.header_mode_dd)
        header.pack_start(mode_box)

        reload_btn = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text="Перечитать конфиг с диска")
        reload_btn.connect("clicked", lambda *_: self.reload_from_disk())
        header.pack_end(reload_btn)

        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(header)

        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL, vexpand=True, hexpand=True, position=235)
        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.sidebar = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        self.sidebar.add_css_class("navigation-sidebar")
        self.sidebar.connect("row-selected", self._on_row_selected)

        sw = Gtk.ScrolledWindow(vexpand=True, hexpand=True)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_child(self.sidebar)
        side.append(sw)

        add_btn = Gtk.Button(
            label="+ Добавить режим",
            margin_top=8,
            margin_bottom=8,
            margin_start=10,
            margin_end=10,
        )
        add_btn.connect("clicked", lambda *_: self.open_new_mode_dialog())
        side.append(add_btn)
        paned.set_start_child(side)
        paned.set_shrink_start_child(False)

        self.content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, vexpand=True)
        paned.set_end_child(self.content)
        paned.set_shrink_end_child(False)
        toolbar.set_content(paned)

        self.overlay = Gtk.Overlay(child=toolbar)
        self.flash_label = Gtk.Label(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, visible=False)
        self.flash_label.add_css_class("ring-flash")
        self.overlay.add_overlay(self.flash_label)

        status_bar = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=8,
            margin_top=4,
            margin_bottom=4,
            margin_start=12,
            margin_end=12,
        )
        self.status_label = Gtk.Label(
            xalign=0,
            hexpand=True,
            ellipsize=Pango.EllipsizeMode.END,
        )
        self.status_label.add_css_class("dim-label")
        self.status_label.add_css_class("caption")
        self.start_daemon_btn = Gtk.Button(label="Запустить демон", visible=False)
        self.start_daemon_btn.add_css_class("suggested-action")
        self.start_daemon_btn.connect("clicked", lambda *_: self._start_daemon_now())
        status_bar.append(self.status_label)
        status_bar.append(self.start_daemon_btn)
        toolbar.add_bottom_bar(status_bar)
        self.win.set_content(self.overlay)

        kc = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        kc.connect("key-pressed", self._on_key_pressed)
        kc.connect("key-released", self._on_key_released)
        self.win.add_controller(kc)

        self.win.present()
        if self.open_settings:
            self.rebuild_sidebar("settings")
        else:
            self.rebuild_sidebar(self.sel_mode)
            self.show_mode(self.sel_mode)
        self.update_status()
        self._status_src = GLib.timeout_add(300, self.update_status)
        if self._config_error:
            self.set_subtitle(f"Внимание: {self._config_error}")

    def _on_key_pressed(self, controller, keyval, keycode, state):
        if self.capturing is None:
            return False
        return self.capturing.capture_press(keyval, keycode, state)

    def _on_key_released(self, controller, keyval, keycode, state):
        if self.capturing is None:
            return False
        self.capturing.capture_release(keyval)
        return True

    def _save_config_guarded(self):
        if self._config_error and not self._backed_up_corrupt:
            C.backup_corrupt_config()
            self._backed_up_corrupt = True
            self._config_error = None
        C.save_config(self.cfg)

    def _cancel_learn_if_active(self):
        if self._learn_slot is not None:
            self._learn_slot = None
            self._learn_seen_active = False
            self._learn_started_at = 0.0
            C.send_cmd({"cmd": "learn_cancel"})

    def _on_close_request(self, *_):
        self._cancel_learn_if_active()
        for attr in ("_status_src", "_sub_src", "_flash_src"):
            src = getattr(self, attr, 0)
            if src:
                GLib.source_remove(src)
                setattr(self, attr, 0)
        if self._save_src:
            GLib.source_remove(self._save_src)
            self._save_src = 0
            try:
                self._save_config_guarded()
            except Exception as e:
                print(f"ошибка сохранения при закрытии: {e}", file=sys.stderr)
        return False

    def _sync_header_dd(self):
        self._syncing_dd = True
        modes = self.cfg["modes"]
        self._mode_dd_ids = [m["id"] for m in modes]
        self.header_mode_dd.set_model(Gtk.StringList.new([m.get("name", "") for m in modes] or ["—"]))
        if self.active_mode_id in self._mode_dd_ids:
            self.header_mode_dd.set_selected(self._mode_dd_ids.index(self.active_mode_id))
        self._syncing_dd = False

    def _on_header_mode_changed(self, dd, _):
        if self._syncing_dd:
            return
        sel = dd.get_selected()
        if 0 <= sel < len(self._mode_dd_ids):
            mid = self._mode_dd_ids[sel]
            self.active_mode_id = mid
            C.send_cmd({"cmd": "set_mode", "mode_id": mid})
            self._refresh_active_dots()
            self.set_subtitle(f"Активный режим: {self.cfg['modes'][sel]['name']}")

    def _refresh_active_dots(self):
        for mid, row in self._mode_rows.items():
            row._dot.set_text("●" if mid == self.active_mode_id else "")

    def set_capture(self, p):
        old = self.capturing
        self.capturing = p
        if old is not None and old is not p:
            old.capture_btn.set_active(False)

    def clear_capture(self, p):
        if self.capturing is p:
            self.capturing = None

    def stop_capture(self):
        p = self.capturing
        self.capturing = None
        if p is not None:
            try:
                p.capture_btn.set_active(False)
            except Exception:
                pass

    def _make_nav_row(self, icon_name: str, label: str, kind: str, mode_id=None):
        row = Gtk.ListBoxRow()
        box = Gtk.Box(spacing=10, margin_start=12, margin_end=12, margin_top=9, margin_bottom=9)
        img = Gtk.Image.new_from_icon_name(icon_name)
        lbl = Gtk.Label(label=label, xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END)
        dot = Gtk.Label(label="●" if mode_id and mode_id == self.active_mode_id else "")
        box.append(img)
        box.append(lbl)
        box.append(dot)
        row.set_child(box)
        row._kind = kind
        row._mode_id = mode_id
        row._img = img
        row._lbl = lbl
        row._dot = dot
        return row

    def rebuild_sidebar(self, select_idx=None):
        self._rebuilding = True
        child = self.sidebar.get_row_at_index(0)
        while child is not None:
            self.sidebar.remove(child)
            child = self.sidebar.get_row_at_index(0)

        self._mode_rows = {}
        for m in self.cfg["modes"]:
            r = self._make_nav_row(m.get("icon", "audio-headphones-symbolic"), m.get("name", ""), "mode", m["id"])
            self.sidebar.append(r)
            self._mode_rows[m["id"]] = r

        self._profiles_row = self._make_nav_row("folder-documents-symbolic", "Конфиги", "profiles")
        self._settings_row = self._make_nav_row("emblem-system-symbolic", "Настройки", "settings")
        self.sidebar.append(self._profiles_row)
        self.sidebar.append(self._settings_row)
        self._rebuilding = False
        self._sync_header_dd()

        if select_idx == "settings":
            self._select_row(self._settings_row)
            self.show_settings()
        elif select_idx == "profiles":
            self._select_row(self._profiles_row)
            self.show_profiles()
        elif self.cfg["modes"]:
            self.sel_mode = max(0, min(int(select_idx or 0), len(self.cfg["modes"]) - 1))
            self._select_row(self._mode_rows[self.cfg["modes"][self.sel_mode]["id"]])

    def _select_row(self, row):
        self._selecting = True
        self.sidebar.select_row(row)
        self._selecting = False

    def _on_row_selected(self, _, row):
        if row is None or self._rebuilding or self._selecting:
            return
        if row._kind == "settings":
            self.show_settings()
            return
        if row._kind == "profiles":
            self.show_profiles()
            return
        for i, m in enumerate(self.cfg["modes"]):
            if m["id"] == row._mode_id:
                self.sel_mode = i
                self.show_mode(i)
                return

    def _set_page(self, widget):
        self.stop_capture()
        self._cancel_learn_if_active()
        old = self.content.get_first_child()
        while old is not None:
            self.content.remove(old)
            old = self.content.get_first_child()
        self.content.append(widget)

    def _wrap(self, box):
        sw = Gtk.ScrolledWindow(vexpand=True, hexpand=True)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        clamp = Adw.Clamp(
            child=box,
            maximum_size=900,
            margin_top=16,
            margin_bottom=24,
            margin_start=12,
            margin_end=12,
        )
        sw.set_child(clamp)
        return sw

    def show_mode(self, idx: int):
        modes = self.cfg["modes"]
        if not modes:
            return
        idx = max(0, min(idx, len(modes) - 1))
        mode = modes[idx]
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)

        g_mode = Adw.PreferencesGroup(title="Режим")
        name_row = Adw.EntryRow(title="Название режима")
        name_row.set_text(mode.get("name", ""))

        def on_name(row, _):
            mode["name"] = row.get_text()
            if mode["id"] in self._mode_rows:
                self._mode_rows[mode["id"]]._lbl.set_text(mode["name"])
            self._sync_header_dd()
            for p in self._all_pickers():
                p.refresh_mode_list()
            self.schedule_save()

        name_row.connect("notify::text", on_name)
        g_mode.add(name_row)

        def on_icon_pick(ic: str):
            mode["icon"] = ic
            if mode["id"] in self._mode_rows:
                self._mode_rows[mode["id"]]._img.set_from_icon_name(ic)
            self.schedule_save()

        icon_strip, _ = _make_icon_strip(mode.get("icon", "audio-headphones-symbolic"), on_icon_pick)
        ir = Adw.ActionRow(title="Иконка (ч/б)")
        ir.add_suffix(icon_strip)
        g_mode.add(ir)

        act_row = Adw.ActionRow(title="Активировать на пульте")
        act_btn = Gtk.Button(label="Включить этот режим", valign=Gtk.Align.CENTER)
        act_btn.add_css_class("suggested-action")
        act_btn.connect("clicked", lambda *_: self._activate_mode(mode["id"], mode["name"]))
        act_row.add_suffix(act_btn)
        g_mode.add(act_row)
        page.append(g_mode)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        card.add_css_class("ring-card")
        grid = Gtk.Grid(halign=Gtk.Align.CENTER, column_spacing=12, row_spacing=12)
        self._dpad_mode = mode
        self._dpad_cells = {}
        self._dpad_slot = None
        self._dpad_loading = False

        for slot, glyph, sym_icon, label, (r, c), _ in C.PHYSICAL_SLOTS:
            ev_key = self.cfg["keymap"][slot]
            btn = Gtk.ToggleButton(tooltip_text=f"{label} ({ev_key})")
            if slot == "center":
                btn.add_css_class("ring-heart-btn")
            elif slot in ("power", "camera"):
                btn.add_css_class("ring-bot-btn")
            else:
                btn.add_css_class("ring-pad-btn")

            inner = Gtk.Box(
                orientation=Gtk.Orientation.VERTICAL,
                spacing=2,
                halign=Gtk.Align.CENTER,
                valign=Gtk.Align.CENTER,
            )
            if sym_icon:
                inner.append(Gtk.Image.new_from_icon_name(sym_icon))
            else:
                gl = Gtk.Label(label=glyph)
                gl.add_css_class("ring-glyph")
                inner.append(gl)
            sl = Gtk.Label(
                label=action_summary(mode["buttons"].get(ev_key, "none"), self._app_names),
                ellipsize=Pango.EllipsizeMode.END,
                max_width_chars=12,
            )
            sl.add_css_class("ring-btn-summary")
            inner.append(sl)
            btn.set_child(inner)
            self._dpad_cells[slot] = {"btn": btn, "summary": sl, "label": label}

            def on_t(b, s=slot):
                if self._dpad_loading:
                    return
                if b.get_active() and self._dpad_slot != s:
                    self._select_slot(s)
                elif not b.get_active() and self._dpad_slot == s:
                    self._dpad_loading = True
                    b.set_active(True)
                    self._dpad_loading = False

            btn.connect("toggled", on_t)
            grid.attach(btn, c, r, 1, 1)

        card.append(grid)
        card.append(Gtk.Separator())

        info_bar = Gtk.Box(spacing=8)
        self._slot_title = Gtk.Label(xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END)
        self._learn_btn = Gtk.Button(
            label="Определить кнопку с пульта",
            tooltip_text="Нажмите физическую кнопку на пульте TL-X1, чтобы привязать её код к этой кнопке",
        )
        self._learn_btn.connect("clicked", lambda *_: self._start_learn())
        info_bar.append(self._slot_title)
        info_bar.append(self._learn_btn)
        card.append(info_bar)

        self._slot_picker_holder = Gtk.Box(spacing=6)
        card.append(self._slot_picker_holder)
        page.append(card)
        self._select_slot("up")

        g_mgmt = Adw.PreferencesGroup(title="Управление режимом")
        ar = Adw.ActionRow(title="Порядок и копирование")
        bb = Gtk.Box(spacing=6, valign=Gtk.Align.CENTER)
        for lbl, sens, fn in (
            ("↑ Выше", idx > 0, lambda *_: self.move_mode(idx, -1)),
            ("↓ Ниже", idx < len(modes) - 1, lambda *_: self.move_mode(idx, 1)),
            ("Копия", True, lambda *_: self.duplicate_mode(idx)),
        ):
            b = Gtk.Button(label=lbl, sensitive=sens)
            b.connect("clicked", fn)
            bb.append(b)
        del_b = Gtk.Button(label="Удалить", sensitive=len(modes) > 1)
        del_b.add_css_class("destructive-action")
        del_b.connect("clicked", lambda *_: self.delete_mode(idx))
        bb.append(del_b)
        ar.add_suffix(bb)
        g_mgmt.add(ar)
        page.append(g_mgmt)

        self._set_page(self._wrap(page))

    def _activate_mode(self, mid: str, name: str):
        self.active_mode_id = mid
        C.send_cmd({"cmd": "set_mode", "mode_id": mid})
        self._sync_header_dd()
        self._refresh_active_dots()
        self.set_subtitle(f"Активирован режим: {name}")

    def _select_slot(self, slot: str):
        self.stop_capture()
        self._cancel_learn_if_active()
        self._dpad_slot = slot
        self._dpad_loading = True
        for s, c in self._dpad_cells.items():
            c["btn"].set_active(s == slot)
        self._dpad_loading = False

        ch = self._slot_picker_holder.get_first_child()
        while ch is not None:
            self._slot_picker_holder.remove(ch)
            ch = self._slot_picker_holder.get_first_child()

        ev_key = self.cfg["keymap"][slot]
        lbl = self._dpad_cells[slot]["label"]
        self._dpad_cells[slot]["btn"].set_tooltip_text(f"{lbl} ({ev_key})")
        self._slot_title.set_text(f"Кнопка: {lbl}  [{ev_key}]")
        self._learn_btn.set_label("Определить кнопку с пульта")

        def on_ch(raw: str, s=slot):
            cell = self._dpad_cells.get(s)
            if cell is not None:
                cell["summary"].set_text(action_summary(raw, self._app_names))

        picker = ActionPicker(
            self,
            self._dpad_mode["buttons"],
            ev_key,
            self._dpad_mode["buttons"].get(ev_key, "none"),
            on_change=on_ch,
        )
        picker.set_hexpand(True)
        self._slot_picker_holder.append(picker)

    def _start_learn(self):
        if not self._dpad_slot:
            return
        if self._learn_slot is not None:
            self._cancel_learn_if_active()
            self._learn_btn.set_label("Определить кнопку с пульта")
            self.set_subtitle("Определение кнопки отменено")
            return
        if not _is_daemon_fresh():
            self.set_subtitle("Сначала запустите демон (Настройки -> Автозапуск вкл.)")
            return
        self._learn_slot = self._dpad_slot
        self._learn_started_at = time.monotonic()
        self._learn_seen_active = False
        self._learn_btn.set_label("Отмена (нажмите на пульте...)")
        C.send_cmd({"cmd": "learn_once"})

    def _all_pickers(self):
        out = []

        def walk(w):
            if isinstance(w, ActionPicker):
                out.append(w)
                return
            c = w.get_first_child()
            while c is not None:
                walk(c)
                c = c.get_next_sibling()

        walk(self.content)
        return out

    def show_profiles(self):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)

        g_save = Adw.PreferencesGroup(title="Сохранить текущий конфиг", description=str(C.CONFIG_PATH))
        sr = Adw.ActionRow(title="Имя профиля")
        ne = Gtk.Entry(placeholder_text="Работа / Дом / Игры", valign=Gtk.Align.CENTER, width_chars=20)
        sb = Gtk.Button(label="Сохранить", valign=Gtk.Align.CENTER)
        sb.add_css_class("suggested-action")

        def do_save(*_):
            try:
                nm = C.save_profile(ne.get_text(), self.cfg)
                ne.set_text("")
                self.set_subtitle(f"Сохранён «{nm}»")
                self.show_profiles()
            except Exception as e:
                self.set_subtitle(f"Ошибка: {e}")

        sb.connect("clicked", do_save)
        ne.connect("activate", do_save)
        bx = Gtk.Box(spacing=6)
        bx.append(ne)
        bx.append(sb)
        sr.add_suffix(bx)
        g_save.add(sr)
        page.append(g_save)

        g_list = Adw.PreferencesGroup(title="Сохранённые профили", description=str(C.PROFILES_DIR))
        profiles = C.list_profiles()
        if not profiles:
            g_list.add(Adw.ActionRow(title="Пока пусто"))
        for pname in profiles:
            r = Adw.ActionRow(title=pname)
            try:
                pc = C.load_profile(pname)
                r.set_subtitle(" / ".join(m.get("name", "") for m in pc["modes"][:5]))
            except Exception:
                r.set_subtitle("Ошибка чтения")

            bb = Gtk.Box(spacing=6, valign=Gtk.Align.CENTER)

            def apply_p(_, n=pname):
                try:
                    self._replace_cfg(C.load_profile(n), f"Применён «{n}»")
                except Exception as e:
                    self.set_subtitle(f"Ошибка: {e}")

            def del_p(_, n=pname):
                C.delete_profile(n)
                self.set_subtitle(f"Удалён «{n}»")
                self.show_profiles()

            ab = Gtk.Button(label="Применить")
            ab.connect("clicked", apply_p)
            db = Gtk.Button(icon_name="user-trash-symbolic", tooltip_text="Удалить профиль")
            db.add_css_class("destructive-action")
            db.connect("clicked", del_p)
            bb.append(ab)
            bb.append(db)
            r.add_suffix(bb)
            g_list.add(r)
        page.append(g_list)

        g_io = Adw.PreferencesGroup(title="Файл и сброс (совместимо с Windows и Android)")
        for title, lbl, fn, destructive in (
            ("Экспорт .toml", "Экспортировать", lambda *_: self._file_dialog(True), False),
            ("Импорт .toml", "Импортировать", lambda *_: self._file_dialog(False), False),
            ("Сброс к стандартным режимам", "Сбросить", lambda *_: self._confirm_reset(), True),
        ):
            r = Adw.ActionRow(title=title)
            b = Gtk.Button(label=lbl, valign=Gtk.Align.CENTER)
            if destructive:
                b.add_css_class("destructive-action")
            b.connect("clicked", fn)
            r.add_suffix(b)
            g_io.add(r)
        page.append(g_io)

        self._set_page(self._wrap(page))

    def _confirm_reset(self):
        dlg = Gtk.Window(
            title="Сбросить конфиг?",
            transient_for=self.win,
            modal=True,
            default_width=360,
            resizable=False,
        )
        root = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=14,
            margin_top=18,
            margin_bottom=18,
            margin_start=18,
            margin_end=18,
        )
        root.append(Gtk.Label(
            label="Активный конфиг будет заменён стандартными режимами. Сохранённые профили не удалятся.",
            wrap=True,
            xalign=0,
        ))
        btns = Gtk.Box(spacing=8, halign=Gtk.Align.END)
        cb = Gtk.Button(label="Отмена")
        cb.connect("clicked", lambda *_: dlg.close())
        ok = Gtk.Button(label="Сбросить")
        ok.add_css_class("destructive-action")

        def do_reset(*_):
            dlg.close()
            self._replace_cfg(C.default_config(), "Сброшено к стандарту")

        ok.connect("clicked", do_reset)
        btns.append(cb)
        btns.append(ok)
        root.append(btns)
        dlg.set_content(root)
        dlg.present()

    def _replace_cfg(self, new_cfg, msg: str):
        if self._save_src:
            GLib.source_remove(self._save_src)
            self._save_src = 0
        self.cfg = C.normalize(new_cfg)
        C.save_config(self.cfg)
        self.active_mode_id = self.cfg["modes"][0]["id"]
        C.send_cmd({"cmd": "reload"})
        self.sel_mode = 0
        self.rebuild_sidebar(0)
        self.show_mode(0)
        self.set_subtitle(msg)

    def _file_dialog(self, save: bool):
        if hasattr(Gtk, "FileDialog"):
            filt = Gtk.FileFilter()
            filt.set_name("TOML (*.toml)")
            filt.add_pattern("*.toml")
            store = Gio.ListStore.new(Gtk.FileFilter)
            store.append(filt)
            dlg = Gtk.FileDialog(
                title="Экспорт конфига" if save else "Импорт конфига",
                initial_name="ring-remote.toml" if save else None,
            )
            dlg.set_filters(store)

            def done(d, res):
                try:
                    f = d.save_finish(res) if save else d.open_finish(res)
                except GLib.Error:
                    return
                if f and f.get_path():
                    try:
                        if save:
                            C.export_config(self.cfg, Path(f.get_path()))
                            self.set_subtitle("Экспортировано")
                        else:
                            self._replace_cfg(C.import_config(Path(f.get_path())), "Импортировано")
                    except Exception as e:
                        self.set_subtitle(f"Ошибка: {e}")

            dlg.save(self.win, None, done) if save else dlg.open(self.win, None, done)
        else:
            action = Gtk.FileChooserAction.SAVE if save else Gtk.FileChooserAction.OPEN
            ok_lbl = "Сохранить" if save else "Открыть"
            native = Gtk.FileChooserNative.new("Конфиг TOML", self.win, action, ok_lbl, "Отмена")
            if save:
                native.set_current_name("ring-remote.toml")

            def on_resp(d, resp):
                if resp == Gtk.ResponseType.ACCEPT and d.get_file() and d.get_file().get_path():
                    try:
                        if save:
                            C.export_config(self.cfg, Path(d.get_file().get_path()))
                            self.set_subtitle("Экспортировано")
                        else:
                            self._replace_cfg(C.import_config(Path(d.get_file().get_path())), "Импортировано")
                    except Exception as e:
                        self.set_subtitle(f"Ошибка: {e}")
                d.destroy()

            native.connect("response", on_resp)
            native.show()

    def show_settings(self):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        s = self.cfg["settings"]

        g1 = Adw.PreferencesGroup(title="Переключение режимов")
        btn_opts = [("", "— выключено —")] + list(self.cfg["buttons"].items())
        mb_ids = [c for c, _ in btn_opts]
        mb_row = Adw.ComboRow(title="Кнопка смены режима (долгое удержание)")
        mb_row.set_model(Gtk.StringList.new([lbl for _, lbl in btn_opts]))
        mb_row.set_selected(mb_ids.index(s.get("mode_button", "")) if s.get("mode_button", "") in mb_ids else 0)

        def on_mb(r, _):
            i = r.get_selected()
            if 0 <= i < len(mb_ids):
                s["mode_button"] = mb_ids[i]
                self.schedule_save()

        mb_row.connect("notify::selected", on_mb)
        g1.add(mb_row)

        h_row = Adw.SpinRow.new_with_range(250, 3000, 50)
        h_row.set_title("Длительность удержания, мс")
        h_row.set_value(float(s.get("hold_ms", 700)))
        h_row.connect("notify::value", lambda r, _: (s.__setitem__("hold_ms", int(r.get_value())), self.schedule_save()))
        g1.add(h_row)

        n_row = Adw.SwitchRow(title="Уведомления о смене режима", active=bool(s.get("notify", True)))
        n_row.connect("notify::active", lambda r, _: (s.__setitem__("notify", bool(r.get_active())), self.schedule_save()))
        g1.add(n_row)

        modes = self.cfg["modes"]
        d_ids = [m["id"] for m in modes]
        d_row = Adw.ComboRow(title="Режим при запуске демона")
        d_row.set_model(Gtk.StringList.new([m.get("name", "") for m in modes]))
        d_row.set_selected(d_ids.index(s.get("default_mode", "")) if s.get("default_mode", "") in d_ids else 0)

        def on_dm(r, _):
            i = r.get_selected()
            if 0 <= i < len(d_ids):
                s["default_mode"] = d_ids[i]
                self.schedule_save()

        d_row.connect("notify::selected", on_dm)
        g1.add(d_row)
        page.append(g1)

        g2 = Adw.PreferencesGroup(title="Прокрутка (для кнопок со скроллом)")
        i_row = Adw.SwitchRow(title="Инвертировать прокрутку", active=bool(s.get("scroll_invert", False)))
        i_row.connect("notify::active", lambda r, _: (s.__setitem__("scroll_invert", bool(r.get_active())), self.schedule_save()))
        g2.add(i_row)

        f_row = Adw.SwitchRow(title="Листать активное окно (Hyprland)", active=bool(s.get("scroll_focused", False)))
        f_row.connect("notify::active", lambda r, _: (s.__setitem__("scroll_focused", bool(r.get_active())), self.schedule_save()))
        g2.add(f_row)
        page.append(g2)

        g3 = Adw.PreferencesGroup(title="Работа в фоне (systemd --user)")
        dm_entry = Adw.EntryRow(title="Фильтр имени устройства (необязательно, например TL-X1)")
        dm_entry.set_text(str(s.get("device_match") or ""))
        dm_entry.connect("notify::text", lambda r, _: (s.__setitem__("device_match", r.get_text().strip()), self.schedule_save()))
        g3.add(dm_entry)
        sr = Adw.ActionRow(title="ring-remote.service", subtitle=f"Версия {C.VERSION} · демон работает даже когда окно закрыто")
        bb = Gtk.Box(spacing=6, valign=Gtk.Align.CENTER)
        en = Gtk.Button(label="Автозапуск вкл.")
        en.connect("clicked", lambda *_: self._svc("enable", "--now"))
        rs = Gtk.Button(label="Перезапустить")
        rs.connect("clicked", lambda *_: self._svc("restart"))
        st_b = Gtk.Button(label="Диагностика")
        st_b.connect("clicked", lambda *_: self._show_diagnostics())
        bb.append(en)
        bb.append(rs)
        bb.append(st_b)
        sr.add_suffix(bb)
        g3.add(sr)
        page.append(g3)

        self._set_page(self._wrap(page))

    def _show_diagnostics(self):
        ringd_py = Path(__file__).resolve().parent / "ringd.py"
        try:
            r = subprocess.run(
                [sys.executable, str(ringd_py), "--check"],
                capture_output=True,
                text=True,
                timeout=4.0,
            )
            txt = (r.stdout or "") + ("\n" + r.stderr if r.stderr else "")
        except Exception as e:
            txt = f"Не удалось выполнить диагностику: {e}"

        dlg = Gtk.Window(
            title="Диагностика TL-X1",
            transient_for=self.win,
            modal=True,
            default_width=560,
            default_height=420,
        )
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=14, margin_bottom=14, margin_start=14, margin_end=14)
        tv = Gtk.TextView(editable=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        tv.get_buffer().set_text(txt.strip())
        sw = Gtk.ScrolledWindow(vexpand=True, hexpand=True)
        sw.set_child(tv)
        root.append(sw)
        cb = Gtk.Button(label="Закрыть", halign=Gtk.Align.END)
        cb.connect("clicked", lambda *_: dlg.close())
        root.append(cb)
        dlg.set_content(root)
        dlg.present()

    def _svc(self, *args):
        import threading

        def worker():
            try:
                r = subprocess.run(
                    ["systemctl", "--user", *args, "ring-remote.service"],
                    capture_output=True,
                    text=True,
                    timeout=5.0,
                )
                if r.returncode == 0:
                    msg = "Служба ring-remote.service обновлена"
                else:
                    err = (r.stderr or r.stdout or f"код {r.returncode}").strip().splitlines()[0]
                    msg = f"Ошибка службы: {err[:60]}"
            except FileNotFoundError:
                msg = "systemctl не найден в системе"
            except Exception as e:
                msg = f"Ошибка службы: {e}"
            GLib.idle_add(self.set_subtitle, msg)

        threading.Thread(target=worker, daemon=True).start()

    def _start_daemon_now(self):
        import threading

        ringd_py = Path(__file__).resolve().parent / "ringd.py"
        self.start_daemon_btn.set_sensitive(False)

        def worker():
            msg = "Демон запущен"
            started = False
            try:
                r = subprocess.run(
                    ["systemctl", "--user", "start", "ring-remote.service"],
                    capture_output=True,
                    text=True,
                    timeout=4.0,
                )
                started = r.returncode == 0
            except Exception:
                started = False
            if not started:
                try:
                    subprocess.Popen(
                        [sys.executable, str(ringd_py)],
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        start_new_session=True,
                    )
                    started = True
                    msg = "Демон ringd запущен в фоне"
                except Exception as e:
                    msg = f"Не удалось запустить демон: {e}"
            GLib.idle_add(self.start_daemon_btn.set_sensitive, True)
            GLib.idle_add(self.set_subtitle, msg)

        threading.Thread(target=worker, daemon=True).start()

    def open_new_mode_dialog(self):
        dlg = Gtk.Window(
            title="Новый режим",
            transient_for=self.win,
            modal=True,
            default_width=440,
            resizable=False,
        )
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        hb = Adw.HeaderBar()
        cb = Gtk.Button(label="Отмена")
        cb.connect("clicked", lambda *_: dlg.close())
        ok = Gtk.Button(label="Создать")
        ok.add_css_class("suggested-action")
        hb.pack_start(cb)
        hb.pack_end(ok)
        root.append(hb)

        body = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12,
            margin_top=14,
            margin_bottom=16,
            margin_start=16,
            margin_end=16,
        )
        grp = Adw.PreferencesGroup()
        nr = Adw.EntryRow(title="Название")
        nr.set_text(f"Режим {len(self.cfg['modes']) + 1}")
        grp.add(nr)

        tpl_row = Adw.ComboRow(title="Шаблон")
        tpl_row.set_model(Gtk.StringList.new([t[1] for t in C.MODE_TEMPLATES]))
        tpl_row.set_selected(3)
        tpl_row.set_subtitle(C.MODE_TEMPLATES[3][3])
        picked = [C.MODE_TEMPLATES[3][2]]
        strip, set_ic = _make_icon_strip(picked[0], lambda ic: picked.__setitem__(0, ic))

        def on_tpl(r, _):
            i = r.get_selected()
            if 0 <= i < len(C.MODE_TEMPLATES):
                r.set_subtitle(C.MODE_TEMPLATES[i][3])
                picked[0] = C.MODE_TEMPLATES[i][2]
                set_ic(picked[0])

        tpl_row.connect("notify::selected", on_tpl)
        grp.add(tpl_row)

        ir = Adw.ActionRow(title="Иконка (ч/б)")
        ir.add_suffix(strip)
        grp.add(ir)
        body.append(grp)
        root.append(body)

        def create(*_):
            i = tpl_row.get_selected()
            tpl = C.MODE_TEMPLATES[i][0] if 0 <= i < len(C.MODE_TEMPLATES) else "empty"
            nm = nr.get_text().strip() or f"Режим {len(self.cfg['modes']) + 1}"
            self.cfg["modes"].append(
                C.make_mode(name=nm, icon=picked[0], modes_existing=self.cfg["modes"], template=tpl, keymap=self.cfg["keymap"])
            )
            idx = len(self.cfg["modes"]) - 1
            dlg.close()
            self.rebuild_sidebar(idx)
            self.show_mode(idx)
            self.schedule_save()

        ok.connect("clicked", create)
        nr.connect("entry-activated", create)
        dlg.set_content(root)
        dlg.present()

    def move_mode(self, idx: int, delta: int):
        modes = self.cfg["modes"]
        new_idx = idx + delta
        if 0 <= idx < len(modes) and 0 <= new_idx < len(modes):
            modes[idx], modes[new_idx] = modes[new_idx], modes[idx]
            self.sel_mode = new_idx
            self.rebuild_sidebar(new_idx)
            self.show_mode(new_idx)
            self.schedule_save()

    def duplicate_mode(self, idx: int):
        modes = self.cfg["modes"]
        if 0 <= idx < len(modes):
            modes.insert(idx + 1, C.duplicate_mode(modes[idx], modes))
            self.sel_mode = idx + 1
            self.rebuild_sidebar(idx + 1)
            self.show_mode(idx + 1)
            self.schedule_save()

    def delete_mode(self, idx: int):
        modes = self.cfg["modes"]
        if len(modes) <= 1 or not (0 <= idx < len(modes)):
            return
        removed = modes.pop(idx)
        if self.cfg["settings"].get("default_mode") == removed["id"]:
            self.cfg["settings"]["default_mode"] = modes[0]["id"]
        ni = min(idx, len(modes) - 1)
        self.sel_mode = ni
        self.rebuild_sidebar(ni)
        self.show_mode(ni)
        self.schedule_save()

    def reload_from_disk(self):
        had_unsaved = bool(self._save_src)
        if self._save_src:
            GLib.source_remove(self._save_src)
            self._save_src = 0
        prev_id = self.cfg["modes"][self.sel_mode]["id"] if self.cfg and self.cfg["modes"] else ""
        try:
            self.cfg = C.load_config()
            self._config_error = None
            idx = next((i for i, m in enumerate(self.cfg["modes"]) if m["id"] == prev_id), 0)
            self.sel_mode = idx
            self.rebuild_sidebar(idx)
            self.show_mode(idx)
            C.send_cmd({"cmd": "reload"})
            self.set_subtitle("Конфиг перечитан" + (" (несохранённые правки сброшены)" if had_unsaved else ""))
        except Exception as e:
            self.set_subtitle(f"Ошибка чтения конфига: {e}")

    def schedule_save(self):
        if self._save_src:
            GLib.source_remove(self._save_src)
        self._save_src = GLib.timeout_add(300, self._do_save)

    def _do_save(self):
        self._save_src = 0
        try:
            self._save_config_guarded()
            self.set_subtitle("Сохранено " + time.strftime("%H:%M:%S"))
        except Exception as e:
            self.set_subtitle(f"Ошибка сохранения: {e}")
        return False

    def set_subtitle(self, text: str):
        self.title_widget.set_subtitle(text)
        if self._sub_src:
            GLib.source_remove(self._sub_src)

        def reset():
            self._sub_src = 0
            self.title_widget.set_subtitle(C.APP_SUBTITLE)
            return False

        self._sub_src = GLib.timeout_add_seconds(2, reset)

    def _flash(self, text: str):
        self.flash_label.set_text(text)
        self.flash_label.set_visible(True)
        if self._flash_src:
            GLib.source_remove(self._flash_src)

        def hide():
            self._flash_src = 0
            self.flash_label.set_visible(False)
            return False

        self._flash_src = GLib.timeout_add(850, hide)

    def update_status(self):
        st = C.read_state()
        try:
            fresh = isinstance(st, dict) and (time.time() - float(st.get("updated", 0)) < 5.0)
        except (TypeError, ValueError):
            fresh = False
        if not fresh:
            msg = "○ Демон не запущен — нажмите «Запустить демон» справа"
            if self._config_error:
                msg = f"○ {self._config_error} (сделаем .bak при сохранении)"
            self.status_label.set_text(msg)
            self.start_daemon_btn.set_visible(True)
            return True

        self.start_daemon_btn.set_visible(False)
        mid = st.get("mode_id") or ""
        if mid and mid != self.active_mode_id:
            self.active_mode_id = mid
            self._sync_header_dd()
            self._refresh_active_dots()

        err = st.get("error") or ""
        if err:
            self.status_label.set_text(f"○ Ошибка демона: {err}")
        elif not st.get("connected"):
            self.status_label.set_text("◌ Демон в фоне, пульт TL-X1 не виден (нажмите кнопку на пульте или проверьте Bluetooth/фильтр)")
        else:
            dev_info = ", ".join(st.get("devices") or [])
            txt = f"● Подключено ({dev_info}) | режим: {st.get('mode_name', '')}"
            if st.get("last_event"):
                txt += f" | {st['last_event']}"
            self.status_label.set_text(txt)

        lseq = st.get("learned_seq", 0)
        if self._learn_slot and st.get("learning"):
            self._learn_seen_active = True

        if self._learn_slot and lseq != self._last_learned_seq and st.get("learned_key"):
            self._last_learned_seq = lseq
            new_key = st["learned_key"]
            slot = self._learn_slot
            self._learn_slot = None
            self._learn_seen_active = False
            self._learn_started_at = 0.0
            old_key = self.cfg["keymap"][slot]
            dup_slot = next((s for s, k in self.cfg["keymap"].items() if s != slot and k == new_key), None)
            self.cfg["keymap"][slot] = new_key
            if slot in self._dpad_cells:
                self.cfg["buttons"].setdefault(new_key, self._dpad_cells[slot]["label"])
            if self.cfg["settings"].get("mode_button") == old_key and not dup_slot:
                self.cfg["settings"]["mode_button"] = new_key
            for m in self.cfg["modes"]:
                if new_key not in m["buttons"] or m["buttons"][new_key] == "none":
                    m["buttons"][new_key] = m["buttons"].get(old_key, "none")
            if self._save_src:
                GLib.source_remove(self._save_src)
                self._save_src = 0
            try:
                self._save_config_guarded()
                C.send_cmd({"cmd": "reload"})
            except Exception as e:
                self.set_subtitle(f"Ошибка сохранения: {e}")
            if slot in self._dpad_cells:
                self._select_slot(slot)
                self._dpad_cells[slot]["summary"].set_text(
                    action_summary(self._dpad_mode["buttons"].get(new_key, "none"), self._app_names)
                )
            if dup_slot:
                self.set_subtitle(f"Привязано к {new_key} (совпадает со слотом {dup_slot})")
            else:
                self.set_subtitle(f"Кнопка привязана к {new_key}")
        elif self._learn_slot and not st.get("learning") and (
            self._learn_seen_active or (time.monotonic() - self._learn_started_at > 2.5)
        ):
            self._learn_slot = None
            self._learn_seen_active = False
            self._learn_started_at = 0.0
            if self._learn_btn is not None:
                self._learn_btn.set_label("Определить кнопку с пульта")
            self.set_subtitle("Ожидание кнопки завершено")
        elif not self._flash_inited:
            self._last_learned_seq = lseq

        seq = st.get("event_seq")
        if not self._flash_inited:
            self._flash_inited = True
            self._last_flash = seq
        elif st.get("last_event") and seq != self._last_flash:
            self._last_flash = seq
            self._flash(st["last_event"])
        return True


def main():
    app = RingApp(open_settings="--settings" in sys.argv)
    return app.run([a for a in sys.argv if a != "--settings"])


if __name__ == "__main__":
    sys.exit(main())
