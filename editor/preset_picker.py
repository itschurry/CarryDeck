import copy

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QListWidget, QScrollArea,
    QPushButton, QVBoxLayout, QWidget,
)

from .presets import build_presets
from .preview import draw_icon_pixmap, preview_palette
from .style import EDITOR_STYLE


class PresetCheckBox(QCheckBox):
    def hitButton(self, pos):
        return self.rect().contains(pos)


class PresetPickerDialog(QDialog):
    """CAD·오피스·공통 단축키 프리셋을 골라 한 번에 추가합니다."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.presets = build_presets()
        self._checked = set()
        self.setObjectName("editor")
        self.setWindowTitle("단축키 프리셋 추가")
        self.setStyleSheet(EDITOR_STYLE)
        self.resize(620, 480)
        self.setMinimumSize(540, 420)
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 14)
        root.setSpacing(12)

        title = QLabel("단축키 프리셋")
        title.setObjectName("heading")
        sub = QLabel("원하는 앱의 단축키를 체크해서 한 번에 버튼으로 추가할 수 있습니다.")
        sub.setObjectName("sub")
        root.addWidget(title)
        root.addWidget(sub)

        body = QHBoxLayout()
        body.setSpacing(12)

        self.cat_list = QListWidget()
        self.cat_list.setObjectName("buttonList")
        self.cat_list.setFixedWidth(160)
        for name, items in self.presets:
            self.cat_list.addItem(f"{name} ({len(items)})")
        self.cat_list.currentRowChanged.connect(self._show_category)
        body.addWidget(self.cat_list)

        right = QVBoxLayout()
        right.setSpacing(8)
        sel_bar = QHBoxLayout()
        self.cat_heading = QLabel("")
        self.cat_heading.setObjectName("section")
        self.select_all_btn = QPushButton("전체 선택")
        self.select_all_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.select_all_btn.clicked.connect(lambda: self._set_all_in_cat(True))
        self.clear_all_btn = QPushButton("선택 해제")
        self.clear_all_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_all_btn.clicked.connect(lambda: self._set_all_in_cat(False))
        sel_bar.addWidget(self.cat_heading)
        sel_bar.addStretch()
        sel_bar.addWidget(self.select_all_btn)
        sel_bar.addWidget(self.clear_all_btn)
        right.addLayout(sel_bar)

        self.item_list = QScrollArea()
        self.item_list.setWidgetResizable(True)
        right.addWidget(self.item_list, 1)
        body.addLayout(right, 1)
        root.addLayout(body, 1)

        self.new_row_first = QCheckBox("추가하는 첫 번째 버튼부터 새 줄에서 시작")
        self.new_row_first.setCursor(Qt.CursorShape.PointingHandCursor)
        root.addWidget(self.new_row_first)

        rule = QFrame()
        rule.setObjectName("rule")
        rule.setFixedHeight(1)
        root.addWidget(rule)

        footer = QHBoxLayout()
        self.selected_count = QLabel("선택된 프리셋 없음")
        self.selected_count.setObjectName("sub")
        cancel_btn = QPushButton("취소")
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)
        self.add_btn = QPushButton("선택 항목 추가")
        self.add_btn.setObjectName("primary")
        self.add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_btn.setEnabled(False)
        self.add_btn.clicked.connect(self.accept)
        footer.addWidget(self.selected_count)
        footer.addStretch()
        footer.addWidget(cancel_btn)
        footer.addWidget(self.add_btn)
        root.addLayout(footer)

        self.cat_list.setCurrentRow(0)

    def _show_category(self, cat_idx):
        if not (0 <= cat_idx < len(self.presets)):
            return
        name, items = self.presets[cat_idx]
        self.cat_heading.setText(name if name.endswith("단축키") else f"{name} 기본 단축키")
        panel = QWidget()
        panel.setObjectName("presets")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)
        self.checks = []
        for idx, entry in enumerate(items):
            key = (cat_idx, idx)
            _, _, fg = preview_palette(entry)
            box = PresetCheckBox(f"{entry['label']}   ·   {entry['value']}".replace("&", "&&"))
            box.setAttribute(Qt.WA_LayoutUsesWidgetRect)
            box.setIcon(QIcon(draw_icon_pixmap(entry["icon"], fg, 16)))
            box.setIconSize(QSize(16, 16))
            box.setCursor(Qt.PointingHandCursor)
            box.setChecked(key in self._checked)
            box.toggled.connect(lambda checked, k=key: self._toggle(k, checked))
            layout.addWidget(box)
            self.checks.append(box)
        layout.addStretch()
        self.item_list.setWidget(panel)

    def _toggle(self, key, checked):
        if checked:
            self._checked.add(key)
        else:
            self._checked.discard(key)
        self._update_summary()

    def _set_all_in_cat(self, state):
        for box in self.checks:
            box.setChecked(state)

    def _update_summary(self):
        count = len(self._checked)
        self.add_btn.setEnabled(count > 0)
        self.selected_count.setText(f"{count}개 선택됨" if count else "선택된 프리셋 없음")

    def selected_buttons(self):
        chosen = []
        for cat_idx, (_, items) in enumerate(self.presets):
            for idx, entry in enumerate(items):
                if (cat_idx, idx) in self._checked:
                    chosen.append(copy.deepcopy(entry))
        if chosen and self.new_row_first.isChecked():
            chosen[0]["newRow"] = True
        return chosen
