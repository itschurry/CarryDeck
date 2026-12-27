import copy

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QPushButton, QVBoxLayout,
)

from .presets import build_presets
from .preview import draw_icon_pixmap, preview_palette
from .style import EDITOR_STYLE


class PresetPickerDialog(QDialog):
    """CAD·오피스·공통 단축키 프리셋을 골라 한 번에 추가합니다."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.presets = build_presets()
        self._checked = {}  # (cat_idx, item_idx) -> bool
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

        self.item_list = QListWidget()
        self.item_list.setObjectName("buttonList")
        self.item_list.setIconSize(QSize(16, 16))
        self.item_list.itemChanged.connect(self._on_item_toggled)
        self.item_list.itemClicked.connect(self._toggle_clicked_item)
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
        self.cat_heading.setText(f"{name} 기본 단축키")
        self.item_list.blockSignals(True)
        self.item_list.clear()
        for idx, entry in enumerate(items):
            _, _, fg = preview_palette(entry)
            it = QListWidgetItem(
                QIcon(draw_icon_pixmap(entry["icon"], fg, 16)),
                f"{entry['label']}   ·   {entry['value']}",
            )
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            checked = self._checked.get((cat_idx, idx), False)
            it.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
            it.setData(Qt.ItemDataRole.UserRole, (cat_idx, idx))
            self.item_list.addItem(it)
        self.item_list.blockSignals(False)

    def _toggle_clicked_item(self, item):
        # 체크박스 밖의 텍스트를 클릭해도 편하게 토글되도록 합니다.
        pos = self.item_list.viewport().mapFromGlobal(self.cursor().pos())
        if pos.x() > 34:
            new_state = (
                Qt.CheckState.Unchecked
                if item.checkState() == Qt.CheckState.Checked
                else Qt.CheckState.Checked
            )
            item.setCheckState(new_state)

    def _on_item_toggled(self, item):
        key = item.data(Qt.ItemDataRole.UserRole)
        if key is not None:
            self._checked[key] = item.checkState() == Qt.CheckState.Checked
            self._update_summary()

    def _set_all_in_cat(self, state):
        cat_idx = self.cat_list.currentRow()
        if not (0 <= cat_idx < len(self.presets)):
            return
        self.item_list.blockSignals(True)
        for idx in range(self.item_list.count()):
            it = self.item_list.item(idx)
            it.setCheckState(Qt.CheckState.Checked if state else Qt.CheckState.Unchecked)
            self._checked[(cat_idx, idx)] = state
        self.item_list.blockSignals(False)
        self._update_summary()

    def _update_summary(self):
        count = sum(1 for v in self._checked.values() if v)
        self.add_btn.setEnabled(count > 0)
        self.selected_count.setText(f"{count}개 선택됨" if count else "선택된 프리셋 없음")

    def selected_buttons(self):
        chosen = []
        for cat_idx, (_, items) in enumerate(self.presets):
            for idx, entry in enumerate(items):
                if self._checked.get((cat_idx, idx)):
                    chosen.append(copy.deepcopy(entry))
        if chosen and self.new_row_first.isChecked():
            chosen[0]["newRow"] = True
        return chosen
