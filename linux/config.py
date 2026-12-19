"""Общий модуль кольца-пульта TL-X1 (ring-remote): пути, конфиг, профили, режимы."""
from __future__ import annotations

import copy
import json
import os
import re
import tempfile
import tomllib
from pathlib import Path

APP_NAME = "Кольцо-пульт TL-X1"
APP_SHORT_NAME = "Кольцо-пульт"
APP_SUBTITLE = "Управление миниатюрным Bluetooth-пультом TL-X1"
VERSION = "1.0.0"
DEVICE_PREFIX = "TL-X1"

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config")) / "ring-remote"
CONFIG_PATH = CONFIG_DIR / "config.toml"
PROFILES_DIR = CONFIG_DIR / "profiles"
RUNTIME_DIR = Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp")
STATE_PATH = RUNTIME_DIR / "ring-remote-state.json"
CMD_PATH = RUNTIME_DIR / "ring-remote-cmd.json"
LOCK_PATH = RUNTIME_DIR / "ring-remote-daemon.lock"

# Физические кнопки миниатюрного пульта TL-X1:
# (slot_id, glyph, symbolic_icon|None, подпись, (row, col), дефолтный KEY_*)
PHYSICAL_SLOTS = [
    ("up", "▲", None, "Вверх", (0, 1), "KEY_VOLUMEUP"),
    ("left", "◄", None, "Влево", (1, 0), "KEY_PREVIOUSSONG"),
    ("center", "●", None, "Центр", (1, 1), "KEY_PLAYPAUSE"),
    ("right", "►", None, "Вправо", (1, 2), "KEY_NEXTSONG"),
    ("down", "▼", None, "Вниз", (2, 1), "KEY_VOLUMEDOWN"),
    ("power", "PWR", "system-shutdown-symbolic", "Питание", (3, 0), "KEY_POWER"),
    ("camera", "CAM", "camera-photo-symbolic", "Камера", (3, 2), "KEY_CAMERA"),
]
DEFAULT_KEYMAP = {slot: key for slot, _, _, _, _, key in PHYSICAL_SLOTS}

# Монохромные системные иконки GTK (symbolic) — строго ч/б
MONO_ICONS = [
    ("input-mouse-symbolic", "Мышь / скролл"),
    ("input-keyboard-symbolic", "Стрелки / клавиши"),
    ("preferences-system-windows-symbolic", "Окна"),
    ("applications-games-symbolic", "Игра"),
    ("system-run-symbolic", "Команды / программы"),
    ("audio-headphones-symbolic", "Медиа"),
    ("web-browser-symbolic", "Браузер"),
    ("folder-documents-symbolic", "Файлы"),
    ("emblem-system-symbolic", "Система"),
    ("view-grid-symbolic", "Сетка"),
    ("starred-symbolic", "Избранное"),
    ("media-playback-start-symbolic", "Запуск"),
]

# Автозамена старых цветных эмодзи при чтении существующего config.toml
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

BUTTON_LABELS = {
    "KEY_VOLUMEUP": "Вверх",
    "KEY_VOLUMEDOWN": "Вниз",
    "KEY_PREVIOUSSONG": "Влево",
    "KEY_NEXTSONG": "Вправо",
    "KEY_PLAYPAUSE": "Центр",
    "KEY_POWER": "Питание",
    "KEY_CAMERA": "Камера",
    "KEY_MUTE": "Mute",
    "KEY_HOMEPAGE": "Домой",
    "KEY_BACK": "Назад",
    "KEY_MENU": "Меню",
    "KEY_WWW": "Браузер",
    "KEY_ENTER": "Enter",
    "KEY_ZOOMIN": "Зум +",
    "KEY_ZOOMOUT": "Зум −",
}

GESTURES = [
    ("tap", "Тап по поверхности"),
    ("double_tap", "Двойной тап"),
    ("hold", "Удержание поверхности"),
    ("swipe_up", "Свайп вверх"),
    ("swipe_down", "Свайп вниз"),
    ("swipe_left", "Свайп влево"),
    ("swipe_right", "Свайп вправо"),
]

TOUCH_MODES = [
    ("scroll", "Скролл (как тачпад)"),
    ("gestures", "Жесты (свайпы -> действия)"),
    ("off", "Выключена"),
]

MODE_TEMPLATES = [
    ("scroll", "Скролл и медиа", "input-mouse-symbolic", "Скролл поверхностью, громкость, треки, mute"),
    ("arrows", "Стрелки", "input-keyboard-symbolic", "Работает как стрелки ↑↓←→, Enter и Esc"),
    ("windows", "Окна и столы", "preferences-system-windows-symbolic", "Переключение окон, столов, fullscreen"),
    ("apps", "Команды и программы", "system-run-symbolic", "Быстрый запуск своих команд и приложений"),
    ("game", "Игра", "applications-games-symbolic", "Свайпы WASD, кнопки 1/2/3/4, Space, Esc"),
    ("empty", "Пустой режим", "starred-symbolic", "Все кнопки и жесты очищены"),
]

ACTION_PRESETS = [
    ("none", "Ничего", None),
    ("exec", "Своя команда (как в терминале)", "command"),
    ("app", "Открыть приложение...", "app"),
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
    ("workspace_next", "Стол: следующий", None),
    ("workspace_prev", "Стол: предыдущий", None),
    ("workspace_num", "Стол: номер...", "workspace_num"),
    ("window_next", "Окно: следующее", None),
    ("window_prev", "Окно: предыдущее", None),
    ("window_close", "Окно: закрыть", None),
    ("window_fullscreen", "Окно: на весь экран", None),
    ("window_float", "Окно: плавающее", None),
    ("launcher", "Лаунчер", None),
    ("dashboard", "Дашборд", None),
    ("session", "Меню сессии", None),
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


def parse_action(action: str):
    """Строка действия -> (preset_id, param)."""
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
        return ("workspace_num", int(rest)) if rest.isdigit() else ("raw", s)
    if head == "mode" and rest.startswith("set:"):
        return "mode_set", rest[4:]
    if head in ("exec", "app", "url", "key", "text"):
        return (head, rest) if rest != "" else ("none", None)
    if head == "click" and rest in ("left", "right", "middle"):
        return "click_" + rest, None
    return "raw", s


def build_action(preset: str, param=None) -> str:
    """(preset_id, param) -> строка действия."""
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
        return f"workspace:{max(1, n)}"
    if preset == "mode_set":
        pid = str(param or "").strip()
        return f"mode:set:{pid}" if pid else "none"
    if preset in ("exec", "app", "url", "key", "text"):
        val = str(param or "").strip()
        return f"{preset}:{val}" if val else "none"
    if preset == "raw":
        return str(param or "").strip() or "none"
    return "none"


def _empty_buttons(extra_keys=()):
    res = {b: "none" for b in BUTTON_LABELS}
    for k in extra_keys:
        res.setdefault(k, "none")
    return res


def _empty_gestures():
    return {g: "none" for g, _ in GESTURES}


def _template_payload(template: str, keymap=None):
    km = keymap or DEFAULT_KEYMAP
    b = _empty_buttons(km.values())
    g = _empty_gestures()
    if template == "scroll":
        b.update({
            km["up"]: "volume_up",
            km["down"]: "volume_down",
            km["left"]: "media_prev",
            km["right"]: "media_next",
            km["center"]: "media_play_pause",
            km["camera"]: "volume_mute",
            "KEY_MUTE": "volume_mute",
        })
        g.update({
            "tap": "media_play_pause",
            "double_tap": "volume_mute",
            "swipe_up": "scroll:up:3",
            "swipe_down": "scroll:down:3",
            "swipe_left": "scroll:left:3",
            "swipe_right": "scroll:right:3",
        })
        return "scroll", b, g
    if template == "arrows":
        b.update({
            km["up"]: "key:KEY_UP",
            km["down"]: "key:KEY_DOWN",
            km["left"]: "key:KEY_LEFT",
            km["right"]: "key:KEY_RIGHT",
            km["center"]: "key:KEY_ENTER",
            km["camera"]: "key:KEY_ESC",
            "KEY_MUTE": "key:KEY_ESC",
        })
        g.update({
            "tap": "key:KEY_ENTER",
            "double_tap": "key:KEY_BACKSPACE",
            "hold": "key:KEY_ESC",
            "swipe_up": "key:KEY_UP",
            "swipe_down": "key:KEY_DOWN",
            "swipe_left": "key:KEY_LEFT",
            "swipe_right": "key:KEY_RIGHT",
        })
        return "gestures", b, g
    if template == "apps":
        b.update({
            km["up"]: "volume_up",
            km["down"]: "volume_down",
            km["left"]: "window:prev",
            km["right"]: "window:next",
            km["center"]: "drawer:toggle:launcher",
            km["camera"]: "window:close",
        })
        g.update({
            "tap": "drawer:toggle:launcher",
            "double_tap": "drawer:toggle:dashboard",
            "swipe_up": "workspace:next",
            "swipe_down": "workspace:prev",
            "swipe_left": "window:prev",
            "swipe_right": "window:next",
        })
        return "gestures", b, g
    if template == "windows":
        b.update({
            km["up"]: "window:fullscreen",
            km["down"]: "window:float",
            km["left"]: "window:prev",
            km["right"]: "window:next",
            km["center"]: "drawer:toggle:launcher",
            km["camera"]: "window:close",
        })
        g.update({
            "tap": "drawer:toggle:launcher",
            "double_tap": "drawer:toggle:dashboard",
            "hold": "window:close",
            "swipe_up": "workspace:next",
            "swipe_down": "workspace:prev",
            "swipe_left": "window:prev",
            "swipe_right": "window:next",
        })
        return "gestures", b, g
    if template == "game":
        b.update({
            km["up"]: "key:KEY_1",
            km["down"]: "key:KEY_2",
            km["left"]: "key:KEY_3",
            km["right"]: "key:KEY_4",
            km["center"]: "key:KEY_SPACE",
            km["camera"]: "key:KEY_ESC",
        })
        g.update({
            "tap": "key:KEY_SPACE",
            "double_tap": "key:KEY_E",
            "hold": "key:KEY_TAB",
            "swipe_up": "key:KEY_W",
            "swipe_down": "key:KEY_S",
            "swipe_left": "key:KEY_A",
            "swipe_right": "key:KEY_D",
        })
        return "gestures", b, g
    return "gestures", b, g


def default_modes(keymap=None):
    res = []
    for mid, name, icon in (
        ("scroll", "Скролл", "input-mouse-symbolic"),
        ("arrows", "Стрелки", "input-keyboard-symbolic"),
        ("windows", "Окна", "preferences-system-windows-symbolic"),
        ("apps", "Команды", "system-run-symbolic"),
        ("game", "Игра", "applications-games-symbolic"),
    ):
        touch, buttons, gestures = _template_payload(mid, keymap)
        res.append({
            "id": mid,
            "name": name,
            "icon": icon,
            "touch": touch,
            "buttons": buttons,
            "gestures": gestures,
        })
    return res


def default_config():
    km = dict(DEFAULT_KEYMAP)
    return {
        "settings": {
            "mode_button": "KEY_NEXTSONG",
            "hold_ms": 700,
            "scroll_sensitivity": 0.04,
            "scroll_invert": False,
            "scroll_focused": False,
            "touch_invert_x": True,
            "touch_invert_y": True,
            "notify": True,
            "default_mode": "scroll",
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


def make_mode(name="Новый режим", icon="starred-symbolic", modes_existing=None, template="scroll", keymap=None):
    existing = {m.get("id") for m in (modes_existing or [])}
    i = 1
    while f"custom_{i}" in existing:
        i += 1
    touch, buttons, gestures = _template_payload(template, keymap)
    return {
        "id": f"custom_{i}",
        "name": name,
        "icon": icon,
        "touch": touch,
        "buttons": buttons,
        "gestures": gestures,
    }


def duplicate_mode(mode: dict, modes_existing=None):
    existing = {m.get("id") for m in (modes_existing or [])}
    m = copy.deepcopy(mode)
    m["id"] = _unique_id(f"{mode.get('id', 'mode')}_copy", existing)
    m["name"] = f"{mode.get('name', 'Режим')} (копия)"
    return m


def _resolve_icon(raw_mode: dict) -> str:
    icon = str(raw_mode.get("icon") or "").strip()
    if icon and icon.endswith("-symbolic"):
        return icon
    emoji = str(raw_mode.get("emoji") or "").replace("\ufe0f", "").strip()
    return _LEGACY_EMOJI_TO_ICON.get(emoji, "input-mouse-symbolic")


def normalize(cfg):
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
                keymap[slot] = str(raw_km[slot]).strip().upper()

    buttons = dict(BUTTON_LABELS)
    raw_buttons = cfg.get("buttons")
    if isinstance(raw_buttons, dict):
        for k, v in raw_buttons.items():
            kk = str(k).strip().upper()
            buttons[kk] = BUTTON_LABELS.get(kk, str(v))
    for slot, _, _, label, _, _ in PHYSICAL_SLOTS:
        buttons.setdefault(keymap[slot], label)

    mode_btn = str(settings.get("mode_button") or "").strip().upper()
    if mode_btn and mode_btn not in buttons:
        if mode_btn.startswith(("KEY_", "BTN_")):
            buttons[mode_btn] = mode_btn
        else:
            mode_btn = "KEY_NEXTSONG"
    settings["mode_button"] = mode_btn

    try:
        settings["hold_ms"] = max(250, min(3000, int(settings.get("hold_ms", 700))))
    except (TypeError, ValueError):
        settings["hold_ms"] = 700
    try:
        settings["scroll_sensitivity"] = max(0.001, min(0.5, float(settings.get("scroll_sensitivity", 0.04))))
    except (TypeError, ValueError):
        settings["scroll_sensitivity"] = 0.04
    settings["scroll_invert"] = bool(settings.get("scroll_invert", False))
    settings["scroll_focused"] = bool(settings.get("scroll_focused", False))
    settings["touch_invert_x"] = bool(settings.get("touch_invert_x", True))
    settings["touch_invert_y"] = bool(settings.get("touch_invert_y", True))
    settings["notify"] = bool(settings.get("notify", True))
    settings["default_mode"] = str(settings.get("default_mode") or "")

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
            touch = m.get("touch", "gestures")
            if touch not in ("scroll", "gestures", "off"):
                touch = "gestures"
            mb = _empty_buttons(buttons.keys())
            raw_mb = m.get("buttons")
            if isinstance(raw_mb, dict):
                for k, v in raw_mb.items():
                    mb[str(k).strip().upper()] = str(v)
            gest = _empty_gestures()
            raw_g = m.get("gestures")
            if isinstance(raw_g, dict):
                for gk, _ in GESTURES:
                    if gk in raw_g:
                        gest[gk] = str(raw_g[gk])
            modes.append({
                "id": mid,
                "name": str(m.get("name") or "Режим"),
                "icon": _resolve_icon(m),
                "touch": touch,
                "buttons": mb,
                "gestures": gest,
            })
    if not modes:
        modes = default_modes(keymap)
        used_ids = {m["id"] for m in modes}
    if not settings["default_mode"] or settings["default_mode"] not in used_ids:
        settings["default_mode"] = modes[0]["id"]

    return {"settings": settings, "keymap": keymap, "buttons": buttons, "modes": modes}


_BARE_KEY_RE = re.compile(r"^[A-Za-z0-9_-]+$")


def _toml_key(k: str) -> str:
    return k if _BARE_KEY_RE.match(k) else json.dumps(k, ensure_ascii=False)


def _toml_value(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_toml_value(x) for x in v) + "]"
    if isinstance(v, dict):
        if not v:
            return "{}"
        return "{ " + ", ".join(f"{_toml_key(str(k))} = {_toml_value(x)}" for k, x in v.items()) + " }"
    raise TypeError(f"unsupported TOML type: {type(v)!r}")


def dumps_config(cfg) -> str:
    out = [
        f"# Конфигурация миниатюрного пульта TL-X1 (ring-remote v{VERSION}).",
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
            f'icon = {_toml_value(mode.get("icon", "input-mouse-symbolic"))}',
            f'touch = {_toml_value(mode["touch"])}',
            "",
            "[modes.buttons]",
        ]
        for k, v in mode["buttons"].items():
            out.append(f"{_toml_key(k)} = {_toml_value(v)}")
        out += ["", "[modes.gestures]"]
        for k, v in mode["gestures"].items():
            out.append(f"{_toml_key(k)} = {_toml_value(v)}")
    return "\n".join(out) + "\n"


def _write_atomic(path: Path, text: str, mode: int | None = None):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.stem + "-", suffix=path.suffix, dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        if mode is not None:
            try:
                os.chmod(tmp, mode)
            except OSError:
                pass
        os.replace(tmp, path)
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass


def save_config(cfg):
    _write_atomic(CONFIG_PATH, dumps_config(normalize(cfg)))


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


def sanitize_profile_name(name: str) -> str:
    s = re.sub(r'[\\/:*?"<>|]+', " ", (name or "").strip())
    return re.sub(r"\s+", " ", s).strip(" .")[:64]


def list_profiles() -> list[str]:
    try:
        return sorted(p.stem for p in PROFILES_DIR.glob("*.toml") if p.is_file()) if PROFILES_DIR.exists() else []
    except OSError:
        return []


def save_profile(name: str, cfg) -> str:
    clean = sanitize_profile_name(name)
    if not clean:
        raise ValueError("Введите имя конфига")
    _write_atomic(PROFILES_DIR / f"{clean}.toml", dumps_config(normalize(cfg)))
    return clean


def load_profile(name: str):
    return load_config_file(PROFILES_DIR / f"{sanitize_profile_name(name)}.toml")


def delete_profile(name: str):
    p = PROFILES_DIR / f"{sanitize_profile_name(name)}.toml"
    if p.exists():
        p.unlink()


def export_config(cfg, path: Path):
    _write_atomic(Path(path), dumps_config(normalize(cfg)))


def import_config(path: Path):
    return load_config_file(Path(path))


def read_state():
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return None


def send_cmd(payload: dict):
    try:
        _write_atomic(CMD_PATH, json.dumps(payload, ensure_ascii=False), mode=0o600)
    except Exception:
        pass
