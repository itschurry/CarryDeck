"""CarryDeck 창과 같은 프로세스에서만 HTTP 서버를 실행합니다."""
import errno
import hashlib
import io
import os
import shutil
import sys
import threading

import segno
from PySide6.QtCore import QSettings, Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QDesktopServices, QIcon, QPixmap
from PySide6.QtNetwork import QLocalServer, QLocalSocket, QNetworkInterface
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QHBoxLayout, QLabel, QMenu, QMessageBox,
    QPushButton, QSystemTrayIcon, QVBoxLayout, QWidget,
)

import editor
import server
from app_version import app_version
from editor.style import COMBO_STYLE, ElidedComboBox
from updates import UpdateDialog

CONFIG = server.STATE_DIR / "config.json"
ICON = server.ROOT / "web/icon.png"
STYLE = COMBO_STYLE + """
QWidget#window { background: #f3efe8; }
QLabel, QPushButton, QComboBox, QCheckBox { color: #262421; font-size: 14px; }
QCheckBox { spacing: 7px; font-weight: 600; }
QCheckBox:disabled { color: #807970; }
QLabel#logo { font-size: 21px; font-weight: 900; letter-spacing: 0px; }
QLabel#version { color: #706a62; font-size: 13px; }
QLabel#status { color: #246241; background: #dcebdc; border-radius: 13px;
                font-size: 13px; font-weight: 600; padding: 5px 12px; }
QLabel#status[waiting="true"] { color: #745118; background: #f8e6c3; }
QLabel#title { font-size: 23px; font-weight: 700; }
QLabel#help, QLabel#note { color: #615c55; }
QLabel#note { font-size: 13px; }
QLabel#qr { background: #ffffff; border: 1px solid #ded8ce; border-radius: 16px; }
QComboBox, QPushButton { background: #fffcf7; border: 1px solid #d0c9bf;
                         border-radius: 8px; padding: 8px 12px; font-weight: 600; }
QComboBox { font-size: 13px; }
QComboBox:hover, QPushButton:hover { background: #e8e2d8; }
QPushButton:pressed { background: #dcd4c9; }
QPushButton:disabled, QComboBox:disabled { color: #807970; background: #eee9e1; }
QPushButton#copy { background: #292724; color: white; border-color: #292724; }
QPushButton#copy:hover { background: #46423d; }
QPushButton#copy:pressed, QPushButton#copy:disabled { background: #716b62; }
QPushButton#settings { border: 0; background: transparent; color: #645e55; padding-left: 0; }
QPushButton#settings:hover { color: #bf5000; }
QPushButton#update { background: transparent; border: 0; color: #645e55; }
QPushButton#update:hover { color: #bf5000; }
QPushButton#update[available="true"] { background: #ffe6cb; color: #9b4000; font-weight: 700; }
QLabel#rule { background: #dcd6ce; }
"""


def addresses():
    options = {}
    for interface in QNetworkInterface.allInterfaces():
        if not interface.flags() & QNetworkInterface.InterfaceFlag.IsUp:
            continue
        for entry in interface.addressEntries():
            ip = entry.ip().toString()
            if ip.startswith("127.") or not server.is_allowed(ip):
                continue
            name = interface.humanReadableName()
            if ip.startswith("100."):
                name = "Tailscale"
            elif interface.type() == QNetworkInterface.InterfaceType.Wifi:
                name = "Wi-Fi"
            options[ip] = name
    return dict(sorted(options.items(), key=lambda item: (
        item[1] == "Tailscale", item[1] != "Wi-Fi", item[0])))


def qr_pixmap(url):
    qr = segno.make_qr(url, error="m")
    buffer = io.BytesIO()
    # 정수 배율과 4칸의 흰색 여백을 유지합니다.
    scale = 204 // qr.symbol_size()[0]
    qr.save(buffer, kind="png", scale=scale, dark="#211f1c")
    pixmap = QPixmap()
    pixmap.loadFromData(buffer.getvalue())
    return pixmap


def label(text, name):
    widget = QLabel(text)
    widget.setObjectName(name)
    return widget


def button(text, name, action):
    widget = QPushButton(text)
    widget.setObjectName(name)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    widget.clicked.connect(action)
    return widget


class DeckWindow(QWidget):
    def __init__(self, httpd):
        super().__init__()
        self.httpd = httpd
        self.options = None
        self.setObjectName("window")
        self.setWindowTitle("CarryDeck")
        self.setStyleSheet(STYLE)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 16)
        layout.setSpacing(18)
        header = QHBoxLayout()
        mark = QLabel()
        mark.setPixmap(QIcon(str(ICON)).pixmap(34, 34))
        header.addWidget(mark)
        header.addSpacing(3)
        header.addWidget(label("CarryDeck", "logo"))
        header.addWidget(label(QApplication.applicationVersion(), "version"))
        header.addStretch()
        self.status = label("", "status")
        header.addWidget(self.status, alignment=Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(header)

        body = QHBoxLayout()
        body.setSpacing(24)
        self.qr = label("", "qr")
        self.qr.setFixedSize(216, 216)
        self.qr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        body.addWidget(self.qr)
        details = QVBoxLayout()
        details.setSpacing(10)
        details.addStretch()
        details.addWidget(label("기기 연결", "title"))
        self.help = label("", "help")
        details.addWidget(self.help)
        details.addSpacing(5)
        self.network = ElidedComboBox()
        self.network.setFixedWidth(292)
        self.network.setPlaceholderText("사용 가능한 네트워크 없음")
        self.network.currentIndexChanged.connect(self.update_link)
        details.addWidget(self.network)
        self.copy = button("링크 복사", "copy", self.copy_link)
        self.copy.setToolTip("접속 권한이 포함된 링크입니다. 다른 사람과 공유하지 마세요.")
        details.addWidget(self.copy)
        details.addStretch()
        body.addLayout(details)
        layout.addLayout(body)
        rule = label("", "rule")
        rule.setFixedHeight(1)
        layout.addWidget(rule)
        self.settings = QSettings(str(server.STATE_DIR / "desktop.ini"), QSettings.Format.IniFormat)
        self.updates = UpdateDialog(self.settings, self)
        self.updates.available.connect(self.show_version)
        self.tray = QSystemTrayIcon(QIcon(str(ICON)), self)
        self.tray.setToolTip("CarryDeck")
        self.menu = QMenu()
        self.show_action = self.menu.addAction("CarryDeck 열기")
        self.show_action.triggered.connect(self.restore_window)
        self.update_action = self.menu.addAction("업데이트 확인")
        self.update_action.triggered.connect(self.open_updates)
        self.menu.addSeparator()
        self.quit_action = self.menu.addAction("종료")
        self.quit_action.setMenuRole(QAction.MenuRole.NoRole)
        self.quit_action.triggered.connect(QApplication.quit)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self.tray_activated)
        self.background = QCheckBox("백그라운드 실행")
        area = "메뉴 막대" if sys.platform == "darwin" else "작업 표시줄 알림 영역"
        self.background.setToolTip(f"{area}의 CarryDeck 아이콘에서 창을 다시 열거나 앱을 종료할 수 있습니다.")
        self.background.setCursor(Qt.CursorShape.PointingHandCursor)
        self.note = label("", "note")
        preference = QVBoxLayout()
        preference.setSpacing(5)
        preference.addWidget(self.background)
        preference.addWidget(self.note)
        layout.addLayout(preference)
        available = QSystemTrayIcon.isSystemTrayAvailable()
        self.background.setEnabled(available)
        self.background.setChecked(available and self.settings.value("background", False, type=bool))
        self.set_background(self.background.isChecked())
        self.background.toggled.connect(self.save_background)
        footer = QHBoxLayout()
        footer.addWidget(button("버튼 설정", "settings", self.open_config))
        self.update_button = button("업데이트 확인", "update", self.open_updates)
        footer.addWidget(self.update_button)
        footer.addStretch()
        footer.addWidget(button("종료", "quit", QApplication.quit))
        layout.addLayout(footer)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.setInterval(4000)
        self.refresh()
        self.setFixedSize(self.sizeHint())

    def open_updates(self):
        self.restore_window()
        self.updates.show_check()

    def show_version(self, latest):
        text = f"새 버전 {latest} 보기" if latest else "업데이트 확인"
        self.update_action.setText(text)
        self.update_button.setText(text)
        self.update_button.setProperty("available", bool(latest))
        self.update_button.style().unpolish(self.update_button)
        self.update_button.style().polish(self.update_button)

    def save_background(self, enabled):
        self.settings.setValue("background", enabled)
        self.settings.sync()
        self.set_background(enabled)
        if self.settings.status() != QSettings.Status.NoError:
            QMessageBox.warning(self, "설정 저장 실패", "이번 실행에만 설정이 적용됩니다.")

    def set_background(self, enabled):
        # 창 닫기는 Qt의 기본 숨김 동작을 따르고, 명시적인 종료는 항상 허용합니다.
        self.tray.setVisible(enabled)
        QApplication.setQuitOnLastWindowClosed(not enabled)
        if not self.background.isEnabled():
            self.note.setText("이 환경에서는 백그라운드 실행을 사용할 수 없습니다.")
        elif enabled:
            self.note.setText("창을 닫아도 연결이 유지됩니다.")
        else:
            self.note.setText("창을 닫으면 연결이 끊어집니다.")

    def restore_window(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def tray_activated(self, reason):
        if sys.platform == "win32" and reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.restore_window()

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def showEvent(self, event):
        self.refresh()
        self.timer.start()
        super().showEvent(event)

    def open_config(self):
        dialog = editor.ButtonEditorDialog(CONFIG, self)
        dialog.exec()
        dialog.deleteLater()

    def refresh(self):
        options = addresses()
        if self.options == options:
            return
        previous = self.network.currentData()
        self.options = options
        self.network.blockSignals(True)
        self.network.clear()
        for ip, name in options.items():
            self.network.addItem(f"{ip}:{self.httpd.server_port}  ·  {name}", ip)
        if options:
            self.network.setCurrentIndex(self.network.findData(previous) if previous in options else 0)
        self.network.blockSignals(False)
        self.network.setEnabled(bool(options))
        self.copy.setEnabled(bool(options))
        self.update_link()

    def update_link(self):
        ip = self.network.currentData()
        self.network.setToolTip(self.network.currentText())
        self.status.setProperty("waiting", not ip)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        if not ip:
            self.status.setText("네트워크 대기 중")
            self.help.setText("컴퓨터를 Wi-Fi 또는 유선 네트워크에\n연결하면 QR 코드가 나타납니다.")
            self.qr.setText("연결할 네트워크가 없습니다")
            self.url = ""
            return
        self.status.setText("●  서버 실행 중")
        if self.options[ip] == "Tailscale":
            self.help.setText("두 기기에서 Tailscale을 켠 뒤\nQR 코드를 스캔하세요.")
        else:
            self.help.setText("같은 네트워크에 연결된 휴대폰이나\n태블릿으로 QR 코드를 스캔하세요.")
        self.url = f"http://{ip}:{self.httpd.server_port}/#token={self.httpd.RequestHandlerClass.token}"
        self.qr.setPixmap(qr_pixmap(self.url))
        self.copy.setText("링크 복사")

    def copy_link(self):
        QApplication.clipboard().setText(self.url)
        self.copy.setText("복사 완료")
        QTimer.singleShot(1800, lambda: self.copy.setText("링크 복사"))


def windows_instance(app):
    # 시작 메뉴나 바로 가기를 다시 눌렀을 때 숨겨진 창을 불러옵니다.
    profile = hashlib.sha256(str(server.STATE_DIR).encode()).hexdigest()[:16]
    name = f"com.itschurry.carrydeck.desktop.{profile}"
    client = QLocalSocket()
    client.connectToServer(name)
    if client.waitForConnected(300):
        client.disconnectFromServer()
        return None
    listener = QLocalServer(app)
    listener.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    if not listener.listen(name):
        # 트레이 메뉴는 로컬 소켓 없이도 작동합니다.
        print(listener.errorString(), file=sys.stderr)
    return listener


def main():
    app = QApplication(sys.argv)
    # 밝은 화면만 제공하므로 시스템 다크 모드의 색이 팝업과 체크박스에 섞이지 않게 합니다.
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    app.setApplicationName("CarryDeck")
    app.setApplicationVersion(app_version())
    # macOS는 번들 아이콘을 표준 크기로 표시합니다. 여기서 지정하면 독 아이콘만 커집니다.
    if sys.platform != "darwin":
        app.setWindowIcon(QIcon(str(ICON)))
    if sys.platform == "win32":
        listener = windows_instance(app)
        if listener is None:
            return 0
    if sys.platform == "darwin":
        os.environ["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", "")
    try:
        server.prepare_state_dir()
        if sys.stderr is None:
            sys.stderr = (server.STATE_DIR / "desktop.log").open("a", encoding="utf-8")
        if not CONFIG.exists():
            shutil.copyfile(server.DEFAULT_CONFIG, CONFIG)
        httpd = server.create_server(CONFIG)
    except (server.DeckError, OSError) as exc:
        message = str(exc)
        if isinstance(exc, OSError) and exc.errno in (errno.EADDRINUSE, 10048, 10013):
            message = f"{server.DEFAULT_PORT} 포트를 사용할 수 없습니다. 이미 실행 중인 CarryDeck 창이나 이전 서버를 확인하세요."
        QMessageBox.critical(None, "CarryDeck을 열 수 없습니다", f"{message}\n\n설정 파일  {CONFIG}")
        return 1
    with httpd:
        window = DeckWindow(httpd)
        if sys.platform == "win32":
            def reopen():
                listener.nextPendingConnection().deleteLater()
                window.restore_window()
            listener.newConnection.connect(reopen)
        elif sys.platform == "darwin":
            def activated(state):
                if state == Qt.ApplicationState.ApplicationActive and not window.isVisible():
                    window.restore_window()
            app.applicationStateChanged.connect(activated)
        worker = threading.Thread(target=httpd.serve_forever, args=(0.1,), daemon=True)
        worker.start()
        try:
            server.warm_up(CONFIG)
            window.show()
            return app.exec()
        finally:
            httpd.shutdown()
            worker.join()


if __name__ == "__main__":
    sys.exit(main())
