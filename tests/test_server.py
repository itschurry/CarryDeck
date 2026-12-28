"""맥 기능은 실행하지 않고 설정, 인증, 버튼 처리만 확인합니다."""
import http.client
import json
import os
import socket
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch
from pathlib import Path

os.environ["CARRYDECK_STATE"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server  # noqa: E402


def write(cfg):
    path = Path(tempfile.mkdtemp()) / "config.json"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    return path


class ConfigTest(unittest.TestCase):
    def test_carrydeck_migration(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            previous, current = base / "ipad-deck", base / "CarryDeck"
            previous.mkdir()
            (previous / "token").write_text("existing-token")
            (previous / "config.json").write_text('{"buttons":[]}')
            (previous / "desktop.ini").write_text("background=true")
            with patch.multiple(server, _base=base, _state_override=None, STATE_DIR=current):
                self.assertEqual(server.load_token(), "existing-token")
                self.assertFalse(previous.exists())
                self.assertEqual(server.load_config(current / "config.json"), {"buttons": []})
                self.assertEqual((current / "desktop.ini").read_text(), "background=true")
                previous.mkdir()
                (previous / "token").write_text("different-token")
                self.assertEqual(server.load_token(), "existing-token")

    def test_custom_state_does_not_move_existing_settings(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            previous, custom = base / "ipad-deck", base / "custom"
            previous.mkdir()
            (previous / "token").write_text("existing-token")
            with patch.multiple(server, _base=base, _state_override=str(custom), STATE_DIR=custom):
                self.assertNotEqual(server.load_token(), "existing-token")
                self.assertTrue((custom / "token").is_file())
                self.assertTrue((previous / "token").is_file())

    def test_shipped_config(self):
        cfg = server.load_config(server.ROOT / "config.json")
        self.assertEqual(len(cfg["buttons"]), 13)
        self.assertNotIn("ssh -", json.dumps(server.public_config(cfg)))
        self.assertNotIn("value", server.public_config(cfg)["buttons"][0])

    def test_bad_configs(self):
        ok = {"id": "a", "type": "app", "value": "X"}
        for buttons in (
            [ok, ok],
            [{**ok, "id": "../x"}],
            [{**ok, "type": "eval"}],
            [{**ok, "type": "shell", "value": "rm"}],
            [{**ok, "type": "key", "value": "cmd+nope"}],
            [{**ok, "type": "system", "value": "reboot"}],
            [{**ok, "type": "terminal", "value": ["ls"]}],
            ["a"],
        ):
            with self.subTest(buttons), self.assertRaises(server.DeckError):
                server.load_config(write({"buttons": buttons}))

    @unittest.skipIf(server.WINDOWS, "macOS key codes")
    def test_key(self):
        self.assertEqual(server.parse_key("cmd+shift+p"), (35, (1 << 20) | (1 << 17)))

    def test_profiles_and_version(self):
        button = {"id": "site", "type": "url", "value": "https://one.example", "folder": "개발"}
        cfg = {"buttons": [], "profiles": {"업무": [button]}}
        data = server.public_config(server.validate_config(cfg))
        self.assertEqual(data["profiles"], ["기본", "업무"])
        self.assertEqual(data["buttons"][0]["folder"], "개발")
        self.assertNotIn("one.example", json.dumps(data))
        button["value"] = "https://two.example"
        self.assertNotEqual(data["version"], server.config_version(cfg))
        for extra in ({"기본": []}, {"": []}, {"작업": "x"}, {"작업": [button]}):
            with self.assertRaises(server.DeckError):
                server.validate_config({"buttons": [button], "profiles": extra})
        with self.assertRaises(server.DeckError):
            server.validate_config({"buttons": [{**button, "label": 123}]})

    def test_networks(self):
        for ip in ("127.0.0.1", "192.168.0.5", "192.168.75.9", "100.100.1.2"):
            self.assertTrue(server.is_allowed(ip), ip)
        for ip in ("8.8.8.8", "211.34.1.1", "100.128.0.1", "::1", "x"):
            self.assertFalse(server.is_allowed(ip), ip)


@unittest.skipIf(server.WINDOWS, "macOS CarryShell")
class CarryShellTest(unittest.TestCase):
    PROJECT = {"id": "pj_1", "name": "api", "folder": "", "detail": "srv", "open": True}

    def setUp(self):
        self.old = server.CARRYSHELL_SOCK, server.CARRYSHELL_WAIT, server.run
        server.CARRYSHELL_SOCK = Path(tempfile.mkdtemp()) / "deck.sock"
        server.CARRYSHELL_WAIT = 1
        self.ran = []
        server.run = self.ran.append

    def tearDown(self):
        server.CARRYSHELL_SOCK, server.CARRYSHELL_WAIT, server.run = self.old

    def serve(self, *replies):
        """정해 둔 답을 차례로 보내는 가짜 CarryShell입니다."""
        path = server.CARRYSHELL_SOCK
        listener = socket.socket(socket.AF_UNIX)
        listener.bind(str(path))
        listener.listen()
        self.got = []

        def loop():
            for reply in replies:
                conn, _ = listener.accept()
                with conn, conn.makefile("rb") as f:
                    self.got.append(json.loads(f.readline()))
                    conn.sendall(json.dumps(reply).encode() + b"\n")
            listener.close()
            path.unlink()

        thread = threading.Thread(target=loop)
        thread.start()
        return thread

    def test_list_and_cache(self):
        thread = self.serve({"ok": True, "projects": [self.PROJECT]})
        self.assertEqual(server.list_projects(), {"running": True, "projects": [self.PROJECT]})
        thread.join()
        self.assertEqual(server.list_projects(),
                         {"running": False, "projects": [{**self.PROJECT, "open": False}]})

    def test_open_waits_until_ready(self):
        self.serve({"ok": False, "error": "not_ready"}, {"ok": True})
        server.open_project("pj_1")
        self.assertEqual(self.got[-1], {"cmd": "open", "id": "pj_1"})
        self.assertEqual(self.ran, [["/usr/bin/open", "-a", "CarryShell"]])

    def test_open_errors(self):
        with self.assertRaisesRegex(server.DeckError, "응답하지"):
            server.open_project("pj_1")
        self.serve({"ok": False, "error": "not_found"})
        with self.assertRaisesRegex(server.DeckError, "없는 프로젝트"):
            server.open_project("x")


@unittest.skipIf(server.WINDOWS, "macOS osascript")
class HelperTest(unittest.TestCase):
    def setUp(self):
        # osascript 대신 같은 규칙으로 답하는 가짜 도우미를 씁니다.
        fake = Path(tempfile.mkdtemp()) / "osascript"
        fake.write_text(f"#!{sys.executable}\n" + """
import os, sys
print("ready", flush=True)
for line in sys.stdin:
    line = line.strip()
    if line == "die":
        sys.exit()
    if line == "browser":
        print("ok /Applications/Safari.app", flush=True)
    else:
        print("err NO_ACCESSIBILITY" if line == "playpause" else "ok", flush=True)
""")
        fake.chmod(0o700)
        self.old, server.OSASCRIPT = server.OSASCRIPT, str(fake)
        self.helper = server.Helper()

    def tearDown(self):
        self.helper._stop()
        server.OSASCRIPT = self.old

    def test_reuse_and_recover(self):
        self.helper.send("mute")
        pid = self.helper.proc.pid
        self.helper.send("key 1 0")
        self.assertEqual(self.helper.proc.pid, pid)
        with self.assertRaisesRegex(server.DeckError, "손쉬운 사용"):
            self.helper.send("playpause")
        self.helper.send("mute")
        with self.assertRaises(server.DeckError):
            self.helper.send("die")
        self.helper.send("mute")
        self.assertEqual(self.helper.send("browser"), "/Applications/Safari.app")

    def test_share_ssh(self):
        self.assertEqual(server.share_ssh(["echo", "a"]), ["echo", "a"])
        self.assertEqual(server.share_ssh(["ssh", "h", "ls"])[-2:], ["h", "ls"])


@unittest.skipIf(server.WINDOWS, "macOS MediaRemote")
@patch.object(server.HELPER, "send")
@patch("server.ctypes.CDLL")
class MediaTest(unittest.TestCase):
    def test_toggle_once_without_key_permission(self, library, helper):
        send = library.return_value.MRMediaRemoteSendCommand
        send.return_value = True
        server.execute({"type": "system", "value": "playpause"}, {})
        send.assert_called_once_with(2, None)
        helper.assert_not_called()

    def test_rejected_command_is_not_repeated(self, library, helper):
        send = library.return_value.MRMediaRemoteSendCommand
        send.return_value = False
        with self.assertRaisesRegex(server.DeckError, "재생/정지"):
            server.play_pause()
        send.assert_called_once_with(2, None)
        helper.assert_not_called()

    def test_key_fallback_when_unavailable(self, library, helper):
        library.side_effect = [OSError(), object()]
        for _ in range(2):
            server.play_pause()
            helper.assert_called_once_with("playpause")
            helper.reset_mock()


@unittest.skipIf(server.WINDOWS, "macOS default browser")
class DefaultBrowserTest(unittest.TestCase):
    @patch("server.run")
    @patch.object(server.HELPER, "send", return_value="/System/Applications/Safari.app")
    def test_opens_default_browser_app(self, helper_send, run):
        server.execute({"type": "system", "value": "browser"}, {})
        helper_send.assert_called_once_with("browser")
        run.assert_called_once_with(["/usr/bin/open", "-a", "/System/Applications/Safari.app"])

    @patch("server.run")
    @patch.object(server.HELPER, "send", return_value="")
    def test_missing_default_browser_raises(self, helper_send, run):
        with self.assertRaisesRegex(server.DeckError, "기본 브라우저"):
            server.execute({"type": "system", "value": "browser"}, {})
        run.assert_not_called()


class WindowsTest(unittest.TestCase):
    @patch.object(server, "WINDOWS", True)
    def test_config(self):
        cfg = server.load_config(server.ROOT / "config.windows.json")
        self.assertEqual(len(cfg["buttons"]), 13)
        self.assertEqual(server.parse_key("win+shift+s"), [91, 16, 83])
        with self.assertRaises(server.DeckError):
            server.parse_key("win+unknown")
        self.assertEqual(server.share_ssh(["ssh", "h"]), ["ssh", "h"])

    @patch.object(server, "WINDOWS", True)
    @patch("windows_actions.press")
    def test_media(self, press):
        for name, keys in (("mute", [173]), ("playpause", [179]), ("screenshot", [91, 16, 83])):
            server.execute({"type": "system", "value": name}, {})
            press.assert_called_with(keys)

    @patch.object(server, "WINDOWS", True)
    @patch("windows_actions.os.startfile", create=True)
    def test_launch(self, start):
        server.execute({"type": "app", "value": "explorer.exe"}, {})
        start.assert_called_once_with("explorer.exe")

    @patch.object(server, "WINDOWS", True)
    @patch("windows_actions.os.startfile", create=True)
    @patch("windows_actions.default_browser", return_value=r"C:\Program Files\Browser\browser.exe")
    def test_default_browser(self, default_browser, start):
        server.execute({"type": "system", "value": "browser"}, {})
        default_browser.assert_called_once_with()
        start.assert_called_once_with(r"C:\Program Files\Browser\browser.exe")

    @patch.object(server, "WINDOWS", True)
    @patch("windows_actions.os.startfile", create=True)
    @patch("windows_actions.default_browser", return_value=None)
    def test_default_browser_fallback(self, default_browser, start):
        server.execute({"type": "system", "value": "browser"}, {})
        start.assert_called_once_with("https://www.google.com/")


class HttpTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        config = write({"server": "srv", "buttons": [
            {"id": "echo", "type": "output", "value": [sys.executable, "-c", "print('hi {server}')"]},
            {"id": "bad", "type": "shell", "value": [sys.executable, "-c", "raise SystemExit(1)"]},
            {"id": "app1", "type": "app", "value": "FakeApp"},
        ]})
        cls.httpd = server.create_server(config, "127.0.0.1", 0)
        cls.httpd.RequestHandlerClass.log_message = lambda *a: None
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def call(self, path, method="GET", token=None, version=None):
        token = self.httpd.RequestHandlerClass.token if token is None else token
        headers = {"Authorization": f"Bearer {token}"}
        if version is None:
            version = server.config_version(server.load_config(self.httpd.RequestHandlerClass.config_path))
        if version:
            headers["X-Deck-Version"] = version
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.httpd.server_port}{path}", method=method,
            headers=headers)
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.read()

    @patch.object(server, "WINDOWS", True)
    def test_windows_projects_disabled(self):
        self.assertFalse(json.loads(self.call("/api/config")[1])["supportsProjects"])
        self.assertFalse(json.loads(self.call("/api/projects")[1])["supportsProjects"])
        self.assertEqual(self.call("/api/project/abc", "POST")[0], 404)

    def test_remote_icons(self):
        page = self.call("/")[1]
        for name, size in (("icon.png", 1024), ("apple-touch-icon.png", 180)):
            self.assertIn(f'href="/{name}"'.encode(), page)
            status, data = self.call("/" + name, token="no-pairing")
            self.assertEqual(status, 200)
            self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertEqual(data[16:24], size.to_bytes(4, "big") * 2)

    def test_auth(self):
        self.assertEqual(self.call("/api/config", token="x")[0], 401)
        self.assertEqual(self.call("/api/press/echo", "POST", token="x")[0], 401)
        self.assertEqual(self.call("/api/config")[0], 200)

    def test_press(self):
        status, body = self.call("/api/press/echo", "POST")
        self.assertEqual((status, json.loads(body)["output"]), (200, "hi srv"))
        self.assertEqual(self.call("/api/press/bad", "POST")[0], 500)
        self.assertEqual(self.call("/api/press/none", "POST")[0], 404)
        self.assertEqual(self.call("/api/press/echo")[0], 404)

    @patch.object(server, "execute", return_value=None)
    def test_version_required_and_stale_press_is_not_executed(self, execute):
        path = self.httpd.RequestHandlerClass.config_path
        original = path.read_bytes()
        self.addCleanup(path.write_bytes, original)
        old = json.loads(self.call("/api/config")[1])["version"]
        cfg = server.load_config(path)
        cfg["server"] = "updated"
        cfg["profiles"] = {"프로필": [{"id": "new", "type": "system", "value": "mute"}]}
        server.save_config(path, cfg)
        for version in ("", old):
            self.assertEqual(self.call("/api/press/echo", "POST", version=version)[0], 412)
        execute.assert_not_called()
        fresh = json.loads(self.call("/api/config")[1])["version"]
        self.assertEqual(self.call("/api/press/new", "POST", version=fresh)[0], 200)
        execute.assert_called_once()
        self.assertEqual(execute.call_args.args[0]["id"], "new")

    def test_keep_alive(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.httpd.server_port)
        auth = {"Authorization": f"Bearer {self.httpd.RequestHandlerClass.token}"}
        conn.request("GET", "/api/config", headers=auth)
        auth["X-Deck-Version"] = json.loads(conn.getresponse().read())["version"]
        sock = conn.sock
        self.assertIsNotNone(sock)
        conn.request("POST", "/api/press/echo", headers=auth)
        self.assertEqual(conn.getresponse().read()[:11], b'{"ok": true')
        self.assertIs(conn.sock, sock)
        conn.request("POST", "/api/press/echo", body=b"x", headers=auth)
        r = conn.getresponse()
        r.read()
        self.assertEqual(r.status, 400)
        conn.close()

    def test_static(self):
        self.assertEqual(self.call("/")[0], 200)
        for p in ("/config.json", "/../server.py", "/token"):
            self.assertEqual(self.call(p)[0], 404)

    @unittest.skipIf(server.WINDOWS, "POSIX file modes")
    def test_token_mode(self):
        mode = (server.STATE_DIR / "token").stat().st_mode & 0o777
        self.assertEqual(mode, 0o600)

    def test_icon_endpoint(self):
        fake_png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 80
        old_extract = server.extract_app_icon
        calls = []

        def fake_extract(name, dest):
            calls.append(name)
            dest.write_bytes(fake_png)
            return fake_png, "image/png"

        server.extract_app_icon = fake_extract
        server._ICON_MISS.clear()
        try:
            self.assertEqual(self.call("/api/icon/app1", token="x")[0], 401)
            self.assertEqual(self.call("/api/icon/echo")[0], 404)
            self.assertEqual(self.call("/api/icon/missing")[0], 404)
            status, body = self.call("/api/icon/app1")
            self.assertEqual((status, body), (200, fake_png))
            # 두 번째 요청은 디스크 캐시를 써서 추출 함수를 다시 부르지 않습니다.
            status2, body2 = self.call("/api/icon/app1")
            self.assertEqual((status2, body2), (200, fake_png))
            self.assertEqual(calls, ["FakeApp"])
        finally:
            server.extract_app_icon = old_extract

    def test_detect_image_ext(self):
        self.assertEqual(server.detect_image_ext(b"\x89PNG\r\n\x1a\n" + b"0" * 64), ".png")
        self.assertEqual(server.detect_image_ext(b"\xff\xd8\xff" + b"0" * 64), ".jpg")
        self.assertEqual(server.detect_image_ext(b"RIFF1234WEBP" + b"0" * 64), ".webp")
        self.assertIsNone(server.detect_image_ext(b"<svg></svg>" + b" " * 80))
        self.assertIsNone(server.detect_image_ext(b"short"))


if __name__ == "__main__":
    unittest.main()
