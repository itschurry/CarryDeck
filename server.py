#!/usr/bin/env python3
"""ipad-deck: 아이패드 버튼으로 맥을 제어하는 서버입니다.

config.json에 등록된 버튼만 실행합니다. 아이패드는 버튼 id만 보낼 수 있고,
명령어 자체는 보낼 수 없습니다. macOS 기본 python3(3.9 이상)만 있으면 됩니다.
"""
import argparse
import ctypes
import hashlib
import hmac
import ipaddress
import json
import os
import secrets
import select
import socket
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent
STATE_DIR = Path(
    os.environ.get("IPAD_DECK_STATE", "~/Library/Application Support/ipad-deck")
).expanduser()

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
}
ACTION_TYPES = ("app", "url", "key", "shell", "output", "system")
SYSTEM_ACTIONS = ("mute", "playpause", "screenshot", "lock")
TIMEOUT = 20
OSASCRIPT = "/usr/bin/osascript"
CARRYSHELL_SOCK = Path(os.environ.get(
    "CARRYSHELL_SOCK", "~/Library/Application Support/carryshell/deck/deck.sock"
)).expanduser()
CARRYSHELL_WAIT = 15
MAX_OUTPUT = 20000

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
# 손쉬운 사용 권한이 없으면 macOS 허용 창을 띄우고 오류를 돌려줍니다.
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
    *mods, key = [p.strip().lower() for p in combo.split("+")]
    if key not in KEYCODES:
        raise DeckError(f"모르는 키입니다: {key}")
    flags = 0
    for mod in mods:
        if mod not in MODIFIERS:
            raise DeckError(f"모르는 보조키입니다: {mod}")
        flags |= MODIFIERS[mod]
    return KEYCODES[key], flags


def load_config(path):
    try:
        cfg = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise DeckError(f"config.json을 읽지 못했습니다: {exc}") from exc
    if not isinstance(cfg, dict) or not isinstance(cfg.get("buttons"), list):
        raise DeckError("config.json에 buttons 목록이 없습니다")
    seen = set()
    for b in cfg["buttons"]:
        bid = b.get("id") if isinstance(b, dict) else None
        if not isinstance(bid, str) or not bid.replace("-", "").isalnum():
            raise DeckError(f"버튼 id는 글자, 숫자, -만 쓸 수 있습니다: {bid}")
        if bid in seen:
            raise DeckError(f"버튼 id가 겹칩니다: {bid}")
        seen.add(bid)
        kind, value = b.get("type"), b.get("value")
        if kind not in ACTION_TYPES:
            raise DeckError(f"{bid}: 모르는 type입니다: {kind}")
        if kind in ("shell", "output"):
            if not (isinstance(value, list) and value
                    and all(isinstance(v, str) for v in value)):
                raise DeckError(f"{bid}: value는 문자열 목록이어야 합니다")
        elif not isinstance(value, str) or not value:
            raise DeckError(f"{bid}: value는 문자열이어야 합니다")
        if kind == "system" and value not in SYSTEM_ACTIONS:
            raise DeckError(f"{bid}: 모르는 system 동작입니다: {value}")
        if kind == "key":
            parse_key(value)
    return cfg


def public_config(cfg):
    """실행할 명령은 빼고 화면에 필요한 정보만 내보냅니다."""
    buttons = [
        {
            "id": b["id"],
            "label": b.get("label", b["id"]),
            "icon": b.get("icon", "key"),
            "color": b.get("color", "gray"),
            "confirm": bool(b.get("confirm")),
            "newRow": bool(b.get("newRow")),
            "output": b["type"] == "output",
        }
        for b in cfg["buttons"]
    ]
    data = {"columns": int(cfg.get("columns", 4)), "buttons": buttons}
    raw = json.dumps(data, sort_keys=True).encode()
    data["version"] = hashlib.sha256(raw).hexdigest()[:12]
    return data


def run(args):
    # ssh 공유 연결은 뒤에 남아 파이프를 붙잡을 수 있어서 출력을 임시 파일로 받습니다.
    with tempfile.TemporaryFile() as out_f, tempfile.TemporaryFile() as err_f:
        try:
            code = subprocess.run(
                args, stdin=subprocess.DEVNULL, stdout=out_f, stderr=err_f,
                timeout=TIMEOUT,
            ).returncode
        except FileNotFoundError as exc:
            raise DeckError(f"명령을 찾지 못했습니다: {args[0]}") from exc
        except subprocess.TimeoutExpired as exc:
            raise DeckError(f"{TIMEOUT}초 안에 끝나지 않았습니다") from exc
        out_f.seek(0)
        err_f.seek(0)
        out = out_f.read(MAX_OUTPUT).decode("utf-8", "replace")
        err = err_f.read(MAX_OUTPUT).decode("utf-8", "replace").strip()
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
                return
            # 권한을 허용한 뒤에 새 상태로 시작하도록 다시 켭니다.
            self._stop()
        if "NO_ACCESSIBILITY" in reply:
            raise DeckError("맥의 시스템 설정 > 개인정보 보호 및 보안 > 손쉬운 사용에서 허용해 주세요")
        raise DeckError(reply[4:])


HELPER = Helper()


def press_key(combo):
    code, flags = parse_key(combo)
    HELPER.send(f"key {code} {flags}")


def share_ssh(args):
    """ssh 연결을 10분 동안 유지해서 두 번째부터 접속 시간을 없앱니다."""
    if args[0] != "ssh":
        return args
    return ["ssh", "-o", "ControlMaster=auto", "-o", "ControlPath=~/.ssh/deck-%C",
            "-o", "ControlPersist=10m", "-o", "ServerAliveInterval=15",
            "-o", "ServerAliveCountMax=2", *args[1:]]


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
    elif value == "mute":
        HELPER.send("mute")
    elif value == "playpause":
        HELPER.send("playpause")
    elif value == "screenshot":
        run(["/usr/bin/open", "-a", "Screenshot"])
    elif value == "lock":
        lock_screen()
    return None


def load_token():
    path = STATE_DIR / "token"
    if not path.exists():
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        STATE_DIR.chmod(0o700)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(secrets.token_urlsafe(24))
    return path.read_text().strip()


def is_allowed(ip):
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return any(addr in net for net in ALLOWED_NETS)


class Handler(BaseHTTPRequestHandler):
    server_version = "ipad-deck"
    sys_version = ""
    # 연결을 유지하고 응답을 한 번에 보내서 누를 때의 지연을 줄입니다.
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True
    wbufsize = 65536
    timeout = 75
    config_path = ROOT / "config.json"
    token = ""
    busy = set()
    busy_lock = threading.Lock()

    def reply(self, status, body, ctype="application/json; charset=utf-8"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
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
                self.reply(200, list_projects())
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
        if self.path.startswith(prefix):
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
        bid = self.path[len(prefix):]
        try:
            cfg = load_config(self.config_path)
            button = next((b for b in cfg["buttons"] if b["id"] == bid), None)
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
        # 주기적으로 오는 상태 확인은 기록하지 않습니다.
        if self.path_or_empty() not in ("/api/config", "/api/projects"):
            sys.stderr.write(f"{self.log_date_time_string()} "
                             f"{self.client_address[0]} {fmt % args}\n")

    def path_or_empty(self):
        return getattr(self, "path", "") or ""


def main():
    ap = argparse.ArgumentParser(description="ipad-deck 서버입니다.")
    ap.add_argument("--port", type=int, default=8787)
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--config", default=str(ROOT / "config.json"))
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
    Handler.token = load_token()
    Handler.config_path = Path(args.config)
    threading.Thread(target=HELPER.warm_up, daemon=True).start()
    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"ipad-deck 실행 중: 포트 {args.port}", file=sys.stderr, flush=True)
    httpd.serve_forever()


if __name__ == "__main__":
    main()
