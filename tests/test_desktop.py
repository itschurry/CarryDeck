"""Run the actual GUI event loop with a private test server and a disposable token."""
import http.client
import importlib.util
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
DRIVER = """
import sys
import desktop
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QLabel, QPushButton, QStyleOptionComboBox, QSystemTrayIcon

mode = sys.argv[1]
desktop.server.warm_up = lambda cfg: None
original = desktop.server.create_server
desktop.server.create_server = lambda cfg: original(cfg, "127.0.0.1", 0)
desktop.addresses = lambda: {"127.0.0.1": "test"}
QSystemTrayIcon.isSystemTrayAvailable = staticmethod(lambda: mode != "unavailable")
show = desktop.DeckWindow.show

def opened(window):
    QTimer.singleShot(8000, lambda: desktop.QApplication.exit(2))
    show(window)
    assert desktop.QApplication.applicationName() == window.windowTitle() == "CarryDeck"
    assert window.findChild(QLabel, "version").text() == desktop.app_version()
    assert window.tray.toolTip() == "CarryDeck"
    assert window.show_action.text() == "CarryDeck 열기"
    assert not window.qr.pixmap().isNull()
    assert window.url.endswith('#token=' + window.httpd.RequestHandlerClass.token)
    if mode == "default":
        desktop.addresses = lambda: {}
        window.refresh()
        assert window.status.property("waiting") and not window.copy.isEnabled()
        name = "Thunderbolt Bridge " * 4
        desktop.addresses = lambda: {"192.168.100.100": name}
        window.refresh()
        option = QStyleOptionComboBox()
        window.network.initStyleOption(option)
        assert option.currentText.startswith(f"192.168.100.100:{window.httpd.server_port}")
        assert option.currentText.endswith("…") and window.network.toolTip().endswith(name)
        assert not window.status.property("waiting") and window.copy.isEnabled()
    print(window.httpd.server_port, flush=True)
    QTimer.singleShot(50, lambda: exercise(window))

def exercise(window):
    sys.stdin.readline()
    assert window.background.isEnabled() == (mode != "unavailable")
    assert window.background.isChecked() == (mode in ("restore", "disable"))
    if mode in ("enable", "disable"):
        window.background.click()
    if mode == "restore":
        window.findChild(QPushButton, "quit").click()
        return
    window.close()
    if mode == "enable":
        QTimer.singleShot(150, lambda: hidden(window))

def hidden(window):
    assert not window.isVisible() and window.tray.isVisible()
    assert not window.timer.isActive()
    print("hidden", flush=True)
    sys.stdin.readline()
    window.show_action.trigger()
    assert window.isVisible() and window.timer.isActive()
    window.close()
    QTimer.singleShot(50, window.quit_action.trigger)

desktop.DeckWindow.show = opened
sys.exit(desktop.main())
"""


@unittest.skipUnless(importlib.util.find_spec("PySide6"), "requires desktop dependencies")
class DesktopTest(unittest.TestCase):
    def test_window_owns_server(self):
        with tempfile.TemporaryDirectory() as state:
            self.exercise(state, "default")

    def test_tray_lifecycle_and_persistence(self):
        with tempfile.TemporaryDirectory() as state:
            for mode in ("enable", "unavailable", "restore", "disable", "default"):
                with self.subTest(mode=mode):
                    self.exercise(state, mode)

    def exercise(self, state, mode):
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", CARRYDECK_STATE=state)
        with subprocess.Popen([sys.executable, "-c", DRIVER, mode], cwd=ROOT, env=env,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as proc:
            try:
                port = int(proc.stdout.readline())
                token = (Path(state) / "token").read_text()

                def check(conn):
                    conn.request("GET", "/api/config", headers={"Authorization": "Bearer " + token})
                    response = conn.getresponse()
                    response.read()
                    self.assertEqual(response.status, 200)

                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
                check(conn)
                active = conn.sock
                self.assertIsNotNone(active)
                proc.stdin.write("close\n")
                proc.stdin.flush()
                if mode == "enable":
                    self.assertEqual(proc.stdout.readline().strip(), "hidden")
                    check(conn)
                    self.assertIs(conn.sock, active)
                    extra = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
                    check(extra)
                    extra.close()
                    proc.stdin.write("restore\n")
                    proc.stdin.flush()
                proc.wait(timeout=10)
                self.assertEqual(proc.returncode, 0)
                self.assertEqual(active.recv(1), b"")
                conn.close()
                with self.assertRaises(OSError):
                    socket.create_connection(("127.0.0.1", port), timeout=1)
            finally:
                if proc.poll() is None:
                    proc.kill()
