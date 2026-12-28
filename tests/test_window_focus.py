import subprocess
import sys
import unittest
from unittest.mock import patch

import server
import window_focus as focus


class FocusExecutionTest(unittest.TestCase):
    @patch.object(server, "WINDOWS", True)
    @patch.object(server.windows_actions, "execute")
    @patch.object(focus, "activate")
    def test_only_opted_in_buttons_and_only_launch_if_missing(self, activate, launch):
        button = dict(type="app", value="explorer.exe")
        server.execute(button, {})
        server.execute(dict(type="system", value="mute", focusExisting=True), {})
        activate.assert_not_called()
        self.assertEqual(launch.call_count, 2)
        launch.reset_mock()
        button.update(focusExisting=True)
        activate.return_value = True
        server.execute(button, {})
        launch.assert_not_called()
        activate.side_effect = OSError("blocked")
        with self.assertRaisesRegex(server.DeckError, "blocked"):
            server.execute(button, {})
        launch.assert_not_called()
        activate.side_effect = None
        activate.return_value = False
        server.execute(button, {})
        launch.assert_called_once_with("app", "explorer.exe")

    @patch.object(server, "WINDOWS", True)
    @patch.object(server.windows_actions, "default_browser", return_value="msedge.exe")
    @patch.object(focus, "activate", return_value=True)
    def test_browser_and_url(self, activate, browser):
        server.execute(dict(type="system", value="browser", focusExisting=True), {})
        activate.assert_called_once_with("msedge.exe", False, "", True)
        server.execute(dict(type="url", value="https://example.org", focusExisting=True, tabTitle="회사"), {})
        activate.assert_called_with("https://example.org", True, "회사", True)

    def test_private_fields_and_validation(self):
        button = dict(type="url", id="web", value="https://example.org", focusExisting=True, tabTitle="회사")
        cfg = dict(buttons=[button])
        public = server.public_config(server.validate_config(cfg))
        self.assertNotIn("tabTitle", public["buttons"][0])
        self.assertNotIn("focusExisting", public["buttons"][0])
        for invalid in (dict(focusExisting="false"), dict(tabTitle=5)):
            with self.assertRaises(server.DeckError):
                server.validate_config(dict(buttons=[dict(button, **invalid)]))


class WindowsFocusTest(unittest.TestCase):
    def test_explorer_only_matches_folder_windows(self):
        exe = r"C:\Windows\EXPLORER.EXE"
        for cls in ("Progman", "Shell_TrayWnd", "WorkerW"):
            self.assertFalse(focus._matches_app("explorer.exe", exe, cls))
        self.assertTrue(focus._matches_app("explorer", exe, "CabinetWClass"))

    @patch.object(focus, "_windows", return_value=[
        (11, r"D:\CarryShell.exe", "", "Shell"),
        (12, r"C:\Apps\CarryShell.exe", "", "Shell"),
    ])
    @patch.object(focus, "_foreground")
    def test_paths_and_shortcuts(self, foreground, windows):
        self.assertTrue(focus._matches_app("CarryShell", r"C:\Apps\carryshell-desktop.exe", ""))
        self.assertFalse(focus.activate(r"C:\Elsewhere\CarryShell.exe", False, "", True))
        with patch.object(focus, "_powershell", return_value=r"c:\apps\carryshell.exe"):
            self.assertTrue(focus.activate("CarryShell.lnk", False, "", True))
        foreground.assert_called_once_with(12)

    @patch.object(focus, "_foreground")
    @patch.object(focus, "_powershell")
    def test_youtube_active_inactive_and_specific_link(self, search, foreground):
        windows = [(4, "editor.exe", "", "YouTube"),
                   (5, "chrome.exe", "", "YouTube Studio - Google Chrome"),
                   (6, "msedge.exe", "", "(1) 영상 - YouTube - Microsoft Edge")]
        with patch.object(focus, "_windows", return_value=windows):
            home = "https://www.youtube.com/"
            self.assertTrue(focus.activate(home, True, "", True))
            foreground.assert_called_once_with(6)
            self.assertFalse(focus.activate(home + "watch?v=2", True, "", True))
            search.assert_not_called()
            windows.pop()
            search.return_value = "5"
            self.assertTrue(focus.activate(home, True, "", True))
            search.assert_called_once_with(focus._SELECT_TAB, dict(handles=[5], site="YouTube", hint=""))
            foreground.assert_called_with(5)
            search.return_value = "4"
            self.assertFalse(focus.activate(home, True, "", True))
            self.assertTrue(focus.activate(home + "watch?v=2", True, "Studio", True))
            self.assertFalse(focus.activate("file:///tmp", True, "Studio", True))

    @patch.object(focus.ctypes, "windll", create=True)
    def test_minimized_and_blocked(self, windll):
        user = windll.user32
        user.IsIconic.side_effect = [True, False]
        user.GetForegroundWindow.return_value = 99
        user.SetForegroundWindow.return_value = False
        with self.assertRaises(OSError):
            focus._foreground(7)
        self.assertEqual(user.ShowWindowAsync.call_args.args[1], 9)
        user.SetForegroundWindow.assert_called_once()


@unittest.skipUnless(sys.platform == "darwin", "requires macOS JavaScript for Automation")
class MacFocusTest(unittest.TestCase):
    def test_browser_selection_without_accessing_real_tabs(self):
        script = focus._MAC_SCRIPT.split("function run(args)")[0] + """
function run() {
  const tabs = [{url: () => 'https://youtube.com.example/'}, {url: () => 'https://youtube.com/watch?v=1'}];
  const win = {tabs: () => tabs};
  const browser = {windows: () => [win], activate: () => {}};
  if (selectTab(browser, false, 'https://www.youtube.com/watch?v=2')) return 'wrong video';
  if (selectTab(browser, false, 'https://www.youtube.com') !== 'focused' ||
      win.activeTabIndex !== 2 || win.minimized !== false) return 'chrome';
  if (selectTab(browser, true, 'https://youtube.com/watch?v=1') !== 'focused' ||
      win.currentTab !== tabs[1] || win.miniaturized !== false) return 'safari';
  return 'ok';
}
"""
        result = subprocess.check_output(["/usr/bin/osascript", "-l", "JavaScript", "-e", script], timeout=10)
        self.assertEqual(result.strip(), b"ok")
