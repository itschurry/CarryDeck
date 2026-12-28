"""Windows 데스크톱에서 미리 등록한 동작만 실행합니다."""
import ctypes
import os
import re
import subprocess
import time
from pathlib import Path

AI_APPS = {
    "claude": ("Claude", "https://claude.ai/"),
    "gemini": ("Gemini", "https://gemini.google.com/"),
    "chatgpt": ("ChatGPT", "https://chatgpt.com/"),
}
_store_cache = (0, {})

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


def _store_apps():
    """시작 메뉴의 패키지 앱 ID는 설치 경로와 무관합니다. 조회 결과만 잠시 재사용합니다."""
    global _store_cache
    expires, apps = _store_cache
    if time.monotonic() < expires:
        return apps
    apps = {}
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    query = ("Get-StartApps | Where-Object { $_.AppID -like '*!*' } | "
             "ForEach-Object { $_.Name + '|' + $_.AppID }")
    try:
        result = subprocess.run(
            [str(powershell), "-NoProfile", "-NonInteractive", "-Command", query],
            stdin=subprocess.DEVNULL, capture_output=True, timeout=5, check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        for line in result.stdout.decode("ascii", errors="replace").splitlines():
            name, _, app_id = line.partition("|")
            if re.fullmatch(r"[A-Za-z0-9_.-]+![A-Za-z0-9_.-]+", app_id):
                apps[name.casefold()] = app_id
    except (OSError, subprocess.SubprocessError):
        # 회사 PC에서 PowerShell이 제한되어도 실행 파일과 바로 가기는 사용할 수 있습니다.
        pass
    _store_cache = (time.monotonic() + 60, apps)
    return apps


def _install_roots():
    for key in ("LOCALAPPDATA", "ProgramFiles", "ProgramFiles(x86)"):
        if os.environ.get(key):
            yield Path(os.environ[key])


def _open_ai_app(name, url):
    for root in _install_roots():
        for folder in (root, root / "Programs"):
            exe = folder / name / f"{name}.exe"
            if exe.is_file():
                os.startfile(str(exe))
                return

    aliases = {"Claude": ("claude", "claude desktop"), "Gemini": ("gemini", "google gemini"),
               "ChatGPT": ("chatgpt",)}[name]
    packages = _store_apps()
    for alias in aliases:
        app_id = packages.get(alias)
        if app_id:
            explorer = Path(os.environ["SystemRoot"]) / "explorer.exe"
            os.startfile(str(explorer), arguments="shell:AppsFolder\\" + app_id)
            return

    # Chrome/Edge로 설치한 웹앱은 바로 가기에 프로필과 앱 ID가 들어 있습니다.
    for key in ("APPDATA", "ProgramData"):
        if not os.environ.get(key):
            continue
        programs = Path(os.environ[key]) / "Microsoft/Windows/Start Menu/Programs"
        for link in programs.rglob("*.lnk"):
            if link.stem.casefold() in aliases and link.is_file():
                os.startfile(str(link))
                return

    browser = Path(default_browser() or "")
    if browser.name.lower() not in ("msedge.exe", "chrome.exe") or not browser.is_file():
        browser = next((path for root in _install_roots()
                        for path in (root / "Microsoft/Edge/Application/msedge.exe",
                                     root / "Google/Chrome/Application/chrome.exe")
                        if path.is_file()), None)
    if browser is None:
        raise OSError(f"{name} 앱을 찾을 수 없습니다. 버튼 설정에서 실행 파일을 지정하세요.")
    os.startfile(str(browser), arguments="--app=" + url)


def execute(kind, value):
    if kind == "app" and value.casefold() in AI_APPS:
        _open_ai_app(*AI_APPS[value.casefold()])
    elif kind in ("app", "url"):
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
