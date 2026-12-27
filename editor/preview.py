import hashlib

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

import server
from .config_utils import BUILTIN_IDS, COLOR_HEX


def draw_icon_pixmap(name, color_hex="#262421", size=18):
    """추가 Qt 모듈 없이 내장 아이콘을 깔끔하게 그립니다."""
    dpr = 2
    px = QPixmap(size * dpr, size * dpr)
    px.setDevicePixelRatio(dpr)
    px.fill(Qt.GlobalColor.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    scale = size / 24.0
    p.scale(scale, scale)
    color = QColor(color_hex)
    fill_soft = QColor(color)
    fill_soft.setAlpha(45)
    pen = QPen(color, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    if name == "folder":
        path = QPainterPath()
        path.moveTo(2, 4)
        for x, y in [(10, 4), (12, 7), (22, 7), (22, 20), (2, 20)]:
            path.lineTo(x, y)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "spark":
        for x1, y1, x2, y2 in (
            (12, 3, 12, 21), (3, 12, 21, 12), (5.5, 5.5, 18.5, 18.5), (18.5, 5.5, 5.5, 18.5)
        ):
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
    elif name == "star":
        path = QPainterPath()
        path.moveTo(12, 2.5)
        path.quadTo(13.5, 10.5, 21.5, 12)
        path.quadTo(13.5, 13.5, 12, 21.5)
        path.quadTo(10.5, 13.5, 2.5, 12)
        path.quadTo(10.5, 10.5, 12, 2.5)
        p.fillPath(path, color)
    elif name == "rise":
        path = QPainterPath()
        path.moveTo(4, 19)
        path.quadTo(8, 5, 12, 5)
        path.quadTo(16, 5, 20, 19)
        p.drawPath(path)
    elif name == "chat":
        p.setBrush(fill_soft)
        p.drawRoundedRect(QRectF(3.5, 4.5, 17, 12.5), 4, 4)
        p.drawLine(QPointF(8, 17), QPointF(6.5, 20.5))
        p.drawLine(QPointF(6.5, 20.5), QPointF(11.5, 17))
    elif name == "terminal":
        p.drawLine(QPointF(4, 6), QPointF(10.5, 11))
        p.drawLine(QPointF(10.5, 11), QPointF(4, 16))
        p.drawLine(QPointF(12.5, 18), QPointF(20.5, 18))
    elif name == "globe":
        p.drawEllipse(QRectF(3, 3, 18, 18))
        p.drawEllipse(QRectF(7.8, 3, 8.4, 18))
        p.drawLine(QPointF(3.8, 9), QPointF(20.2, 9))
        p.drawLine(QPointF(3.8, 15), QPointF(20.2, 15))
    elif name == "video":
        p.setBrush(fill_soft)
        p.drawRoundedRect(QRectF(2.5, 5, 19, 14), 4, 4)
        tri = QPainterPath()
        tri.moveTo(10, 8.8)
        tri.lineTo(16, 12)
        tri.lineTo(10, 15.2)
        tri.closeSubpath()
        p.fillPath(tri, color)
    elif name == "at":
        p.drawEllipse(QRectF(8, 8, 8, 8))
        p.drawArc(QRectF(3, 3, 18, 18), 30 * 16, 290 * 16)
    elif name == "branch":
        p.drawEllipse(QRectF(5, 4, 4, 4))
        p.drawEllipse(QRectF(5, 16, 4, 4))
        p.drawEllipse(QRectF(15, 7, 4, 4))
        p.drawLine(QPointF(7, 8), QPointF(7, 16))
        path = QPainterPath()
        path.moveTo(17, 11)
        path.cubicTo(17, 15, 7, 12, 7, 16)
        p.drawPath(path)
    elif name == "code":
        p.drawLine(QPointF(8.5, 7), QPointF(3.5, 12))
        p.drawLine(QPointF(3.5, 12), QPointF(8.5, 17))
        p.drawLine(QPointF(15.5, 7), QPointF(20.5, 12))
        p.drawLine(QPointF(20.5, 12), QPointF(15.5, 17))
        p.drawLine(QPointF(13.5, 5.5), QPointF(10.5, 18.5))
    elif name == "server":
        p.setBrush(fill_soft)
        p.drawRoundedRect(QRectF(3.5, 4, 17, 6.5), 2, 2)
        p.drawRoundedRect(QRectF(3.5, 13.5, 17, 6.5), 2, 2)
        p.drawLine(QPointF(11, 7.2), QPointF(17, 7.2))
        p.drawLine(QPointF(11, 16.7), QPointF(17, 16.7))
    elif name == "panes":
        p.setBrush(fill_soft)
        p.drawRoundedRect(QRectF(3.5, 4.5, 17, 15), 2.5, 2.5)
        p.drawLine(QPointF(11.5, 4.5), QPointF(11.5, 19.5))
        p.drawLine(QPointF(11.5, 12), QPointF(20.5, 12))
    elif name == "box":
        path = QPainterPath()
        path.moveTo(12, 3.2)
        path.lineTo(19.8, 7.5)
        path.lineTo(19.8, 16.5)
        path.lineTo(12, 20.8)
        path.lineTo(4.2, 16.5)
        path.lineTo(4.2, 7.5)
        path.closeSubpath()
        p.fillPath(path, fill_soft)
        p.drawPath(path)
        p.drawLine(QPointF(4.2, 7.5), QPointF(12, 12))
        p.drawLine(QPointF(19.8, 7.5), QPointF(12, 12))
        p.drawLine(QPointF(12, 12), QPointF(12, 20.8))
    elif name == "chip":
        p.setBrush(fill_soft)
        p.drawRoundedRect(QRectF(6.5, 6.5, 11, 11), 2, 2)
        p.setBrush(color)
        p.drawRoundedRect(QRectF(10, 10, 4, 4), 1, 1)
        for v in (9.5, 14.5):
            p.drawLine(QPointF(v, 3), QPointF(v, 6))
            p.drawLine(QPointF(v, 18), QPointF(v, 21))
            p.drawLine(QPointF(3, v), QPointF(6, v))
            p.drawLine(QPointF(18, v), QPointF(21, v))
    elif name == "mute":
        sp = QPainterPath()
        sp.moveTo(3, 9)
        sp.lineTo(7, 9)
        sp.lineTo(12, 5)
        sp.lineTo(12, 19)
        sp.lineTo(7, 15)
        sp.lineTo(3, 15)
        sp.closeSubpath()
        p.fillPath(sp, color)
        p.drawLine(QPointF(16, 9.5), QPointF(21, 14.5))
        p.drawLine(QPointF(21, 9.5), QPointF(16, 14.5))
    elif name == "play":
        tri = QPainterPath()
        tri.moveTo(3.5, 6)
        tri.lineTo(12.5, 12)
        tri.lineTo(3.5, 18)
        tri.closeSubpath()
        p.fillPath(tri, color)
        p.fillRect(QRectF(15, 6, 2.4, 12), color)
        p.fillRect(QRectF(19, 6, 2.4, 12), color)
    elif name == "capture":
        for x, y, dx, dy in ((4, 4, 4.5, 4.5), (20, 4, -4.5, 4.5), (4, 20, 4.5, -4.5), (20, 20, -4.5, -4.5)):
            p.drawLine(QPointF(x, y), QPointF(x + dx, y))
            p.drawLine(QPointF(x, y), QPointF(x, y + dy))
    elif name == "lock":
        p.drawArc(QRectF(7.5, 3.5, 9, 10), 0, 180 * 16)
        p.setBrush(fill_soft)
        p.drawRoundedRect(QRectF(5, 9.5, 14, 11), 2.5, 2.5)
    else:  # key
        p.setBrush(fill_soft)
        p.drawRoundedRect(QRectF(4.5, 4.5, 15, 15), 4, 4)

    p.end()
    return px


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


class KeycapPreview(QFrame):
    """선택한 버튼이 아이패드에서 어떤 느낌으로 보일지 보여 주는 미니 키캡입니다."""

    def __init__(self):
        super().__init__()
        self.setObjectName("keycap")
        self.setFixedSize(108, 86)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 10)
        layout.setSpacing(4)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.glyph = QLabel()
        self.glyph.setObjectName("keycapGlyph")
        self.glyph.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.text = QLabel()
        self.text.setTextFormat(Qt.PlainText)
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
        if len(label) > 10:
            label = label[:9] + "…"
        self.text.setText(label)
        self.text.setStyleSheet(f"QLabel#keycapText {{ color: {fg}; font-size: 12px; font-weight: 700; border: 0; background: transparent; }}")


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
        self.heading = QLabel()
        self.heading.setTextFormat(Qt.PlainText)
        top.addWidget(self.heading, 1)
        self.portrait = QCheckBox("세로 화면 (최대 3열)")
        self.portrait.toggled.connect(self._draw)
        top.addWidget(self.portrait)
        layout.addLayout(top)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        layout.addWidget(self.scroll)
        hint = QLabel("폴더를 눌러 안쪽 버튼을 볼 수 있습니다. 미리보기에서는 동작을 실행하지 않습니다.")
        hint.setObjectName("sub")
        layout.addWidget(hint)
        self._draw()

    def _show_folder(self, name):
        self.folder = name
        self._draw()

    def _draw(self):
        cols = min(3, self.columns) if self.portrait.isChecked() else self.columns
        self.heading.setText(f"{self.folder or '버튼판'}  ·  {cols}열")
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
                title = QLabel()
                title.setTextFormat(Qt.PlainText)
                title.setText(b.get("label", b.get("id", "")))
                title.setStyleSheet(f"color: {fg}; font-weight: 700;")
                title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
                cap.setToolTip(title.text())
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
