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
from http.server import ThreadingHTTPServer
from pathlib import Path

os.environ["IPAD_DECK_STATE"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server  # noqa: E402


def write(cfg):
    path = Path(tempfile.mkdtemp()) / "config.json"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    return path


class ConfigTest(unittest.TestCase):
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

    def test_key(self):
        self.assertEqual(server.parse_key("cmd+shift+p"), (35, (1 << 20) | (1 << 17)))

    def test_networks(self):
        for ip in ("127.0.0.1", "192.168.0.5", "192.168.75.9", "100.100.1.2"):
            self.assertTrue(server.is_allowed(ip), ip)
        for ip in ("8.8.8.8", "211.34.1.1", "100.128.0.1", "::1", "x"):
            self.assertFalse(server.is_allowed(ip), ip)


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

    def test_share_ssh(self):
        self.assertEqual(server.share_ssh(["echo", "a"]), ["echo", "a"])
        self.assertEqual(server.share_ssh(["ssh", "h", "ls"])[-2:], ["h", "ls"])


class HttpTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server.Handler.token = server.load_token()
        server.Handler.config_path = write({"server": "srv", "buttons": [
            {"id": "echo", "type": "output", "value": ["echo", "hi {server}"]},
            {"id": "bad", "type": "shell", "value": ["false"]},
        ]})
        server.Handler.log_message = lambda *a: None
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def call(self, path, method="GET", token=None):
        token = server.Handler.token if token is None else token
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.httpd.server_port}{path}", method=method,
            headers={"Authorization": f"Bearer {token}"})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.read()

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

    def test_keep_alive(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.httpd.server_port)
        auth = {"Authorization": f"Bearer {server.Handler.token}"}
        conn.request("GET", "/api/config", headers=auth)
        conn.getresponse().read()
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

    def test_token_mode(self):
        mode = (server.STATE_DIR / "token").stat().st_mode & 0o777
        self.assertEqual(mode, 0o600)


if __name__ == "__main__":
    unittest.main()
