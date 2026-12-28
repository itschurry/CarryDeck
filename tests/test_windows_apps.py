"""Windows 설치 경로와 앱 목록을 모의해 실제 PC에서는 앱을 열지 않습니다."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import server
import windows_actions


class WindowsAppsTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        env = {key: str(self.root / key) for key in
               ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA", "APPDATA", "ProgramData")}
        self.enterContext(patch.dict(os.environ, env))
        self.enterContext(patch.object(server, "WINDOWS", True))
        self.enterContext(patch.object(windows_actions, "_store_cache", (0, {})))
        self.start = self.enterContext(patch("windows_actions.os.startfile", create=True))
        self.query = self.enterContext(patch("windows_actions.subprocess.run"))
        self.query.return_value.stdout = b""
        self.browser = self.enterContext(patch("windows_actions.default_browser", return_value=None))

    def create_file(self, relative):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
        return str(path)

    def test_shipped_buttons(self):
        cfg = server.load_config(server.ROOT / "config.windows.json")
        buttons = {b["id"]: (b["type"], b["value"]) for b in cfg["buttons"]}
        for name in ("Claude", "Gemini", "ChatGPT"):
            self.assertEqual(buttons[name.lower()], ("app", name))
        self.assertEqual(buttons["youtube"][0], "url")

    def test_legacy_config_only_upgrades_original_targets(self):
        old = {"buttons": [
            {"id": "claude", "type": "url", "value": "https://claude.ai/", "label": "업무", "confirm": True},
            {"id": "claude-2", "type": "url", "value": "https://claude.ai/"},
            {"id": "chatgpt", "type": "url", "value": "https://chatgpt.com/c/123"},
        ], "profiles": {"회사": [
            {"id": "gemini", "type": "url", "value": "https://gemini.google.com/", "folder": "AI"},
        ]}}
        path = self.root / "config.json"
        path.write_text(json.dumps(old))
        cfg = server.load_config(path)
        self.assertEqual(cfg["buttons"][0], dict(old["buttons"][0], type="app", value="Claude"))
        self.assertEqual(cfg["buttons"][1:], old["buttons"][1:])
        self.assertEqual(cfg["profiles"]["회사"][0],
                         dict(old["profiles"]["회사"][0], type="app", value="Gemini"))
        self.assertEqual(json.loads(path.read_bytes()), old)
        with patch.object(server, "WINDOWS", False):
            self.assertEqual(server.load_config(path), old)

    def test_local_exe_first(self):
        exe = self.create_file("LOCALAPPDATA/Claude/Claude.exe")
        windows_actions.execute("app", "Claude")
        self.start.assert_called_once_with(exe)
        self.query.assert_not_called()

    def test_store_before_web_app_and_cached(self):
        self.create_file("APPDATA/Microsoft/Windows/Start Menu/Programs/Chrome Apps/ChatGPT.lnk")
        self.query.return_value.stdout = b"ChatGPT|OpenAI.ChatGPT_abc123!App\r\nChatGPT|bad!id /switch\r\n"
        cfg = server.parse_config('{"buttons":[{"id":"chatgpt","type":"url","value":"https://chatgpt.com/"}]}')
        for _ in range(2):
            server.execute(cfg["buttons"][0], cfg)
        self.start.assert_called_with(str(self.root / "SystemRoot/explorer.exe"),
                                      arguments=r"shell:AppsFolder\OpenAI.ChatGPT_abc123!App")
        self.assertEqual(self.start.call_count, 2)
        self.query.assert_called_once()
        self.browser.assert_not_called()

    def test_installed_web_app_when_powershell_blocked(self):
        self.query.side_effect = PermissionError()
        link = self.create_file("APPDATA/Microsoft/Windows/Start Menu/Programs/Chrome Apps/Google Gemini.lnk")
        windows_actions.execute("app", "Gemini")
        self.start.assert_called_once_with(link)
        self.browser.assert_not_called()

    def test_separate_window_only_when_app_missing(self):
        self.create_file("ProgramData/Microsoft/Windows/Start Menu/Programs/Claude Code.lnk")
        edge = self.create_file("ProgramFiles(x86)/Microsoft/Edge/Application/msedge.exe")
        windows_actions.execute("app", "Claude")
        self.start.assert_called_once_with(edge, arguments="--app=https://claude.ai/")
        chrome = self.create_file("ProgramFiles/Google/Chrome/Application/chrome.exe")
        self.browser.return_value = chrome
        windows_actions.execute("app", "Gemini")
        self.start.assert_called_with(chrome, arguments="--app=https://gemini.google.com/")

    def test_no_app_or_browser(self):
        with self.assertRaisesRegex(server.DeckError, "ChatGPT"):
            server.execute({"type": "app", "value": "ChatGPT"}, {})
        self.start.assert_not_called()

    def test_explicit_website_and_executable_unchanged(self):
        for kind, target in (("url", "https://chatgpt.com/"), ("app", r"C:\Apps\Claude.exe")):
            windows_actions.execute(kind, target)
            self.start.assert_called_with(target)
        self.query.assert_not_called()
