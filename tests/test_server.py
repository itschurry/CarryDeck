"""맥 기능은 실행하지 않고 설정, 인증, 버튼 처리만 확인합니다."""
import json
import os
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
        self.assertEqual(len(cfg["buttons"]), 12)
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

    def test_static(self):
        self.assertEqual(self.call("/")[0], 200)
        for p in ("/config.json", "/../server.py", "/token"):
            self.assertEqual(self.call(p)[0], 404)

    def test_token_mode(self):
        mode = (server.STATE_DIR / "token").stat().st_mode & 0o777
        self.assertEqual(mode, 0o600)


if __name__ == "__main__":
    unittest.main()
