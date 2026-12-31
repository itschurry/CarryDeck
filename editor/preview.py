import hashlib
import json

from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

import server
from .config_utils import BUILTIN_IDS, COLOR_HEX


def _load_icons():
    """웹 리모컨과 같은 SVG 원본을 사용합니다."""
    page = (server.ROOT / "web/index.html").read_text(encoding="utf-8")
    data = page.partition('<script id="deck-icons" type="application/json">')[2]
    return json.loads(data.partition("</script>")[0])


ICONS = _load_icons()


def draw_icon_pixmap(name, color_hex="#262421", size=18):
    paths = ICONS.get(name, ICONS["key"]).replace("currentColor", color_hex)
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">{paths}</svg>'
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.fill(Qt.transparent)
    with QPainter(pixmap) as painter:
        QSvgRenderer(svg.encode()).render(painter)
    pixmap.setDevicePixelRatio(2)
    return pixmap


def preview_palette(b):
    """웹 버튼판(web/index.html)의 키캡 톤 규칙과 맞춘 미리보기 색상입니다."""
    icon = b.get("icon", "key")
    if b.get("confirm") or icon == "lock":
        return "#ff781e", "#9c3503", "#23211f"
    if icon in ("mute", "play", "capture"):
        return "#b2aeab", "#44403e", "#23211f"
    fg = COLOR_HEX.get(b.get("color", "gray"), "#23211f")
    return "#eee6da", "#968775", fg


def cached_official_pixmap(b, size=28):
    """디스크 캐시에 공식 앱/웹 아이콘이 있으면 미리보기용 QPixmap으로 읽어옵니다."""
    kind, value = b.get("type"), b.get("value")
    if kind not in ("app", "url") or not isinstance(value, str) or not value:
        return None
    if b.get("id") in BUILTIN_IDS:
        return None
    cache_key = hashlib.sha256(f"{kind}:{value}".encode()).hexdigest()[:24]
    cache_dir = server.STATE_DIR / "icons"
    for ext in server.ICON_TYPES:
        path = cache_dir / f"{cache_key}{ext}"
        if path.exists():
            px = QPixmap(str(path))
            if not px.isNull():
                return px.scaled(
                    size * 2, size * 2,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
    return None


class ElidedLabel(QLabel):
    """실제 표시 폭에 맞춰 끝을 줄이고 전체 문구를 툴팁에 유지합니다."""

    def __init__(self):
        super().__init__()
        self.full_text = ""
        self.setTextFormat(Qt.PlainText)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)

    def set_full_text(self, text):
        self.full_text = text
        self.setToolTip(text)
        self.setAccessibleName(text)
        self._fit()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()

    def _fit(self):
        self.setText(self.fontMetrics().elidedText(self.full_text, Qt.ElideRight, self.contentsRect().width()))


class KeycapPreview(QFrame):
    """선택한 버튼이 아이패드에서 어떤 느낌으로 보일지 보여 주는 미니 키캡입니다."""

    def __init__(self):
        super().__init__()
        self.setObjectName("keycap")
        self.setFixedSize(108, 86)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 10)
        layout.setSpacing(4)
        layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self.glyph = QLabel()
        self.glyph.setObjectName("keycapGlyph")
        self.glyph.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.text = ElidedLabel()
        self.text.setObjectName("keycapText")
        self.text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.glyph)
        layout.addWidget(self.text)

    def update_button(self, b):
        bg, shade, fg = preview_palette(b)
        self.setStyleSheet(
            f"QFrame#keycap {{ background: {bg}; border: 1px solid {shade}; "
            f"border-bottom: 4px solid {shade}; border-radius: 12px; }}"
        )
        official = cached_official_pixmap(b, 28)
        if official is not None:
            official.setDevicePixelRatio(2)
            self.glyph.setPixmap(official)
        else:
            self.glyph.setPixmap(draw_icon_pixmap(b.get("icon", "key"), fg, 28))
        label = b.get("label", b.get("id", "")).strip() or "(이름 없음)"
        self.text.setStyleSheet(f"QLabel#keycapText {{ color: {fg}; font-size: 12px; font-weight: 700; border: 0; background: transparent; }}")
        self.text.set_full_text(label)


def deck_rows(buttons, columns, folder=""):
    """리모컨과 같은 순서로 폴더, 강제 줄바꿈, 3열의 마지막 4개를 배치합니다."""
    groups = []
    seen = set()
    for b in buttons:
        name = b.get("folder", "")
        if folder and folder != name:
            continue
        if name and not folder:
            if name in seen:
                continue
            seen.add(name)
            b = {"label": name, "openFolder": name, "newRow": b.get("newRow"),
                 "icon": "folder", "color": "amber"}
        if not groups or b.get("newRow"):
            groups.append([])
        groups[-1].append(b)
    for group in groups:
        start = 0
        while start < len(group):
            count = 2 if columns == 3 and len(group) - start == 4 else columns
            row = group[start:start + count]
            start += count
            wide = next((b for b in row if b.get("icon") == "play"), row[-1])
            spans = [2 + (columns - len(row)) * 2 if b is wide else 2 for b in row]
            if columns == 3 and len(row) == 2:
                spans = [3, 3]
            yield list(zip(row, spans))


class DeckPreview(QDialog):
    def __init__(self, buttons, columns, profile, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"전체 미리보기 · {profile}")
        self.resize(810, 540)
        self.buttons = buttons
        self.columns = columns
        self.folder = ""
        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        self.back = QPushButton("‹ 돌아가기")
        self.back.clicked.connect(lambda: self._show_folder(""))
        top.addWidget(self.back)
        self.heading = ElidedLabel()
        top.addWidget(self.heading, 1)
        self.portrait = QCheckBox("세로 화면 (최대 3열)")
        self.portrait.toggled.connect(self._rotate)
        top.addWidget(self.portrait)
        layout.addLayout(top)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        layout.addWidget(self.scroll)
        hint = QLabel("폴더만 열 수 있습니다. 버튼 동작은 실행되지 않습니다.")
        hint.setObjectName("sub")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self._draw()

    def _rotate(self, portrait):
        if portrait:
            self.landscape = self.geometry()
            screen = self.screen().availableGeometry()
            rect = self.geometry()
            rect.setWidth(430)
            rect.setHeight(min(800, screen.height() - 80))
            rect.moveCenter(self.landscape.center())
            rect.moveTop(max(screen.top() + 40, min(rect.top(), screen.bottom() - rect.height())))
            self.setGeometry(rect)
        else:
            self.setGeometry(self.landscape)
        self._draw()

    def _show_folder(self, name):
        self.folder = name
        self._draw()

    def _draw(self):
        cols = min(3, self.columns) if self.portrait.isChecked() else self.columns
        self.heading.set_full_text(f"{self.folder or '버튼판'}  ·  {cols}열")
        self.back.setVisible(bool(self.folder))
        panel = QWidget()
        panel.setObjectName("deck")
        panel.setStyleSheet("QWidget#deck { background: #292724; border-radius: 12px; }")
        grid = QGridLayout(panel)
        grid.setSpacing(6)
        for i in range(cols * 2):
            grid.setColumnStretch(i, 1)
        for y, row in enumerate(deck_rows(self.buttons, cols, self.folder)):
            x = 0
            for b, span in row:
                bg, shade, fg = preview_palette(b)
                cap = QPushButton()
                cap.setMinimumHeight(84)
                cap.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
                cap.setStyleSheet(f"QPushButton {{background: {bg}; border: 0; border-radius: 10px;"
                                  f"border-bottom: 5px solid {shade};}}")
                inside = QVBoxLayout(cap)
                inside.setContentsMargins(4, 6, 4, 10)
                inside.addStretch()
                icon = QLabel()
                pix = cached_official_pixmap(b) or draw_icon_pixmap(b.get("icon", "key"), fg, 28)
                pix.setDevicePixelRatio(2)
                icon.setPixmap(pix)
                title = ElidedLabel()
                title.setStyleSheet(f"color: {fg}; font-weight: 700;")
                title.set_full_text(b.get("label", b.get("id", "")))
                cap.setToolTip(title.full_text)
                cap.setAccessibleName(title.full_text)
                for part in (icon, title):
                    part.setAlignment(Qt.AlignCenter)
                    part.setAttribute(Qt.WA_TransparentForMouseEvents)
                    inside.addWidget(part)
                inside.addStretch()
                if "openFolder" in b:
                    cap.setCursor(Qt.PointingHandCursor)
                    cap.clicked.connect(lambda _, name=b["openFolder"]: self._show_folder(name))
                else:
                    cap.setFocusPolicy(Qt.NoFocus)
                grid.addWidget(cap, y, x, 1, span)
                x += span
        if not self.buttons:
            empty = QLabel("이 프로필에는 아직 버튼이 없습니다.")
            empty.setStyleSheet("color: white")
            grid.addWidget(empty, 0, 0, 1, cols * 2, Qt.AlignCenter)
        self.scroll.setWidget(panel)
