"""Windows 데스크톱에서 미리 등록한 동작만 실행합니다."""
import ctypes
import os
import subprocess

MODIFIERS = {"ctrl": 0x11, "shift": 0x10, "alt": 0x12, "opt": 0x12,
             "win": 0x5B, "cmd": 0x5B}
KEYS = {
    **{c: ord(c.upper()) for c in "abcdefghijklmnopqrstuvwxyz0123456789"},
    **{f"f{i}": 0x6F + i for i in range(1, 13)},
    "backspace": 8, "tab": 9, "enter": 13, "return": 13, "esc": 27, "space": 32,
    "pageup": 33, "pagedown": 34, "end": 35, "home": 36, "left": 37,
    "up": 38, "right": 39, "down": 40, "delete": 46,
    ";": 186, "=": 187, ",": 188, "-": 189, ".": 190, "/": 191,
    "`": 192, "[": 219, "\\": 220, "]": 221, "'": 222,
}
EXTENDED = {33, 34, 35, 36, 37, 38, 39, 40, 46, 0x5B, 0xAD, 0xB3}


def parse_key(combo):
    *mods, key = [p.strip().lower() for p in combo.split("+")]
    return [MODIFIERS[m] for m in mods] + [KEYS[key]]


def press(keys):
    event = ctypes.windll.user32.keybd_event
    for key in keys:
        event(key, 0, int(key in EXTENDED), 0)
    for key in reversed(keys):
        event(key, 0, 2 | int(key in EXTENDED), 0)


def default_browser():
    try:
        assoc = ctypes.windll.shlwapi.AssocQueryStringW
    except (AttributeError, OSError):
        return None
    assoc.argtypes = (
        ctypes.c_uint32, ctypes.c_uint32, ctypes.c_wchar_p,
        ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_uint32),
    )
    assoc.restype = ctypes.c_long
    for scheme in ("https", "http"):
        size = ctypes.c_uint32(0)
        hr = assoc(0, 2, scheme, "open", None, ctypes.byref(size))
        if hr >= 0 and size.value > 1:
            buf = ctypes.create_unicode_buffer(size.value)
            hr = assoc(0, 2, scheme, "open", buf, ctypes.byref(size))
            if hr == 0 and buf.value:
                return buf.value
    return None


def execute(kind, value):
    if kind in ("app", "url"):
        os.startfile(value)
    elif kind == "key":
        press(parse_key(value))
    elif value == "browser":
        os.startfile(default_browser() or "https://www.google.com/")
    elif value == "lock":
        if not ctypes.windll.user32.LockWorkStation():
            raise OSError("화면을 잠글 수 없습니다")
    elif value == "screenshot":
        press(parse_key("win+shift+s"))
    else:
        press([{"mute": 0xAD, "playpause": 0xB3}[value]])


def command_line(args):
    # cmd.exe는 C 런타임과 달리 따옴표를 해석합니다. /s /c 뒤의 명령을 그대로 전달합니다.
    if len(args) == 3 and args[0].lower() in ("cmd", "cmd.exe") and args[1].lower() == "/c":
        shell = os.environ.get("COMSPEC") or "cmd.exe"
        return subprocess.list2cmdline([shell]) + ' /d /s /c "' + args[2] + '"'
    return args
