"""저장 전 한 버튼만 확인하고 실행하는 대화상자."""
import json
import threading
import time

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout

import server
from .config_utils import ACTION_BADGE


class TestDialog(QDialog):
    finished_run = Signal(str, str)

    def __init__(self, button, cfg, parent=None):
        super().__init__(parent)
        self.button = button
        self.cfg = cfg
        self.running = False
        self.setWindowTitle("버튼 테스트")
        self.resize(490, 300)
        layout = QVBoxLayout(self)
        self.status = QLabel()
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        self.status.setText(f"{button['label']} · {ACTION_BADGE[button['type']]} 동작을 실제로 실행합니다."
                            + (" 3초 안에 대상 창으로 전환하세요." if button["type"] == "key" else ""))
        layout.addWidget(self.status)
        value = button["value"]
        if isinstance(value, list):
            value = [v.replace("{server}", str(cfg.get("server", ""))) for v in value]
            value = json.dumps(value, ensure_ascii=False, indent=2)
        self.detail = QPlainTextEdit(value)
        self.detail.setReadOnly(True)
        layout.addWidget(self.detail)
        row = QHBoxLayout()
        row.addStretch()
        self.cancel = QPushButton("취소")
        self.cancel.setDefault(True)
        self.cancel.clicked.connect(self.reject)
        self.start = QPushButton("실행")
        self.start.setAutoDefault(False)
        self.start.clicked.connect(self._run)
        row.addWidget(self.cancel)
        row.addWidget(self.start)
        layout.addLayout(row)
        self.finished_run.connect(self._done)

    def _run(self):
        self.running = True
        self.start.setEnabled(False)
        self.cancel.setEnabled(False)
        self.status.setText("3초 뒤 단축키가 전송됩니다. 대상 창으로 전환하세요."
                            if self.button["type"] == "key" else "실행 중…")
        threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self):
        try:
            if self.button["type"] == "key":
                time.sleep(3)
            output = server.execute(self.button, self.cfg)
            self.finished_run.emit("실행 완료", output or "동작을 실행했습니다.")
        except Exception as exc:
            self.finished_run.emit("실행 실패", str(exc))

    def _done(self, status, text):
        self.running = False
        self.status.setText(status)
        self.detail.setPlainText(text)
        self.cancel.setText("닫기")
        self.cancel.setEnabled(True)
        self.start.hide()

    def reject(self):
        if not self.running:
            super().reject()
