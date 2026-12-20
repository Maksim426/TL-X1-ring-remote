"""win_input.py — нативный ввод и низкоуровневый перехват клавиш для Windows (Win32 API)."""
from __future__ import annotations

from collections import deque
import ctypes
import sys
import threading
import time
from ctypes import wintypes

IS_WINDOWS = sys.platform == "win32"
TLX1_MAGIC = 0x544C5831  # 'TLX1' — метка для пропуска наших собственных синтетических нажатий

# Таблица соответствия имён Linux EV_KEY -> Windows Virtual-Key (VK_*)
KEY_TO_VK: dict[str, int] = {
    "KEY_VOLUMEUP": 0xAF,
    "KEY_VOLUMEDOWN": 0xAE,
    "KEY_MUTE": 0xAD,
    "KEY_NEXTSONG": 0xB0,
    "KEY_PREVIOUSSONG": 0xB1,
    "KEY_STOPCD": 0xB2,
    "KEY_PLAYPAUSE": 0xB3,
    "KEY_HOMEPAGE": 0xAC,
    "KEY_BACK": 0xA6,
    "KEY_FORWARD": 0xA7,
    "KEY_WWW": 0xAC,
    "KEY_MENU": 0x5D,
    "KEY_POWER": 0x5F,     # VK_SLEEP (fallback)
    "KEY_SLEEP": 0x5F,
    "KEY_CAMERA": 0xB4,    # VK_LAUNCH_MAIL (mapped only when intercepted)
    "KEY_MAIL": 0xB4,
    "KEY_MEDIA": 0xB5,
    "KEY_CONFIG": 0xB6,
    "KEY_CALC": 0xB7,
    "KEY_SEARCH": 0xAA,
    "KEY_BOOKMARKS": 0xAB,
    "KEY_REFRESH": 0xA8,
    "KEY_STOP": 0xA9,
    "KEY_ENTER": 0x0D,
    "KEY_KPENTER": 0x0D,
    "KEY_ESC": 0x1B,
    "KEY_SPACE": 0x20,
    "KEY_TAB": 0x09,
    "KEY_BACKSPACE": 0x08,
    "KEY_CLEAR": 0x0C,
    "KEY_PAUSE": 0x13,
    "KEY_SELECT": 0x29,
    "KEY_PRINT": 0x2A,
    "KEY_EXECUTE": 0x2B,
    "KEY_DELETE": 0x2E,
    "KEY_HELP": 0x2F,
    "KEY_INSERT": 0x2D,
    "KEY_HOME": 0x24,
    "KEY_END": 0x23,
    "KEY_PAGEUP": 0x21,
    "KEY_PAGEDOWN": 0x22,
    "KEY_LEFT": 0x25,
    "KEY_UP": 0x26,
    "KEY_RIGHT": 0x27,
    "KEY_DOWN": 0x28,
    "KEY_LEFTCTRL": 0xA2,
    "KEY_RIGHTCTRL": 0xA3,
    "KEY_LEFTSHIFT": 0xA0,
    "KEY_RIGHTSHIFT": 0xA1,
    "KEY_LEFTALT": 0xA4,
    "KEY_RIGHTALT": 0xA5,
    "KEY_LEFTMETA": 0x5B,
    "KEY_RIGHTMETA": 0x5C,
    "KEY_CAPSLOCK": 0x14,
    "KEY_NUMLOCK": 0x90,
    "KEY_SCROLLLOCK": 0x91,
    "KEY_SYSRQ": 0x2C,
    "KEY_MINUS": 0xBD,
    "KEY_EQUAL": 0xBB,
    "KEY_LEFTBRACE": 0xDB,
    "KEY_RIGHTBRACE": 0xDD,
    "KEY_BACKSLASH": 0xDC,
    "KEY_SEMICOLON": 0xBA,
    "KEY_APOSTROPHE": 0xDE,
    "KEY_GRAVE": 0xC0,
    "KEY_COMMA": 0xBC,
    "KEY_DOT": 0xBE,
    "KEY_SLASH": 0xBF,
    "KEY_KPASTERISK": 0x6A,
    "KEY_KPPLUS": 0x6B,
    "KEY_KPMINUS": 0x6D,
    "KEY_KPDOT": 0x6E,
    "KEY_KPSLASH": 0x6F,
    "KEY_ZOOMIN": 0xFB,
    "KEY_ZOOMOUT": 0xFA,
}
for _c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
    KEY_TO_VK[f"KEY_{_c}"] = ord(_c)
for _d in range(10):
    KEY_TO_VK[f"KEY_{_d}"] = 0x30 + _d
    KEY_TO_VK[f"KEY_KP{_d}"] = 0x60 + _d
for _f in range(1, 13):
    KEY_TO_VK[f"KEY_F{_f}"] = 0x6F + _f

VK_TO_KEY: dict[int, str] = {}
for _k, _v in KEY_TO_VK.items():
    VK_TO_KEY.setdefault(_v, _k)
# Уточняем обратное сопоставление для общих клавиш
VK_TO_KEY[0x0D] = "KEY_ENTER"
VK_TO_KEY[0x10] = "KEY_LEFTSHIFT"
VK_TO_KEY[0x11] = "KEY_LEFTCTRL"
VK_TO_KEY[0x12] = "KEY_LEFTALT"
VK_TO_KEY[0x5F] = "KEY_POWER"
VK_TO_KEY[0xAC] = "KEY_HOMEPAGE"
VK_TO_KEY[0xAF] = "KEY_VOLUMEUP"
VK_TO_KEY[0xAE] = "KEY_VOLUMEDOWN"
VK_TO_KEY[0xAD] = "KEY_MUTE"
VK_TO_KEY[0xB0] = "KEY_NEXTSONG"
VK_TO_KEY[0xB1] = "KEY_PREVIOUSSONG"
VK_TO_KEY[0xB2] = "KEY_STOPCD"
VK_TO_KEY[0xB3] = "KEY_PLAYPAUSE"
VK_TO_KEY[0xB4] = "KEY_CAMERA"

if IS_WINDOWS:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    ULONG_PTR = ctypes.c_size_t
    INPUT_MOUSE = 0
    INPUT_KEYBOARD = 1

    KEYEVENTF_EXTENDEDKEY = 0x0001
    KEYEVENTF_KEYUP = 0x0002
    KEYEVENTF_UNICODE = 0x0004

    MOUSEEVENTF_LEFTDOWN = 0x0002
    MOUSEEVENTF_LEFTUP = 0x0004
    MOUSEEVENTF_RIGHTDOWN = 0x0008
    MOUSEEVENTF_RIGHTUP = 0x0010
    MOUSEEVENTF_MIDDLEDOWN = 0x0020
    MOUSEEVENTF_MIDDLEUP = 0x0040
    MOUSEEVENTF_WHEEL = 0x0800
    MOUSEEVENTF_HWHEEL = 0x01000
    WHEEL_DELTA = 120

    WH_KEYBOARD_LL = 13
    WM_KEYDOWN = 0x0100
    WM_KEYUP = 0x0101
    WM_SYSKEYDOWN = 0x0104
    WM_SYSKEYUP = 0x0105
    WM_QUIT = 0x0012

    EXTENDED_VKS = frozenset({
        0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2C, 0x2D, 0x2E,
        0x5B, 0x5C, 0x5D, 0xA3, 0xA5,
        0xA6, 0xA7, 0xA8, 0xA9, 0xAA, 0xAB, 0xAC,
        0xAD, 0xAE, 0xAF, 0xB0, 0xB1, 0xB2, 0xB3, 0xB4, 0xB5, 0xB6, 0xB7,
    })

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG),
            ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ULONG_PTR),
        ]

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD),
            ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ULONG_PTR),
        ]

    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = [
            ("uMsg", wintypes.DWORD),
            ("wParamL", wintypes.WORD),
            ("wParamH", wintypes.WORD),
        ]

    class _INPUT_UNION(ctypes.Union):
        _fields_ = [
            ("mi", MOUSEINPUT),
            ("ki", KEYBDINPUT),
            ("hi", HARDWAREINPUT),
        ]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("union", _INPUT_UNION)]

    class KBDLLHOOKSTRUCT(ctypes.Structure):
        _fields_ = [
            ("vkCode", wintypes.DWORD),
            ("scanCode", wintypes.DWORD),
            ("flags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ULONG_PTR),
        ]

    WH_MOUSE_LL = 14
    WM_MOUSEMOVE = 0x0200
    WM_LBUTTONDOWN = 0x0201
    WM_LBUTTONUP = 0x0202

    class MSLLHOOKSTRUCT(ctypes.Structure):
        _fields_ = [
            ("pt", wintypes.POINT),
            ("mouseData", wintypes.DWORD),
            ("flags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ULONG_PTR),
        ]

    HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
    user32.CallNextHookEx.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
    user32.CallNextHookEx.restype = ctypes.c_ssize_t
    user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
    user32.SetWindowsHookExW.restype = wintypes.HANDLE
    user32.UnhookWindowsHookEx.argtypes = [wintypes.HANDLE]
    user32.UnhookWindowsHookEx.restype = wintypes.BOOL
    user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
    user32.SendInput.restype = wintypes.UINT
    user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.PostThreadMessageW.restype = wintypes.BOOL
    user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
    user32.GetMessageW.restype = wintypes.BOOL
    user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
    user32.TranslateMessage.restype = wintypes.BOOL
    user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
    user32.DispatchMessageW.restype = ctypes.c_ssize_t
    kernel32.GetCurrentThreadId.argtypes = []
    kernel32.GetCurrentThreadId.restype = wintypes.DWORD


def _send_inputs(items: list):
    if not IS_WINDOWS or not items:
        return
    arr = (INPUT * len(items))(*items)
    user32.SendInput(len(items), arr, ctypes.sizeof(INPUT))


def resolve_vk(name: str) -> int | None:
    key = (name or "").strip().upper()
    if key in KEY_TO_VK:
        return KEY_TO_VK[key]
    if key.startswith("VK_"):
        raw = key[3:]
        try:
            vk = int(raw, 16)
            if 1 <= vk <= 0xFE:
                return vk
        except ValueError:
            return None
    return None


def is_known_key(name: str) -> bool:
    return resolve_vk(name) is not None


def resolve_hook_key_name(vk: int, scan: int = 0, flags: int = 0) -> str:
    """Maps a Win32 WH_KEYBOARD_LL event to a stable key name without collapsing unmapped VKs."""
    vk_i = int(vk)
    scan_i = int(scan)
    flags_i = int(flags)
    if vk_i in (0x00, 0xFF) and scan_i > 0:
        suffix = "_E" if (flags_i & 0x01) else ""
        return f"SC_{scan_i:02X}{suffix}"
    if vk_i == 0xE7 and scan_i > 0:
        return f"SC_{scan_i:02X}"
    return VK_TO_KEY.get(vk_i, f"VK_{vk_i:02X}")


def classify_pointer_burst(dx: int, dy: int, threshold: int = 14) -> str:
    """Classifies a TL-X1 left-button press+move+release burst into one of 5 D-pad signals."""
    if abs(dx) < threshold and abs(dy) < threshold:
        return "TLX1_CENTER"
    if abs(dy) >= abs(dx):
        return "TLX1_UP" if dy < 0 else "TLX1_DOWN"
    return "TLX1_LEFT" if dx < 0 else "TLX1_RIGHT"


def send_key_combo(key_names: list[str], hold_s: float = 0.03):
    """Отправляет клавишу или сочетание клавиш (например ['KEY_LEFTCTRL', 'KEY_C'])."""
    vks = [vk for k in key_names if (vk := resolve_vk(k)) is not None]
    if not vks or not IS_WINDOWS:
        return
    downs = []
    for vk in vks:
        flags = KEYEVENTF_EXTENDEDKEY if vk in EXTENDED_VKS else 0
        downs.append(INPUT(type=INPUT_KEYBOARD, union=_INPUT_UNION(ki=KEYBDINPUT(vk, 0, flags, 0, TLX1_MAGIC))))
    _send_inputs(downs)
    time.sleep(max(0.01, hold_s))
    ups = []
    for vk in reversed(vks):
        flags = KEYEVENTF_KEYUP | (KEYEVENTF_EXTENDEDKEY if vk in EXTENDED_VKS else 0)
        ups.append(INPUT(type=INPUT_KEYBOARD, union=_INPUT_UNION(ki=KEYBDINPUT(vk, 0, flags, 0, TLX1_MAGIC))))
    _send_inputs(ups)


def send_text(text: str):
    """Вводит Unicode-строку через SendInput (работает с кириллицей и латиницей)."""
    if not text or not IS_WINDOWS:
        return
    items = []
    for ch in text:
        code = ord(ch)
        if code <= 0xFFFF:
            items.append(INPUT(type=INPUT_KEYBOARD, union=_INPUT_UNION(ki=KEYBDINPUT(0, code, KEYEVENTF_UNICODE, 0, TLX1_MAGIC))))
            items.append(INPUT(type=INPUT_KEYBOARD, union=_INPUT_UNION(ki=KEYBDINPUT(0, code, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, 0, TLX1_MAGIC))))
    _send_inputs(items)


def send_click(button: str = "left"):
    if not IS_WINDOWS:
        return
    pair = {
        "left": (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP),
        "right": (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP),
        "middle": (MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP),
    }.get(button, (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP))
    items = [
        INPUT(type=INPUT_MOUSE, union=_INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, pair[0], 0, TLX1_MAGIC))),
        INPUT(type=INPUT_MOUSE, union=_INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, pair[1], 0, TLX1_MAGIC))),
    ]
    _send_inputs(items)


def send_scroll(direction: str, amount: int = 3, invert: bool = False):
    if not IS_WINDOWS:
        return
    n = max(1, int(amount))
    sign = -1 if invert else 1
    if direction in ("up", "down"):
        delta = (1 if direction == "up" else -1) * sign * n * WHEEL_DELTA
        flag = MOUSEEVENTF_WHEEL
    else:
        delta = (1 if direction == "right" else -1) * sign * n * WHEEL_DELTA
        flag = MOUSEEVENTF_HWHEEL
    item = INPUT(type=INPUT_MOUSE, union=_INPUT_UNION(mi=MOUSEINPUT(0, 0, ctypes.c_uint32(delta).value, flag, 0, TLX1_MAGIC)))
    _send_inputs([item])


def _is_tlx1_label(text: str) -> bool:
    norm = (text or "").upper()
    compact = norm.replace("-", "").replace("_", "").replace(" ", "")
    return "TL-X1" in norm or "TLX1" in compact


def _detect_bluetooth_connected_tlx1() -> list[str]:
    """Резервный поиск подключённого BLE/BT пульта TL-X1 через Win32 Bluetooth API."""
    if not IS_WINDOWS:
        return []
    found: list[str] = []
    try:
        bth = ctypes.WinDLL("bthprops.cpl", use_last_error=True)

        class SYSTEMTIME(ctypes.Structure):
            _fields_ = [
                ("wYear", wintypes.WORD),
                ("wMonth", wintypes.WORD),
                ("wDayOfWeek", wintypes.WORD),
                ("wDay", wintypes.WORD),
                ("wHour", wintypes.WORD),
                ("wMinute", wintypes.WORD),
                ("wSecond", wintypes.WORD),
                ("wMilliseconds", wintypes.WORD),
            ]

        class BLUETOOTH_DEVICE_SEARCH_PARAMS(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("fReturnAuthenticated", wintypes.BOOL),
                ("fReturnRemembered", wintypes.BOOL),
                ("fReturnUnknown", wintypes.BOOL),
                ("fReturnConnected", wintypes.BOOL),
                ("fIssueInquiry", wintypes.BOOL),
                ("cTimeoutMultiplier", ctypes.c_ubyte),
                ("hRadio", wintypes.HANDLE),
            ]

        class BLUETOOTH_DEVICE_INFO(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("Address", ctypes.c_uint64),
                ("ulClassofDevice", wintypes.DWORD),
                ("fConnected", wintypes.BOOL),
                ("fRemembered", wintypes.BOOL),
                ("fAuthenticated", wintypes.BOOL),
                ("stLastSeen", SYSTEMTIME),
                ("stLastUsed", SYSTEMTIME),
                ("szName", ctypes.c_wchar * 248),
            ]

        bth.BluetoothFindFirstDevice.argtypes = [
            ctypes.POINTER(BLUETOOTH_DEVICE_SEARCH_PARAMS),
            ctypes.POINTER(BLUETOOTH_DEVICE_INFO),
        ]
        bth.BluetoothFindFirstDevice.restype = wintypes.HANDLE
        bth.BluetoothFindNextDevice.argtypes = [wintypes.HANDLE, ctypes.POINTER(BLUETOOTH_DEVICE_INFO)]
        bth.BluetoothFindNextDevice.restype = wintypes.BOOL
        bth.BluetoothFindDeviceClose.argtypes = [wintypes.HANDLE]
        bth.BluetoothFindDeviceClose.restype = wintypes.BOOL

        params = BLUETOOTH_DEVICE_SEARCH_PARAMS(
            dwSize=ctypes.sizeof(BLUETOOTH_DEVICE_SEARCH_PARAMS),
            fReturnAuthenticated=True,
            fReturnRemembered=True,
            fReturnUnknown=False,
            fReturnConnected=True,
            fIssueInquiry=False,
            cTimeoutMultiplier=0,
            hRadio=None,
        )
        info = BLUETOOTH_DEVICE_INFO(dwSize=ctypes.sizeof(BLUETOOTH_DEVICE_INFO))
        handle = bth.BluetoothFindFirstDevice(ctypes.byref(params), ctypes.byref(info))
        if handle:
            try:
                while True:
                    name = (info.szName or "").strip()
                    if info.fConnected and _is_tlx1_label(name) and name not in found:
                        found.append(name)
                    if not bth.BluetoothFindNextDevice(handle, ctypes.byref(info)):
                        break
            finally:
                bth.BluetoothFindDeviceClose(handle)
    except Exception:
        pass
    return found


def detect_tlx1_devices() -> list[str]:
    """Ищет подключённые HID и Bluetooth-интерфейсы TL-X1."""
    found: list[str] = []
    try:
        import hid  # type: ignore

        for dev in hid.enumerate():
            prod = str(dev.get("product_string") or "").strip()
            mfg = str(dev.get("manufacturer_string") or "").strip()
            if _is_tlx1_label(prod) or _is_tlx1_label(mfg):
                label = prod or mfg or "TL-X1"
                if label not in found:
                    found.append(label)
    except Exception:
        pass
    for name in _detect_bluetooth_connected_tlx1():
        if name not in found:
            found.append(name)
    return found


SHOW_WINDOW_EVENT = "Local\\TL-X1-RingRemote-ShowWindow"
STOP_DAEMON_EVENT = "Local\\TL-X1-RingRemote-StopDaemon"


def build_autostart_command(
    frozen: bool,
    executable: str,
    script_path: str,
    pythonw_exists: bool | None = None,
) -> str:
    """Формирует команду автозапуска Windows в фоновом режиме трея (--tray)."""
    from pathlib import Path, PureWindowsPath

    if frozen:
        return f'"{executable}" --tray'
    exe_w = PureWindowsPath(executable)
    pyw_str = str(exe_w.with_name("pythonw.exe"))
    use_pyw = Path(pyw_str).is_file() if pythonw_exists is None else pythonw_exists
    runner = pyw_str if (use_pyw and exe_w.name.lower() == "python.exe") else executable
    return f'"{runner}" "{script_path}" --tray'


def set_windows_autostart(enable: bool, exe_path: str | None = None) -> bool:
    """Включает или выключает автозапуск в HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run."""
    if not IS_WINDOWS:
        return False
    import winreg  # type: ignore
    from pathlib import Path

    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    value_name = "TL-X1-RingRemote"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as key:
            if enable:
                script_abs = str(Path(sys.argv[0]).resolve())
                target = exe_path or build_autostart_command(
                    bool(getattr(sys, "frozen", False)),
                    sys.executable,
                    script_abs,
                )
                winreg.SetValueEx(key, value_name, 0, winreg.REG_SZ, target)
            else:
                try:
                    winreg.DeleteValue(key, value_name)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


def is_windows_autostart_enabled() -> bool:
    """Проверяет наличие записи автозапуска в реестре текущего пользователя."""
    if not IS_WINDOWS:
        return False
    import winreg  # type: ignore

    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    value_name = "TL-X1-RingRemote"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ) as key:
            val, _ = winreg.QueryValueEx(key, value_name)
            return bool(str(val or "").strip())
    except OSError:
        return False


def create_named_event(name: str):
    """Создаёт или открывает Win32 auto-reset событие для межпроцессного управления фоном."""
    if not IS_WINDOWS:
        return None
    try:
        kernel32.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
        kernel32.CreateEventW.restype = wintypes.HANDLE
        return kernel32.CreateEventW(None, False, False, name)
    except Exception:
        return None


def signal_named_event(name: str) -> bool:
    """Подаёт сигнал существующему фоновому экземпляру через Win32 событие."""
    if not IS_WINDOWS:
        return False
    EVENT_MODIFY_STATE = 0x0002
    try:
        kernel32.OpenEventW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
        kernel32.OpenEventW.restype = wintypes.HANDLE
        kernel32.SetEvent.argtypes = [wintypes.HANDLE]
        kernel32.SetEvent.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        h = kernel32.OpenEventW(EVENT_MODIFY_STATE, False, name)
        if not h:
            return False
        try:
            return bool(kernel32.SetEvent(h))
        finally:
            kernel32.CloseHandle(h)
    except Exception:
        return False


def wait_named_event(handle, timeout_ms: int = 500) -> bool:
    """Ожидает срабатывания Win32 события; возвращает True при WAIT_OBJECT_0."""
    if not IS_WINDOWS or not handle:
        return False
    try:
        kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel32.WaitForSingleObject.restype = wintypes.DWORD
        return kernel32.WaitForSingleObject(handle, int(timeout_ms)) == 0
    except Exception:
        return False


def close_handle(handle):
    if not IS_WINDOWS or not handle:
        return
    try:
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        kernel32.CloseHandle(handle)
    except Exception:
        pass


class KeyboardHook:
    """Низкоуровневый WH_KEYBOARD_LL хук для перехвата кнопок TL-X1 без прав администратора."""

    def __init__(self, on_key_event):
        self.on_key_event = on_key_event
        self.error: str = ""
        self.recent_events: deque[str] = deque(maxlen=20)
        self._thread: threading.Thread | None = None
        self._thread_id = 0
        self._started = threading.Event()
        self._hook = None
        self._proc = None
        self._running = False

    def start(self):
        if not IS_WINDOWS or self._running:
            return
        self.error = ""
        self._running = True
        self._started.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        self._started.wait(timeout=1.5)

    def stop(self):
        self._running = False
        self._started.wait(timeout=0.5)
        if IS_WINDOWS and self._thread_id:
            user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
        if self._thread:
            self._thread.join(timeout=1.5)
            self._thread = None
        self._thread_id = 0

    def _loop(self):
        self._thread_id = kernel32.GetCurrentThreadId()

        def callback(nCode, wParam, lParam):
            if nCode >= 0:
                info = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                vk = int(info.vkCode)
                scan = int(info.scanCode)
                flags = int(info.flags)
                is_pure_ime_or_unicode = (vk == 0xE5 and scan == 0) or (vk == 0xE7 and scan == 0)
                if info.dwExtraInfo != TLX1_MAGIC and not is_pure_ime_or_unicode:
                    is_down = wParam in (WM_KEYDOWN, WM_SYSKEYDOWN)
                    is_up = wParam in (WM_KEYUP, WM_SYSKEYUP)
                    if is_down or is_up:
                        kname = resolve_hook_key_name(vk, scan, flags)
                        if is_down:
                            self.recent_events.append(
                                f"{time.strftime('%H:%M:%S')} KEY vk=0x{vk:02X} sc=0x{scan:02X} fl=0x{flags:02X} -> {kname}"
                            )
                        try:
                            swallow = bool(self.on_key_event(kname, is_down))
                        except Exception:
                            swallow = False
                        if swallow:
                            return 1
            return user32.CallNextHookEx(self._hook, nCode, wParam, lParam)

        self._proc = HOOKPROC(callback)
        self._hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._proc, None, 0)
        if not self._hook:
            err = ctypes.get_last_error()
            self.error = f"Не удалось установить перехват клавиш (Win32 код {err})"
            self._running = False
            self._started.set()
            return
        self._started.set()
        msg = wintypes.MSG()
        while self._running and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
        if self._hook:
            user32.UnhookWindowsHookEx(self._hook)
            self._hook = None


class PointerBurstObserver:
    """Наблюдатель WH_MOUSE_LL для распознавания кнопок TL-X1, отправляемых как ЛКМ + сдвиг.

    Никогда не блокирует реальные клики мыши (только классифицирует завершённый импульс).
    """

    def __init__(self, on_burst):
        self.on_burst = on_burst
        self.error: str = ""
        self._thread: threading.Thread | None = None
        self._thread_id = 0
        self._started = threading.Event()
        self._hook = None
        self._proc = None
        self._running = False
        self._active = None

    def start(self):
        if not IS_WINDOWS or self._running:
            return
        self.error = ""
        self._running = True
        self._started.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        self._started.wait(timeout=1.5)

    def stop(self):
        self._running = False
        self._active = None
        self._started.wait(timeout=0.5)
        if IS_WINDOWS and self._thread_id:
            user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
        if self._thread:
            self._thread.join(timeout=1.5)
            self._thread = None
        self._thread_id = 0

    def _loop(self):
        self._thread_id = kernel32.GetCurrentThreadId()

        def callback(nCode, wParam, lParam):
            if nCode >= 0:
                info = ctypes.cast(lParam, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
                if info.dwExtraInfo != TLX1_MAGIC:
                    now = time.monotonic()
                    if wParam == WM_LBUTTONDOWN:
                        self._active = [int(info.pt.x), int(info.pt.y), now, 0, 0]
                    elif wParam == WM_MOUSEMOVE and self._active is not None:
                        dx = int(info.pt.x) - self._active[0]
                        dy = int(info.pt.y) - self._active[1]
                        if abs(dx) + abs(dy) > abs(self._active[3]) + abs(self._active[4]):
                            self._active[3] = dx
                            self._active[4] = dy
                    elif wParam == WM_LBUTTONUP and self._active is not None:
                        sx, sy, t0, pdx, pdy = self._active
                        self._active = None
                        duration = now - t0
                        if duration <= 0.65:
                            dx = int(info.pt.x) - sx
                            dy = int(info.pt.y) - sy
                            if abs(dx) < 14 and abs(dy) < 14 and (abs(pdx) >= 14 or abs(pdy) >= 14):
                                dx, dy = pdx, pdy
                            kname = classify_pointer_burst(dx, dy)
                            try:
                                self.on_burst(kname, f"dx={dx}, dy={dy}", duration)
                            except Exception:
                                pass
            return user32.CallNextHookEx(self._hook, nCode, wParam, lParam)

        self._proc = HOOKPROC(callback)
        self._hook = user32.SetWindowsHookExW(WH_MOUSE_LL, self._proc, None, 0)
        if not self._hook:
            err = ctypes.get_last_error()
            self.error = f"Не удалось запустить наблюдатель мыши (Win32 код {err})"
            self._running = False
            self._started.set()
            return
        self._started.set()
        msg = wintypes.MSG()
        while self._running and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
        if self._hook:
            user32.UnhookWindowsHookEx(self._hook)
            self._hook = None
