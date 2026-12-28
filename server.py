#!/usr/bin/env python3
"""데스크톱 앱과 모바일 버튼판을 연결합니다. 클라이언트는 등록된 버튼 ID만 보냅니다."""
import argparse
import ctypes
import hashlib
import hmac
import html
import ipaddress
import json
import os
import re
import secrets
import select
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer
from urllib.parse import unquote, urljoin, urlparse

import windows_actions
import window_focus

ROOT = Path(__file__).resolve().parent
WINDOWS = sys.platform == "win32"
DEFAULT_CONFIG = ROOT / ("config.windows.json" if WINDOWS else "config.json")
if WINDOWS:
    _base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
else:
    _base = Path.home() / "Library/Application Support"
_state_override = os.environ.get("CARRYDECK_STATE") or os.environ.get("IPAD_DECK_STATE")
STATE_DIR = Path(_state_override or _base / "CarryDeck").expanduser()


def prepare_state_dir():
    """첫 실행에서만 기존 설정 폴더 전체를 옮겨 토큰과 파일 권한을 보존합니다."""
    old = _base / "ipad-deck"
    if not _state_override and not STATE_DIR.exists() and old.is_dir() and not old.is_symlink():
        old.rename(STATE_DIR)
    STATE_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)


# 접속을 허용하는 대역입니다. 공인 IP에서 온 요청은 토큰이 맞아도 거절합니다.
ALLOWED_NETS = [
    ipaddress.ip_network(n)
    for n in (
        "127.0.0.0/8",
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "100.64.0.0/10",  # Tailscale
    )
]
STATIC = {
    "/": ("web/index.html", "text/html; charset=utf-8"),
    "/icon.png": ("web/icon.png", "image/png"),
    "/apple-touch-icon.png": ("web/apple-touch-icon.png", "image/png"),
}
ACTION_TYPES = ("app", "url", "key", "shell", "output", "system")
SYSTEM_ACTIONS = ("browser", "mute", "playpause", "screenshot", "lock")
DEFAULT_PROFILE = "기본"
DEFAULT_PORT = 8788
_VERSION_KEY = secrets.token_bytes(32)
TIMEOUT = 20
OSASCRIPT = "/usr/bin/osascript"
CARRYSHELL_SOCK = Path(os.environ.get(
    "CARRYSHELL_SOCK", "~/Library/Application Support/carryshell/deck/deck.sock"
)).expanduser()
CARRYSHELL_WAIT = 15
MAX_OUTPUT = 20000
MAX_ICON_BYTES = 1_000_000
ICON_MISS_TTL = 60
ICON_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".webp": "image/webp",
}
ICON_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15"
)

# macOS NSWorkspace를 통해 .app 번들의 공식 아이콘을 256px PNG로 추출합니다.
JXA_ICON = r"""
ObjC.import('AppKit');
function run(argv) {
  const name = argv[0];
  const out = argv[1];
  const ws = $.NSWorkspace.sharedWorkspace;
  const path = ws.fullPathForApplication($(name));
  if (!path || path.isNil()) return 'not_found';
  const icon = ws.iconForFile(path);
  const size = 256;
  const rep = $.NSBitmapImageRep.alloc.initWithBitmapDataPlanesPixelsWidePixelsHighBitsPerSampleSamplesPerPixelHasAlphaIsPlanarColorSpaceNameBytesPerRowBitsPerPixel(
    null, size, size, 8, 4, true, false, $.NSCalibratedRGBColorSpace, 0, 0
  );
  rep.size = { width: size, height: size };
  $.NSGraphicsContext.saveGraphicsState;
  const ctx = $.NSGraphicsContext.graphicsContextWithBitmapImageRep(rep);
  ctx.imageInterpolation = $.NSImageInterpolationHigh;
  $.NSGraphicsContext.setCurrentContext(ctx);
  icon.drawInRectFromRectOperationFraction(
    { origin: { x: 0, y: 0 }, size: { width: size, height: size } },
    { origin: { x: 0, y: 0 }, size: { width: 0, height: 0 } },
    $.NSCompositingOperationSourceOver,
    1.0
  );
  $.NSGraphicsContext.restoreGraphicsState;
  const data = rep.representationUsingTypeProperties($.NSBitmapImageFileTypePNG, $({}));
  if (!data || data.isNil()) return 'err';
  data.writeToFileAtomically($(out), true);
  return 'ok';
}
"""

_ICON_LOCK = threading.Lock()
_ICON_MISS = {}

# 키 이름을 macOS 가상 키 코드로 바꾸는 표입니다(ANSI 배열 기준).
KEYCODES = {
    "a": 0, "s": 1, "d": 2, "f": 3, "h": 4, "g": 5, "z": 6, "x": 7, "c": 8,
    "v": 9, "b": 11, "q": 12, "w": 13, "e": 14, "r": 15, "y": 16, "t": 17,
    "1": 18, "2": 19, "3": 20, "4": 21, "6": 22, "5": 23, "=": 24, "9": 25,
    "7": 26, "-": 27, "8": 28, "0": 29, "]": 30, "o": 31, "u": 32, "[": 33,
    "i": 34, "p": 35, "return": 36, "l": 37, "j": 38, "'": 39, "k": 40,
    ";": 41, "\\": 42, ",": 43, "/": 44, "n": 45, "m": 46, ".": 47,
    "tab": 48, "space": 49, "`": 50, "delete": 51, "esc": 53,
    "f1": 122, "f2": 120, "f3": 99, "f4": 118, "f5": 96, "f6": 97, "f7": 98,
    "f8": 100, "f9": 101, "f10": 109, "f11": 103, "f12": 111,
    "home": 115, "end": 119, "pageup": 116, "pagedown": 121,
    "left": 123, "right": 124, "down": 125, "up": 126,
}
MODIFIERS = {"shift": 1 << 17, "ctrl": 1 << 18, "opt": 1 << 19, "cmd": 1 << 20}

# 미리 켜 두는 도우미입니다. 누를 때마다 osascript를 새로 켜면 그만큼 늦어집니다.
# 키 입력 권한이 없으면 macOS에 권한을 요청하고 오류를 돌려줍니다.
JXA_HELPER = r"""
ObjC.import('Cocoa');
ObjC.import('ApplicationServices');
ObjC.bindFunction('AXIsProcessTrustedWithOptions', ['bool', ['id']]);
const app = Application.currentApplication();
app.includeStandardAdditions = true;
const input = $.NSFileHandle.fileHandleWithStandardInput;
const output = $.NSFileHandle.fileHandleWithStandardOutput;
function send(text) {
  output.writeData($(text + '\n').dataUsingEncoding(4));
}
function needTrust() {
  if (!$.AXIsProcessTrustedWithOptions($({AXTrustedCheckOptionPrompt: true})))
    throw new Error('NO_ACCESSIBILITY');
}
function pressKey(code, flags) {
  needTrust();
  for (const down of [true, false]) {
    const ev = $.CGEventCreateKeyboardEvent($(), code, down);
    $.CGEventSetFlags(ev, flags);
    $.CGEventPost(0, ev);
  }
}
function playPause() {
  needTrust();
  // 16은 키보드의 재생/정지 키(NX_KEYTYPE_PLAY)입니다.
  for (const state of [0xa, 0xb]) {
    const ev = $.NSEvent.otherEventWithTypeLocationModifierFlagsTimestampWindowNumberContextSubtypeData1Data2(
      14, {x: 0, y: 0}, state << 8, 0, 0, $(), 8, (16 << 16) | (state << 8), -1);
    $.CGEventPost(0, ev.CGEvent);
  }
}
function mute() {
  app.setVolume(null, {outputMuted: !app.getVolumeSettings().outputMuted});
}
function defaultBrowser() {
  const ws = $.NSWorkspace.sharedWorkspace;
  for (const scheme of ['https://example.com', 'http://example.com']) {
    const url = ws.URLForApplicationToOpenURL($.NSURL.URLWithString($(scheme)));
    if (url && !url.isNil()) {
      const path = ObjC.unwrap(url.path);
      if (path) return path.replace(/\r?\n/g, '');
    }
  }
  throw new Error('기본 브라우저를 찾지 못했습니다');
}
send('ready');
while (true) {
  const data = input.availableData;
  if (Number(data.length) === 0) break;
  const line = ObjC.unwrap($.NSString.alloc.initWithDataEncoding(data, 4)).trim();
  const [name, code, flags] = line.split(' ');
  try {
    if (name === 'mute') mute();
    else if (name === 'playpause') playPause();
    else if (name === 'key') pressKey(Number(code), Number(flags));
    else if (name === 'browser') { send('ok ' + defaultBrowser()); continue; }
    else throw new Error('unknown command');
    send('ok');
  } catch (e) {
    send('err ' + String(e.message || e).replace(/\s+/g, ' '));
  }
}
"""


class DeckError(Exception):
    """아이패드 화면에 그대로 보여 줄 오류입니다."""


def parse_key(combo):
    """'cmd+shift+p'를 (키 코드, 보조키 플래그)로 바꿉니다."""
    if WINDOWS:
        try:
            return windows_actions.parse_key(combo)
        except KeyError as exc:
            raise DeckError(f"모르는 키입니다: {exc.args[0]}") from exc
    *mods, key = [p.strip().lower() for p in combo.split("+")]
    if key not in KEYCODES:
        raise DeckError(f"모르는 키입니다: {key}")
    flags = 0
    for mod in mods:
        if mod not in MODIFIERS:
            raise DeckError(f"모르는 보조키입니다: {mod}")
        flags |= MODIFIERS[mod]
    return KEYCODES[key], flags


def profiles(cfg):
    return {DEFAULT_PROFILE: cfg["buttons"], **cfg.get("profiles", {})}


def all_buttons(cfg):
    for buttons in profiles(cfg).values():
        yield from buttons


def config_version(cfg):
    # 실행 대상과 SSH 설정까지 비교하되 명령어와 주소는 클라이언트에 보내지 않습니다.
    raw = json.dumps(cfg, ensure_ascii=False, separators=(",", ":")).encode()
    return hmac.digest(_VERSION_KEY, raw, "sha256").hex()[:32]


def validate_config(cfg):
    if not isinstance(cfg, dict) or not isinstance(cfg.get("buttons"), list):
        raise DeckError("config.json에 buttons 목록이 없습니다")
    if "columns" in cfg:
        cols = cfg["columns"]
        if isinstance(cols, bool) or not isinstance(cols, int) or cols < 1:
            raise DeckError("columns는 1 이상의 정수여야 합니다")
    extras = cfg.get("profiles", {})
    if not isinstance(extras, dict):
        raise DeckError("profiles는 프로필 이름과 버튼 목록을 담은 객체여야 합니다")
    for name, buttons in extras.items():
        if (not isinstance(name, str) or not name.strip() or name.strip() != name
                or name == DEFAULT_PROFILE or not isinstance(buttons, list)):
            raise DeckError(f"잘못된 프로필입니다: {name}")
    seen = set()
    for b in all_buttons(cfg):
        bid = b.get("id") if isinstance(b, dict) else None
        if not isinstance(bid, str) or not bid.replace("-", "").isalnum():
            raise DeckError(f"버튼 id는 글자, 숫자, -만 쓸 수 있습니다: {bid}")
        if bid in seen:
            raise DeckError(f"버튼 id가 겹칩니다: {bid}")
        seen.add(bid)
        for field in ("label", "icon", "color", "folder"):
            if field in b and not isinstance(b[field], str):
                raise DeckError(f"{bid}: {field}는 문자열이어야 합니다")
        kind, value = b.get("type"), b.get("value")
        if kind not in ACTION_TYPES:
            raise DeckError(f"{bid}: 모르는 type입니다: {kind}")
        if kind in ("shell", "output"):
            if not (isinstance(value, list) and value
                    and all(isinstance(v, str) for v in value) and value[0].strip()):
                raise DeckError(f"{bid}: value는 문자열 목록이어야 합니다")
        elif not isinstance(value, str) or not value:
            raise DeckError(f"{bid}: value는 문자열이어야 합니다")
        if kind == "system" and value not in SYSTEM_ACTIONS:
            raise DeckError(f"{bid}: 모르는 system 동작입니다: {value}")
        if not isinstance(b.get("focusExisting", False), bool):
            raise DeckError(f"{bid}: focusExisting은 true 또는 false여야 합니다")
        if not isinstance(b.get("tabTitle", ""), str):
            raise DeckError(f"{bid}: tabTitle은 문자열이어야 합니다")
        if kind == "key":
            parse_key(value)
    return cfg


def parse_config(data):
    try:
        cfg = validate_config(json.loads(data))
    except ValueError as exc:
        raise DeckError(f"config.json을 읽지 못했습니다: {exc}") from exc
    if WINDOWS:
        # 예전 기본 버튼만 메모리에서 변환합니다. 편집기에서 저장하기 전에는 원본을 유지합니다.
        for button in all_buttons(cfg):
            app = windows_actions.AI_APPS.get(button["id"])
            if app and button["type"] == "url" and button["value"] == app[1]:
                button.update(type="app", value=app[0])
    return cfg


def load_config(path):
    try:
        return parse_config(Path(path).read_bytes())
    except (OSError, ValueError) as exc:
        raise DeckError(f"config.json을 읽지 못했습니다: {exc}") from exc


def save_config(path, cfg):
    validate_config(cfg)
    dest = Path(path)
    text = json.dumps(cfg, ensure_ascii=False, indent=2) + "\n"
    tmp = dest.with_name(f".{dest.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(dest)
    except OSError as exc:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise DeckError(f"config.json을 저장하지 못했습니다: {exc}") from exc
    return cfg


def public_config(cfg):
    """실행할 명령은 빼고 화면에 필요한 정보만 내보냅니다."""
    buttons = [
        {
            "id": b["id"],
            "profile": name,
            "folder": b.get("folder", ""),
            "label": b.get("label", b["id"]),
            "icon": b.get("icon", "key"),
            "color": b.get("color", "gray"),
            "confirm": bool(b.get("confirm")),
            "newRow": bool(b.get("newRow")),
            "output": b["type"] == "output",
            "iconKind": b["type"] if b["type"] in ("app", "url") else None,
        }
        for name, items in profiles(cfg).items() for b in items
    ]
    data = {"columns": int(cfg.get("columns", 4)), "buttons": buttons}
    data["supportsProjects"] = not WINDOWS
    data["profiles"] = list(profiles(cfg))
    data["version"] = config_version(cfg)
    return data


def run(args):
    # ssh 공유 연결은 뒤에 남아 파이프를 붙잡을 수 있어서 출력을 임시 파일로 받습니다.
    with tempfile.TemporaryFile() as out_f, tempfile.TemporaryFile() as err_f:
        try:
            command = windows_actions.command_line(args) if WINDOWS else args
            code = subprocess.run(
                command, stdin=subprocess.DEVNULL, stdout=out_f, stderr=err_f,
                timeout=TIMEOUT, creationflags=subprocess.CREATE_NO_WINDOW if WINDOWS else 0,
            ).returncode
        except FileNotFoundError as exc:
            raise DeckError(f"명령을 찾지 못했습니다: {args[0]}") from exc
        except subprocess.TimeoutExpired as exc:
            raise DeckError(f"{TIMEOUT}초 안에 끝나지 않았습니다") from exc
        except (ValueError, OSError) as exc:
            raise DeckError(f"명령을 실행하지 못했습니다: {exc}") from exc
        out_f.seek(0)
        err_f.seek(0)

        def decode(data):
            try:
                return data.decode("utf-8")
            except UnicodeDecodeError:
                return data.decode("oem" if WINDOWS else "utf-8", "replace")

        out = decode(out_f.read(MAX_OUTPUT))
        err = decode(err_f.read(MAX_OUTPUT)).strip()
    if code != 0:
        raise DeckError((err or out.strip() or f"종료 코드 {code}")[-400:])
    return out


class Helper:
    """미리 켜 둔 osascript에 한 줄씩 명령을 보냅니다."""

    def __init__(self):
        self.proc = None
        self.lock = threading.Lock()

    def _read_line(self, timeout):
        fd, buf, end = self.proc.stdout.fileno(), b"", time.monotonic() + timeout
        while not buf.endswith(b"\n"):
            left = end - time.monotonic()
            if left <= 0 or not select.select([fd], [], [], left)[0]:
                raise DeckError("맥 제어 도우미가 응답하지 않습니다")
            chunk = os.read(fd, 4096)
            if not chunk:
                raise DeckError("맥 제어 도우미가 종료됐습니다. 로그를 확인해 주세요")
            buf += chunk
        return buf.decode("utf-8", "replace").strip()

    def _start(self):
        if self.proc and self.proc.poll() is None:
            return
        self._stop()
        try:
            self.proc = subprocess.Popen(
                [OSASCRIPT, "-l", "JavaScript", "-e", JXA_HELPER],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0)
        except OSError as exc:
            raise DeckError(f"osascript를 켜지 못했습니다: {exc}") from exc
        self._read_line(10)

    def _stop(self):
        if self.proc:
            self.proc.kill()
            self.proc.wait()
            self.proc.stdin.close()
            self.proc.stdout.close()
            self.proc = None

    def warm_up(self):
        with self.lock:
            try:
                self._start()
            except DeckError as exc:
                self._stop()
                print(f"도우미 시작 실패: {exc}", file=sys.stderr, flush=True)

    def send(self, command):
        with self.lock:
            try:
                self._start()
                self.proc.stdin.write(command.encode() + b"\n")
                reply = self._read_line(5)
            except (DeckError, OSError) as exc:
                # 토글이 두 번 실행될 수 있어서 자동으로 다시 보내지 않습니다.
                self._stop()
                raise exc if isinstance(exc, DeckError) else DeckError(str(exc))
            if reply == "ok":
                return ""
            if reply.startswith("ok "):
                return reply[3:]
            # 권한을 허용한 뒤에 새 상태로 시작하도록 다시 켭니다.
            self._stop()
        if "NO_ACCESSIBILITY" in reply:
            raise DeckError("맥의 시스템 설정 > 개인정보 보호 및 보안 > 시스템 및 앱 보호 기능 오버라이드"
                            "(이전 버전은 손쉬운 사용)에서 CarryDeck의 키 입력 권한을 확인해 주세요")
        raise DeckError(reply[4:])


HELPER = Helper()


def press_key(combo):
    code, flags = parse_key(combo)
    HELPER.send(f"key {code} {flags}")


def share_ssh(args):
    """ssh 연결을 10분 동안 유지해서 두 번째부터 접속 시간을 없앱니다."""
    if WINDOWS or args[0] != "ssh":
        return args
    return ["ssh", "-o", "ControlMaster=auto", "-o", "ControlPath=~/.ssh/deck-%C",
            "-o", "ControlPersist=10m", "-o", "ServerAliveInterval=15",
            "-o", "ServerAliveCountMax=2", *args[1:]]


def play_pause():
    # macOS 27에서는 합성 미디어 키를 보내도 플레이어가 받지 못할 수 있습니다.
    # 비공개 MediaRemote API가 없는 경우에만 기존 키 입력 방식으로 대체합니다.
    try:
        media = ctypes.CDLL("/System/Library/PrivateFrameworks/MediaRemote.framework/MediaRemote")
        send = media.MRMediaRemoteSendCommand
    except (OSError, AttributeError):
        HELPER.send("playpause")
        return
    send.argtypes = (ctypes.c_uint32, ctypes.c_void_p)
    send.restype = ctypes.c_bool
    if not send(2, None):  # kMRTogglePlayPause
        raise DeckError("재생/정지 명령을 보내지 못했습니다. 맥에서 미디어를 먼저 재생해 주세요")


def open_default_browser():
    path = HELPER.send("browser")
    if not path:
        raise DeckError("기본 브라우저를 찾지 못했습니다")
    run(["/usr/bin/open", "-a", path])


def lock_screen():
    try:
        lib = ctypes.CDLL(
            "/System/Library/PrivateFrameworks/login.framework/Versions/Current/login")
        lib.SACLockScreenImmediate()
    except (OSError, AttributeError):
        # 비공개 API가 없어진 macOS에서는 화면을 끄는 것으로 대신합니다.
        run(["/usr/bin/pmset", "displaysleepnow"])


def ask_carryshell(request):
    """CarryShell의 소켓에 한 줄을 보내고 답을 받습니다. 연결할 수 없으면 None입니다."""
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(3)
            s.connect(str(CARRYSHELL_SOCK))
            s.sendall(json.dumps(request).encode() + b"\n")
            with s.makefile("rb") as f:
                reply = json.loads(f.readline())
            return reply if isinstance(reply, dict) else None
    except (OSError, ValueError):
        return None


def list_projects():
    """프로젝트 목록을 가져옵니다. CarryShell이 꺼져 있으면 마지막 목록을 씁니다."""
    cache = STATE_DIR / "projects.json"
    reply = ask_carryshell({"cmd": "projects"})
    if reply and reply.get("ok"):
        projects = reply["projects"]
        raw = json.dumps(projects, ensure_ascii=False)
        try:
            if not cache.exists() or cache.read_text(encoding="utf-8") != raw:
                cache.write_text(raw, encoding="utf-8")
        except OSError as exc:
            print(f"프로젝트 목록을 저장하지 못했습니다: {exc}", file=sys.stderr, flush=True)
        return {"running": True, "projects": projects}
    try:
        projects = json.loads(cache.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        projects = []
    return {"running": False, "projects": [{**p, "open": False} for p in projects]}


def open_project(pid):
    """CarryShell에서 프로젝트를 엽니다. 꺼져 있으면 켜고 준비될 때까지 기다립니다."""
    request = {"cmd": "open", "id": pid}
    reply = ask_carryshell(request)
    # 이미 켜져 있어도 창을 맨 앞으로 가져옵니다.
    run(["/usr/bin/open", "-a", "CarryShell"])
    end = time.monotonic() + CARRYSHELL_WAIT
    while reply is None or reply.get("error") == "not_ready":
        if time.monotonic() > end:
            raise DeckError("CarryShell이 응답하지 않습니다. 새 버전으로 업데이트했는지 확인해 주세요")
        time.sleep(0.3)
        reply = ask_carryshell(request)
    if reply.get("error") == "not_found":
        raise DeckError("CarryShell에 없는 프로젝트입니다")
    if not reply.get("ok"):
        raise DeckError("CarryShell이 요청을 거절했습니다")


def execute(button, cfg):
    kind, value = button["type"], button["value"]
    if isinstance(value, list):
        server = str(cfg.get("server", ""))
        value = [v.replace("{server}", server) for v in value]
    if button.get("focusExisting") and window_focus.supports(kind, value):
        try:
            target = value
            if kind == "system":
                target = windows_actions.default_browser() if WINDOWS else HELPER.send("browser")
            if target and window_focus.activate(target, kind == "url", button.get("tabTitle", ""), WINDOWS):
                return None
        except OSError as exc:
            raise DeckError(str(exc)) from exc
    if WINDOWS and kind not in ("shell", "output"):
        try:
            return windows_actions.execute(kind, value)
        except OSError as exc:
            raise DeckError(f"Windows에서 실행하지 못했습니다: {exc}") from exc
    if kind == "app":
        run(["/usr/bin/open", "-a", value])
    elif kind == "url":
        run(["/usr/bin/open", value])
    elif kind == "key":
        press_key(value)
    elif kind == "shell":
        run(value)
    elif kind == "output":
        return run(share_ssh(value)).rstrip() or "(출력 없음)"
    elif value == "browser":
        open_default_browser()
    elif value == "mute":
        HELPER.send("mute")
    elif value == "playpause":
        play_pause()
    elif value == "screenshot":
        run(["/usr/bin/open", "-a", "Screenshot"])
    elif value == "lock":
        lock_screen()
    return None


def detect_image_ext(data):
    """신뢰할 수 있는 래스터 이미지(PNG/JPEG/WebP)의 확장자를 판별합니다."""
    if len(data) < 64:
        return None
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


def extract_app_icon(app_name, dest):
    """설치된 macOS 앱의 공식 아이콘을 PNG 파일로 저장합니다."""
    if WINDOWS:
        return None
    tmp = dest.with_name(f".{dest.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        proc = subprocess.run(
            [OSASCRIPT, "-l", "JavaScript", "-e", JXA_ICON, app_name, str(tmp)],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10,
        )
        if proc.returncode == 0 and proc.stdout.strip() == "ok" and tmp.exists():
            data = tmp.read_bytes()
            if detect_image_ext(data) == ".png":
                tmp.replace(dest)
                return data, "image/png"
    except (OSError, subprocess.SubprocessError):
        pass
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass
    return None


def _icon_candidates(url):
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return []
    host = parsed.hostname
    headers = {"User-Agent": ICON_UA}
    found = []
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=5) as resp:
            page = resp.read(120_000).decode("utf-8", "ignore")
            final_url = resp.geturl()
        for tag in re.findall(r"<link\b[^>]+>", page, re.I):
            rel_m = re.search(r"""rel\s*=\s*["']([^"']+)["']""", tag, re.I)
            href_m = re.search(r"""href\s*=\s*["']([^"']+)["']""", tag, re.I)
            if not (rel_m and href_m):
                continue
            rel = rel_m.group(1).lower()
            if "icon" not in rel:
                continue
            sizes_m = re.search(r"""sizes\s*=\s*["'](\d+)x\d+["']""", tag, re.I)
            size = int(sizes_m.group(1)) if sizes_m else (180 if "apple-touch" in rel else 64)
            prio = (2 if "apple-touch" in rel else 1, size)
            found.append((prio, urljoin(final_url, html.unescape(href_m.group(1)))))
    except (OSError, urllib.error.URLError, ValueError):
        pass
    found.sort(key=lambda item: item[0], reverse=True)
    urls = [u for _, u in found]
    urls.append(f"https://{host}/apple-touch-icon.png")
    urls.append(f"https://www.google.com/s2/favicons?domain={host}&sz=256")
    return urls


def fetch_url_icon(url, stem):
    """웹 사이트의 공식 고해상도 아이콘을 내려받아 캐시에 저장합니다."""
    headers = {"User-Agent": ICON_UA}
    for icon_url in _icon_candidates(url):
        if urlparse(icon_url).scheme not in ("http", "https"):
            continue
        try:
            req = urllib.request.Request(icon_url, headers=headers)
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = resp.read(MAX_ICON_BYTES + 1)
        except (OSError, urllib.error.URLError, ValueError):
            continue
        if len(data) > MAX_ICON_BYTES:
            continue
        ext = detect_image_ext(data)
        if not ext:
            continue
        dest = stem.with_suffix(ext)
        tmp = dest.with_name(f".{dest.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        try:
            tmp.write_bytes(data)
            tmp.replace(dest)
        except OSError:
            try:
                tmp.unlink()
            except OSError:
                pass
        return data, ICON_TYPES[ext]
    return None


def get_button_icon(button):
    """app/url 버튼의 공식 아이콘을 캐시에서 읽거나 추출해 (bytes, content_type)로 돌려줍니다."""
    kind, value = button.get("type"), button.get("value")
    if kind not in ("app", "url") or not isinstance(value, str) or not value:
        return None
    cache_key = hashlib.sha256(f"{kind}:{value}".encode()).hexdigest()[:24]
    cache_dir = STATE_DIR / "icons"
    for ext, ctype in ICON_TYPES.items():
        path = cache_dir / f"{cache_key}{ext}"
        if path.exists():
            try:
                return path.read_bytes(), ctype
            except OSError:
                pass
    with _ICON_LOCK:
        for ext, ctype in ICON_TYPES.items():
            path = cache_dir / f"{cache_key}{ext}"
            if path.exists():
                try:
                    return path.read_bytes(), ctype
                except OSError:
                    pass
        missed_at = _ICON_MISS.get(cache_key)
        if missed_at is not None and time.monotonic() - missed_at < ICON_MISS_TTL:
            return None
        try:
            cache_dir.mkdir(parents=True, exist_ok=True)
            cache_dir.chmod(0o700)
        except OSError:
            pass
        stem = cache_dir / cache_key
        result = (
            extract_app_icon(value, stem.with_suffix(".png"))
            if kind == "app"
            else fetch_url_icon(value, stem)
        )
        if result is None:
            _ICON_MISS[cache_key] = time.monotonic()
        else:
            _ICON_MISS.pop(cache_key, None)
        return result


def warm_icons(config_path):
    """서버 시작 시 설정된 app/url 버튼의 공식 아이콘을 백그라운드에서 미리 캐시합니다."""
    try:
        cfg = load_config(config_path)
    except DeckError:
        return
    for button in all_buttons(cfg):
        if button.get("type") in ("app", "url"):
            try:
                get_button_icon(button)
            except Exception:
                pass


def load_token():
    prepare_state_dir()
    path = STATE_DIR / "token"
    if not path.exists():
        STATE_DIR.chmod(0o700)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(secrets.token_urlsafe(24))
    token = path.read_text().strip()
    if not token:
        raise DeckError("접속 토큰 파일이 비어 있습니다")
    return token


def is_allowed(ip):
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return any(addr in net for net in ALLOWED_NETS)


class Handler(BaseHTTPRequestHandler):
    server_version = "CarryDeck"
    sys_version = ""
    # 연결을 유지하고 응답을 한 번에 보내서 누를 때의 지연을 줄입니다.
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True
    wbufsize = 65536
    timeout = 75
    config_path = DEFAULT_CONFIG
    token = ""
    busy = set()
    busy_lock = threading.Lock()

    def reply(self, status, body, ctype="application/json; charset=utf-8", cache="no-store"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)

    def authorized(self):
        got = self.headers.get("Authorization", "")
        want = f"Bearer {self.token}"
        if hmac.compare_digest(got.encode(), want.encode()):
            return True
        self.reply(401, {"error": "토큰이 맞지 않습니다"})
        return False

    def allowed(self):
        if is_allowed(self.client_address[0]):
            return True
        self.reply(403, {"error": "허용되지 않은 네트워크입니다"})
        return False

    def do_GET(self):
        if not self.allowed():
            return
        if self.path in STATIC:
            name, ctype = STATIC[self.path]
            self.reply(200, (ROOT / name).read_bytes(), ctype)
        elif self.path == "/api/config":
            if self.authorized():
                try:
                    self.reply(200, public_config(load_config(self.config_path)))
                except DeckError as exc:
                    self.reply(500, {"error": str(exc)})
        elif self.path == "/api/projects":
            if self.authorized():
                if WINDOWS:
                    self.reply(200, {"supportsProjects": False, "projects": []})
                else:
                    self.reply(200, list_projects())
        elif self.path.startswith("/api/icon/"):
            if self.authorized():
                bid = unquote(self.path[len("/api/icon/"):])
                try:
                    cfg = load_config(self.config_path)
                except DeckError as exc:
                    self.reply(500, {"error": str(exc)})
                    return
                button = next((b for b in all_buttons(cfg) if b["id"] == bid), None)
                if button is None:
                    self.reply(404, {"error": "없는 버튼입니다"})
                    return
                icon = get_button_icon(button)
                if icon is None:
                    self.reply(404, {"error": "아이콘을 찾지 못했습니다"})
                    return
                data, ctype = icon
                self.reply(200, data, ctype)
        else:
            self.reply(404, {"error": "없는 주소입니다"})

    def do_POST(self):
        if not self.allowed() or not self.authorized():
            return
        if self.headers.get("Content-Length", "0") != "0" or self.headers.get("Transfer-Encoding"):
            self.close_connection = True
            self.reply(400, {"error": "본문은 받지 않습니다"})
            return
        prefix = "/api/project/"
        if not WINDOWS and self.path.startswith(prefix):
            try:
                open_project(unquote(self.path[len(prefix):]))
                self.reply(200, {"ok": True})
            except DeckError as exc:
                self.reply(500, {"error": str(exc)})
            return
        prefix = "/api/press/"
        if not self.path.startswith(prefix):
            self.reply(404, {"error": "없는 주소입니다"})
            return
        bid = unquote(self.path[len(prefix):])
        try:
            cfg = load_config(self.config_path)
            if self.headers.get("X-Deck-Version") != config_version(cfg):
                self.reply(412, {"error": "설정이 바뀌었습니다. 버튼판을 새로고침한 뒤 다시 눌러 주세요"})
                return
            button = next((b for b in all_buttons(cfg) if b["id"] == bid), None)
            if button is None:
                self.reply(404, {"error": "없는 버튼입니다"})
                return
            with self.busy_lock:
                if bid in self.busy:
                    self.reply(409, {"error": "아직 실행 중입니다"})
                    return
                self.busy.add(bid)
            started = time.monotonic()
            try:
                output = execute(button, cfg)
            finally:
                ms = (time.monotonic() - started) * 1000
                print(f"{bid}: {ms:.0f}ms", file=sys.stderr, flush=True)
                with self.busy_lock:
                    self.busy.discard(bid)
            self.reply(200, {"ok": True, "output": output})
        except DeckError as exc:
            self.reply(500, {"error": str(exc)})

    def log_message(self, fmt, *args):
        # 주기적으로 오는 상태 확인과 아이콘 요청은 기록하지 않습니다.
        path = self.path_or_empty()
        if path not in ("/api/config", "/api/projects") and not path.startswith("/api/icon/"):
            sys.stderr.write(f"{self.log_date_time_string()} "
                             f"{self.client_address[0]} {fmt % args}\n")

    def path_or_empty(self):
        return getattr(self, "path", "") or ""


class DeckServer(ThreadingHTTPServer):
    # Windows에서 같은 포트를 다른 프로세스가 함께 열지 못하게 합니다.
    allow_reuse_address = not WINDOWS

    def server_bind(self):
        if WINDOWS:
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        # HTTPServer의 역방향 DNS 조회가 오프라인에서 창 표시를 지연시킬 수 있습니다.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address


def create_server(config, host="0.0.0.0", port=DEFAULT_PORT):
    load_config(config)

    class DeckHandler(Handler):
        config_path = Path(config)
        token = load_token()

    return DeckServer((host, port), DeckHandler)


def warm_up(config):
    if not WINDOWS:
        threading.Thread(target=HELPER.warm_up, daemon=True).start()
        threading.Thread(target=warm_icons, args=(config,), daemon=True).start()


def main():
    ap = argparse.ArgumentParser(description="CarryDeck 서버입니다.")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--print-token", action="store_true", help="토큰만 출력하고 끝냅니다")
    ap.add_argument("--check", action="store_true", help="설정 파일만 검사합니다")
    args = ap.parse_args()
    if args.print_token:
        print(load_token())
        return
    if args.check:
        try:
            cfg = load_config(args.config)
        except DeckError as exc:
            sys.exit(f"설정 오류: {exc}")
        print(f"설정이 올바릅니다. 버튼 {len(cfg['buttons'])}개입니다.")
        return
    with create_server(args.config, args.host, args.port) as httpd:
        warm_up(args.config)
        print(f"CarryDeck 실행 중: 포트 {args.port}", file=sys.stderr, flush=True)
        httpd.serve_forever()


if __name__ == "__main__":
    main()
