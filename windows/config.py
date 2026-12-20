"""Общий модуль конфигурации 7-кнопочного пульта TL-X1 для Windows.

Полностью совместим по формату config.toml с Linux и Android версиями.
Поддерживается единственная модель: 7 физических кнопок без сенсорной поверхности:
- крестовина: ▲ (up), ◄ (left), ♡ (center), ► (right), ▼ (down)
- нижний ряд: ⏻ (power, слева), камера (camera, справа)
"""
from __future__ import annotations

import copy
import json
import os
import re
import tempfile
import time
import tomllib
from pathlib import Path

APP_NAME = "Пульт TL-X1"
APP_SUBTITLE = "Кнопочный Bluetooth-пульт TL-X1 (7 кнопок)"
VERSION = "1.0.0"
DEVICE_PREFIX = "TL-X1"

_APPDATA = Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming"))
CONFIG_DIR = _APPDATA / "ring-remote"
CONFIG_PATH = CONFIG_DIR / "config.toml"
PROFILES_DIR = CONFIG_DIR / "profiles"

PHYSICAL_SLOTS = [
    ("up", "▲", "Вверх", (0, 1), "KEY_VOLUMEUP"),
    ("left", "◄", "Влево", (1, 0), "KEY_PREVIOUSSONG"),
    ("center", "♡", "Центр (♡)", (1, 1), "KEY_PLAYPAUSE"),
    ("right", "►", "Вправо", (1, 2), "KEY_NEXTSONG"),
    ("down", "▼", "Вниз", (2, 1), "KEY_VOLUMEDOWN"),
    ("power", "⏻", "Питание", (3, 0), "KEY_POWER"),
    ("camera", "CAM", "Камера", (3, 2), "KEY_CAMERA"),
]
DEFAULT_KEYMAP = {slot: key for slot, _, _, _, key in PHYSICAL_SLOTS}

BUTTON_LABELS = {
    "KEY_VOLUMEUP": "Вверх",
    "KEY_VOLUMEDOWN": "Вниз",
    "KEY_PREVIOUSSONG": "Влево",
    "KEY_NEXTSONG": "Вправо",
    "KEY_PLAYPAUSE": "Центр (♡)",
    "KEY_POWER": "Питание",
    "KEY_CAMERA": "Камера",
}

FORBIDDEN_MODE_BUTTONS = frozenset({"BTN_TOUCH", "BTN_TOOL_FINGER"})

TLX1_LABELS = {
    "TLX1_UP": "Вверх",
    "TLX1_DOWN": "Вниз",
    "TLX1_LEFT": "Влево",
    "TLX1_RIGHT": "Вправо",
    "TLX1_CENTER": "Центр (♡)",
}

ACTION_PRESETS = [
    ("none", "Ничего", None),
    ("exec", "Своя команда (cmd/PowerShell)", "command"),
    ("app", "Открыть программу (.exe / путь)...", "app"),
    ("url", "Открыть сайт...", "url"),
    ("key", "Клавиша / сочетание...", "key"),
    ("volume_up", "Громкость +", None),
    ("volume_down", "Громкость −", None),
    ("volume_mute", "Mute", None),
    ("media_play_pause", "Медиа: Пауза / Play", None),
    ("media_next", "Медиа: След. трек", None),
    ("media_prev", "Медиа: Пред. трек", None),
    ("media_stop", "Медиа: Стоп", None),
    ("brightness_up", "Яркость +", None),
    ("brightness_down", "Яркость −", None),
    ("scroll_up", "Скролл вверх", "scroll_amount"),
    ("scroll_down", "Скролл вниз", "scroll_amount"),
    ("scroll_left", "Скролл влево", "scroll_amount"),
    ("scroll_right", "Скролл вправо", "scroll_amount"),
    ("click_left", "Клик: левый", None),
    ("click_right", "Клик: правый", None),
    ("click_middle", "Клик: средний", None),
    ("workspace_next", "Рабочий стол: следующий", None),
    ("workspace_prev", "Рабочий стол: предыдущий", None),
    ("workspace_num", "Рабочий стол: номер...", "workspace_num"),
    ("window_next", "Окно: следующее (Alt+Tab)", None),
    ("window_prev", "Окно: предыдущее (Alt+Shift+Tab)", None),
    ("window_close", "Окно: закрыть (Alt+F4)", None),
    ("window_fullscreen", "Окно: на весь экран (F11)", None),
    ("window_float", "Окно: развернуть/восстановить", None),
    ("launcher", "Меню Пуск", None),
    ("dashboard", "Панель задач / Обзор (Win+Tab)", None),
    ("session", "Блокировка экрана (Win+L)", None),
    ("mode_next", "Режим: следующий", None),
    ("mode_prev", "Режим: предыдущий", None),
    ("mode_set", "Режим: выбрать...", "mode_id"),
    ("text", "Ввести текст...", "text"),
    ("raw", "Сырое действие...", "raw"),
]

_SIMPLE_TO_RAW = {
    "none": "none",
    "volume_up": "volume_up",
    "volume_down": "volume_down",
    "volume_mute": "volume_mute",
    "media_play_pause": "media_play_pause",
    "media_next": "media_next",
    "media_prev": "media_prev",
    "media_stop": "media_stop",
    "brightness_up": "brightness_up",
    "brightness_down": "brightness_down",
    "click_left": "click:left",
    "click_right": "click:right",
    "click_middle": "click:middle",
    "workspace_next": "workspace:next",
    "workspace_prev": "workspace:prev",
    "window_next": "window:next",
    "window_prev": "window:prev",
    "window_close": "window:close",
    "window_fullscreen": "window:fullscreen",
    "window_float": "window:float",
    "launcher": "drawer:toggle:launcher",
    "dashboard": "drawer:toggle:dashboard",
    "session": "drawer:toggle:session",
    "mode_next": "mode:next",
    "mode_prev": "mode:prev",
}
_RAW_TO_SIMPLE = {v: k for k, v in _SIMPLE_TO_RAW.items()}
_SCROLL_PRESETS = {
    "up": "scroll_up",
    "down": "scroll_down",
    "left": "scroll_left",
    "right": "scroll_right",
}

_LEGACY_EMOJI_TO_ICON = {
    "🖱": "input-mouse-symbolic",
    "🎮": "applications-games-symbolic",
    "🪟": "preferences-system-windows-symbolic",
    "🚀": "system-run-symbolic",
    "🎵": "audio-headphones-symbolic",
    "🎬": "media-playback-start-symbolic",
    "📚": "folder-documents-symbolic",
    "💼": "view-grid-symbolic",
    "🎨": "starred-symbolic",
    "🌐": "web-browser-symbolic",
    "⚙": "emblem-system-symbolic",
    "✨": "starred-symbolic",
}


def parse_action(action: str):
    s = (action or "none").strip()
    if not s or s == "none":
        return "none", None
    if s in _RAW_TO_SIMPLE:
        return _RAW_TO_SIMPLE[s], None
    head, _, rest = s.partition(":")
    if head == "scroll":
        direction, _, amount = rest.partition(":")
        preset = _SCROLL_PRESETS.get(direction)
        if preset:
            try:
                n = int(amount) if amount else 3
            except ValueError:
                n = 3
            return preset, max(1, min(50, n))
        return "raw", s
    if head == "workspace":
        return ("workspace_num", max(1, min(99, int(rest)))) if rest.isdigit() else ("raw", s)
    if head == "mode" and rest.startswith("set:"):
        return "mode_set", rest[4:]
    if head in ("exec", "app", "url", "key", "text"):
        return (head, rest) if rest != "" else ("none", None)
    if head == "click" and rest in ("left", "right", "middle"):
        return "click_" + rest, None
    return "raw", s


def build_action(preset: str, param=None) -> str:
    if preset in _SIMPLE_TO_RAW:
        return _SIMPLE_TO_RAW[preset]
    if preset in ("scroll_up", "scroll_down", "scroll_left", "scroll_right"):
        direction = preset.split("_", 1)[1]
        try:
            n = int(param) if param is not None else 3
        except (TypeError, ValueError):
            n = 3
        return f"scroll:{direction}:{max(1, min(50, n))}"
    if preset == "workspace_num":
        try:
            n = int(param) if param is not None else 1
        except (TypeError, ValueError):
            n = 1
        return f"workspace:{max(1, min(99, n))}"
    if preset == "mode_set":
        pid = str(param or "").strip()
        return f"mode:set:{pid}" if pid else "none"
    if preset in ("exec", "app", "url", "key", "text"):
        val = str(param or "").strip()
        return f"{preset}:{val}" if val else "none"
    if preset == "raw":
        return str(param or "").strip() or "none"
    return "none"


def action_summary(raw: str) -> str:
    preset, param = parse_action(raw)
    labels = {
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
        "window_fullscreen": "F11",
        "window_float": "Окно ⤢",
        "launcher": "Пуск",
        "dashboard": "Win+Tab",
        "session": "Win+L",
        "mode_next": "Режим →",
        "mode_prev": "← Режим",
    }
    if preset in labels:
        return labels[preset]
    if preset.startswith("scroll_"):
        arrow = {"up": "↑", "down": "↓", "left": "←", "right": "→"}.get(preset.split("_", 1)[1], "")
        return f"Скролл {arrow}{param}"
    if preset == "workspace_num":
        return f"Стол {param}"
    if preset == "key":
        return str(param or "").replace("KEY_", "")[:12]
    if preset in ("exec", "app", "url", "text"):
        return str(param or "")[:12] or preset
    return (str(param or "—"))[:12]


def _empty_buttons(extra_keys=()):
    res = {b: "none" for b in BUTTON_LABELS}
    for k in extra_keys:
        res.setdefault(k, "none")
    return res


def default_modes(keymap=None):
    km = keymap or DEFAULT_KEYMAP
    modes = []

    def add(mid, name, icon, btns):
        b = _empty_buttons(km.values())
        b.update(btns)
        modes.append({"id": mid, "name": name, "icon": icon, "buttons": b})

    add(
        "media", "Медиа", "audio-headphones-symbolic",
        {
            km["up"]: "volume_up",
            km["down"]: "volume_down",
            km["left"]: "media_prev",
            km["right"]: "media_next",
            km["center"]: "media_play_pause",
            km["camera"]: "volume_mute",
        },
    )
    add(
        "arrows", "Стрелки", "input-keyboard-symbolic",
        {
            km["up"]: "key:KEY_UP",
            km["down"]: "key:KEY_DOWN",
            km["left"]: "key:KEY_LEFT",
            km["right"]: "key:KEY_RIGHT",
            km["center"]: "key:KEY_ENTER",
            km["camera"]: "key:KEY_ESC",
        },
    )
    add(
        "windows", "Окна", "preferences-system-windows-symbolic",
        {
            km["up"]: "window:fullscreen",
            km["down"]: "window:float",
            km["left"]: "window:prev",
            km["right"]: "window:next",
            km["center"]: "drawer:toggle:launcher",
            km["camera"]: "window:close",
        },
    )
    add(
        "game", "Игра", "applications-games-symbolic",
        {
            km["up"]: "key:KEY_1",
            km["down"]: "key:KEY_2",
            km["left"]: "key:KEY_3",
            km["right"]: "key:KEY_4",
            km["center"]: "key:KEY_SPACE",
            km["camera"]: "key:KEY_ESC",
        },
    )
    return modes


def default_config():
    km = dict(DEFAULT_KEYMAP)
    return {
        "settings": {
            "mode_button": "KEY_NEXTSONG",
            "hold_ms": 700,
            "scroll_invert": False,
            "mouse_decode": False,
            "notify": True,
            "intercept_enabled": True,
            "autostart": False,
            "minimize_to_tray": True,
            "default_mode": "media",
        },
        "keymap": km,
        "buttons": dict(BUTTON_LABELS),
        "modes": default_modes(km),
    }


def _unique_id(base: str, used: set[str]) -> str:
    base = re.sub(r"[^a-z0-9_]+", "_", base.lower()).strip("_") or "mode"
    pid, n = base, 2
    while pid in used:
        pid = f"{base}_{n}"
        n += 1
    return pid


def make_mode(name="Новый режим", modes_existing=None, keymap=None):
    used = {m.get("id") for m in (modes_existing or [])}
    km = keymap or DEFAULT_KEYMAP
    return {
        "id": _unique_id(name, used),
        "name": name,
        "icon": "starred-symbolic",
        "buttons": _empty_buttons(km.values()),
    }


def duplicate_mode(mode: dict, modes_existing=None):
    used = {m.get("id") for m in (modes_existing or [])}
    m = copy.deepcopy(mode)
    m["id"] = _unique_id(f"{mode.get('id', 'mode')}_copy", used)
    m["name"] = f"{mode.get('name', 'Режим')} (копия)"
    return m


_LEGACY_TLX1_MAP = {
    "BTN_TLX1_UP": "TLX1_UP",
    "BTN_TLX1_DOWN": "TLX1_DOWN",
    "BTN_TLX1_LEFT": "TLX1_LEFT",
    "BTN_TLX1_RIGHT": "TLX1_RIGHT",
    "BTN_TLX1_CENTER": "TLX1_CENTER",
}

_BURST_SLOT_CODES = {
    "up": "TLX1_UP",
    "down": "TLX1_DOWN",
    "left": "TLX1_LEFT",
    "right": "TLX1_RIGHT",
    "center": "TLX1_CENTER",
}


def normalize(cfg):
    """Нормализует конфиг и мягко игнорирует устаревшие поля старых версий."""
    d = default_config()
    if not isinstance(cfg, dict):
        return d
    settings = d["settings"]
    raw_settings = cfg.get("settings")
    if isinstance(raw_settings, dict):
        for k in settings:
            if k in raw_settings:
                settings[k] = raw_settings[k]

    keymap = dict(DEFAULT_KEYMAP)
    raw_km = cfg.get("keymap")
    if isinstance(raw_km, dict):
        for slot in keymap:
            if raw_km.get(slot):
                val = str(raw_km[slot]).strip().upper()
                keymap[slot] = _LEGACY_TLX1_MAP.get(val, val)

    repaired_slots: set[str] = set()
    for slot in list(keymap):
        if keymap[slot] in FORBIDDEN_MODE_BUTTONS:
            keymap[slot] = _BURST_SLOT_CODES.get(slot, DEFAULT_KEYMAP[slot])
            repaired_slots.add(slot)
    hit_left = [s for s in _BURST_SLOT_CODES if keymap.get(s) == "BTN_LEFT"]
    if len(hit_left) >= 2:
        for s in hit_left:
            keymap[s] = _BURST_SLOT_CODES[s]
            repaired_slots.add(s)

    buttons = dict(BUTTON_LABELS)
    raw_buttons = cfg.get("buttons")
    if isinstance(raw_buttons, dict):
        for k, v in raw_buttons.items():
            kk = str(k).strip().upper()
            kk = _LEGACY_TLX1_MAP.get(kk, kk)
            if kk in FORBIDDEN_MODE_BUTTONS:
                continue
            if kk in keymap.values() or kk in BUTTON_LABELS:
                buttons[kk] = BUTTON_LABELS.get(kk, TLX1_LABELS.get(kk, str(v)))
    for slot, _, label, _, _ in PHYSICAL_SLOTS:
        if slot in repaired_slots:
            buttons[keymap[slot]] = label
        else:
            buttons.setdefault(keymap[slot], label)

    mode_btn = str(settings.get("mode_button") or "").strip().upper()
    mode_btn = _LEGACY_TLX1_MAP.get(mode_btn, mode_btn)
    if mode_btn in FORBIDDEN_MODE_BUTTONS:
        mode_btn = "KEY_NEXTSONG"
    elif mode_btn == "BTN_LEFT" and repaired_slots:
        mode_btn = keymap["right"]
    if mode_btn and mode_btn not in buttons:
        if mode_btn.startswith(("KEY_", "BTN_", "VK_", "SC_", "TLX1_")):
            buttons[mode_btn] = TLX1_LABELS.get(mode_btn, mode_btn)
        else:
            mode_btn = "KEY_NEXTSONG"
    settings["mode_button"] = mode_btn
    try:
        settings["hold_ms"] = max(250, min(3000, int(settings.get("hold_ms", 700))))
    except (TypeError, ValueError):
        settings["hold_ms"] = 700
    for bk in ("scroll_invert", "mouse_decode", "notify", "intercept_enabled", "autostart", "minimize_to_tray"):
        settings[bk] = bool(settings.get(bk, settings[bk]))

    tpl_by_id = {m["id"]: m["buttons"] for m in default_modes(keymap)} if repaired_slots else {}
    raw_modes = cfg.get("modes")
    modes = []
    used_ids = set()
    if isinstance(raw_modes, list):
        for m in raw_modes:
            if not isinstance(m, dict):
                continue
            mid = str(m.get("id") or "").strip()
            if not mid or mid in used_ids:
                mid = _unique_id(mid or "mode", used_ids)
            used_ids.add(mid)
            mb = _empty_buttons(buttons.keys())
            raw_mb = m.get("buttons")
            if isinstance(raw_mb, dict):
                for k, v in raw_mb.items():
                    kk = str(k).strip().upper()
                    kk = _LEGACY_TLX1_MAP.get(kk, kk)
                    if kk in FORBIDDEN_MODE_BUTTONS:
                        continue
                    mb[kk] = str(v)
            if repaired_slots:
                tpl = tpl_by_id.get(mid, tpl_by_id.get("media", {}))
                for s in repaired_slots:
                    nk = keymap[s]
                    if mb.get(nk, "none") == "none" and tpl.get(nk, "none") != "none":
                        mb[nk] = tpl[nk]
            icon = str(m.get("icon") or "").strip()
            if not icon:
                emoji = str(m.get("emoji") or "").replace("\ufe0f", "").strip()
                icon = _LEGACY_EMOJI_TO_ICON.get(emoji, "audio-headphones-symbolic")
            modes.append({
                "id": mid,
                "name": str(m.get("name") or "Режим"),
                "icon": icon,
                "buttons": mb,
            })
    if not modes:
        modes = default_modes(keymap)
        used_ids = {m["id"] for m in modes}
    if settings.get("default_mode") not in used_ids:
        settings["default_mode"] = modes[0]["id"]
    return {"settings": settings, "keymap": keymap, "buttons": buttons, "modes": modes}


_BARE_KEY_RE = re.compile(r"^[A-Za-z0-9_-]+$")


def _toml_key(k: str) -> str:
    return k if _BARE_KEY_RE.match(k) else json.dumps(k, ensure_ascii=False)


def _toml_value(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return repr(v)
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    raise TypeError(f"unsupported TOML type: {type(v)!r}")


def dumps_config(cfg) -> str:
    out = [
        f"# Конфигурация 7-кнопочного пульта TL-X1 (ring-remote v{VERSION}).",
        "# Общий формат для Linux, Windows и Android.",
        "",
        "[settings]",
    ]
    for k, v in cfg["settings"].items():
        out.append(f"{_toml_key(k)} = {_toml_value(v)}")
    out += ["", "[keymap]"]
    for k, v in cfg["keymap"].items():
        out.append(f"{_toml_key(k)} = {_toml_value(v)}")
    out += ["", "[buttons]"]
    for k, v in cfg["buttons"].items():
        out.append(f"{_toml_key(k)} = {_toml_value(v)}")
    for mode in cfg["modes"]:
        out += [
            "",
            "[[modes]]",
            f'id = {_toml_value(mode["id"])}',
            f'name = {_toml_value(mode["name"])}',
            f'icon = {_toml_value(mode.get("icon", "audio-headphones-symbolic"))}',
            "",
            "[modes.buttons]",
        ]
        for k, v in mode["buttons"].items():
            out.append(f"{_toml_key(k)} = {_toml_value(v)}")
    return "\n".join(out) + "\n"


def _write_atomic(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.stem + "-", suffix=path.suffix, dir=str(path.parent))
    replaced = False
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
        replaced = True
    finally:
        if not replaced:
            try:
                os.unlink(tmp)
            except OSError:
                pass


def save_config(cfg):
    _write_atomic(CONFIG_PATH, dumps_config(normalize(cfg)))


def backup_corrupt_config() -> Path | None:
    if not CONFIG_PATH.exists():
        return None
    stamp = time.strftime("%Y%m%d-%H%M%S")
    bak = CONFIG_DIR / f"config.corrupt-{stamp}.toml"
    try:
        bak.write_bytes(CONFIG_PATH.read_bytes())
        return bak
    except OSError:
        return None


def load_config_file(path: Path):
    raw = Path(path).read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    return normalize(tomllib.loads(raw.decode("utf-8")))


def load_config():
    if not CONFIG_PATH.exists():
        cfg = default_config()
        save_config(cfg)
        return normalize(cfg)
    return load_config_file(CONFIG_PATH)


def load_config_safe():
    try:
        return load_config(), None
    except Exception as e:
        return default_config(), f"Повреждён {CONFIG_PATH.name}: {e}"


def list_profiles() -> list[str]:
    if not PROFILES_DIR.exists():
        return []
    return sorted(p.stem for p in PROFILES_DIR.glob("*.toml") if p.is_file())


def sanitize_profile_name(name: str) -> str:
    s = re.sub(r'[\\/:*?"<>|]+', " ", (name or "").strip())
    return re.sub(r"\s+", " ", s).strip(" .")[:64]


def save_profile(name: str, cfg) -> str:
    clean = sanitize_profile_name(name)
    if not clean:
        raise ValueError("Введите имя профиля")
    _write_atomic(PROFILES_DIR / f"{clean}.toml", dumps_config(normalize(cfg)))
    return clean


def load_profile(name: str):
    clean = sanitize_profile_name(name)
    if not clean:
        raise ValueError("Некорректное имя профиля")
    return load_config_file(PROFILES_DIR / f"{clean}.toml")


def delete_profile(name: str):
    clean = sanitize_profile_name(name)
    if not clean:
        return
    p = PROFILES_DIR / f"{clean}.toml"
    if p.exists():
        p.unlink()
