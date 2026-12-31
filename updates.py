"""CarryDeck 데스크톱 앱에서 공개 GitHub 릴리스를 확인합니다."""
import json

from PySide6.QtCore import QTimer, QUrl, Signal, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QDialog, QHBoxLayout, QLabel, QLayout, QPushButton, QVBoxLayout,
)

from app_version import RELEASE

API_URL = "https://api.github.com/repos/itschurry/CarryDeck/releases/latest"
RELEASES = "https://github.com/itschurry/CarryDeck/releases"
FIRST_CHECK = 10_000
INTERVAL = 30 * 60_000


def release_version(data):
    """설치 파일이 올라오는 정식 릴리스만 사용합니다."""
    release = json.loads(data)
    if not isinstance(release, dict) or release.get("draft") or release.get("prerelease"):
        raise ValueError
    tag = release.get("tag_name")
    if not isinstance(tag, str) or not tag.startswith("v") or not RELEASE.fullmatch(tag[1:]):
        raise ValueError
    return tag[1:]


def is_newer(latest, current):
    def parts(version):
        return tuple(map(int, version.split("+", 1)[0].split(".")))

    return parts(latest) > parts(current)


class UpdateDialog(QDialog):
    available = Signal(str)

    def __init__(self, settings, parent):
        super().__init__(parent)
        self.settings = settings
        self.current = QApplication.applicationVersion()
        self.setWindowTitle("CarryDeck 업데이트")
        self.setStyleSheet("QDialog { background: #f3efe8; }")
        layout = QVBoxLayout(self)
        layout.setSizeConstraint(QLayout.SetFixedSize)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(12)
        self.heading = QLabel()
        self.heading.setObjectName("title")
        layout.addWidget(self.heading)
        self.versions = QLabel()
        layout.addWidget(self.versions)
        self.details = QLabel()
        self.details.setObjectName("help")
        self.details.setTextFormat(Qt.TextFormat.PlainText)
        self.details.setWordWrap(True)
        self.details.setMinimumWidth(352)
        self.details.ensurePolished()
        self.details.setMinimumHeight(2 * self.details.fontMetrics().lineSpacing())
        layout.addWidget(self.details)
        self.auto = QCheckBox("시작할 때와 30분마다 자동 확인")
        self.auto.setChecked(settings.value("autoCheckUpdates", True, type=bool))
        self.auto.toggled.connect(self.set_auto)
        layout.addWidget(self.auto)
        actions = QHBoxLayout()
        self.retry = QPushButton("다시 확인")
        self.retry.clicked.connect(self.check)
        self.page = QPushButton("릴리스 보기")
        self.page.clicked.connect(self.open_release)
        close = QPushButton("닫기")
        close.clicked.connect(self.accept)
        actions.addWidget(self.retry)
        actions.addWidget(self.page)
        actions.addStretch()
        actions.addWidget(close)
        layout.addLayout(actions)

        self.url = RELEASES
        self.network = QNetworkAccessManager(self)
        self.reply = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.check)
        if self.auto.isChecked():
            self.timer.start(FIRST_CHECK)

    def set_auto(self, enabled):
        self.settings.setValue("autoCheckUpdates", enabled)
        self.settings.sync()
        if enabled:
            self.timer.start(INTERVAL)
        else:
            self.timer.stop()

    def show_check(self):
        self.check()
        self.open()

    def check(self):
        if self.reply is not None:
            return
        self.timer.stop()
        self.heading.setText("업데이트 확인 중…")
        self.versions.setText(f"현재 버전  {self.current}")
        self.details.setText("GitHub에서 최신 배포 정보를 확인하고 있습니다.")
        self.retry.setEnabled(False)
        self.page.setEnabled(False)
        request = QNetworkRequest(QUrl(API_URL))
        request.setRawHeader(b"Accept", b"application/vnd.github+json")
        request.setRawHeader(b"User-Agent", b"CarryDeck")
        request.setTransferTimeout(10_000)
        self.reply = self.network.get(request)
        self.reply.finished.connect(self.finished_check)

    def finished_check(self):
        reply, self.reply = self.reply, None
        reply.deleteLater()
        self.retry.setEnabled(True)
        self.page.setEnabled(True)
        self.page.setText("릴리스 보기")
        self.url = RELEASES
        if self.auto.isChecked():
            self.timer.start(INTERVAL)
        code = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
        self.heading.setText("업데이트를 확인하지 못했습니다")
        if code in (403, 429):
            self.details.setText("GitHub에서 요청을 제한했습니다. 잠시 후 다시 확인하세요.")
            return
        if code != 200 or reply.error() != QNetworkReply.NetworkError.NoError:
            self.details.setText("인터넷 연결과 GitHub 접속을 확인하거나 릴리스 목록을 열어 보세요.")
            return
        try:
            latest = release_version(bytes(reply.readAll()))
            newer = is_newer(latest, self.current)
        except ValueError:
            self.details.setText("배포 버전을 읽을 수 없습니다. 릴리스 목록을 확인하세요.")
            return
        self.url = f"{RELEASES}/tag/v{latest}"
        self.versions.setText(f"현재 버전  {self.current}     ·     최신 배포  {latest}")
        if newer:
            self.heading.setText("새 버전이 있습니다")
            self.details.setText("설치 파일을 받은 뒤 CarryDeck을 종료하고 새 버전을 설치하세요. 기존 버튼과 연결 설정은 유지됩니다.")
            self.page.setText("다운로드 페이지 열기")
        else:
            self.heading.setText("최신 버전을 사용 중입니다" if latest == self.current else "새로 나온 버전이 없습니다")
            self.details.setText("릴리스 페이지에서 변경 내용을 볼 수 있습니다.")
        self.available.emit(latest if newer else "")

    def open_release(self):
        if not QDesktopServices.openUrl(QUrl(self.url)):
            self.details.setText(f"브라우저에서 다음 주소를 여세요.\n{self.url}")
            self.details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
