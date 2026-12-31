from pathlib import Path

from PySide6.QtCore import QDir, Qt
from PySide6.QtWidgets import QComboBox, QStyle


class ElidedComboBox(QComboBox):
    """선택한 항목만 표시 폭에 맞게 줄이고 목록과 툴팁에는 전체 이름을 보여줍니다."""

    def __init__(self):
        super().__init__()
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.currentTextChanged.connect(self.setToolTip)

    def initStyleOption(self, option):
        super().initStyleOption(option)
        field = self.style().subControlRect(
            QStyle.CC_ComboBox, option, QStyle.SC_ComboBoxEditField, self)
        option.currentText = option.fontMetrics.elidedText(
            option.currentText, Qt.ElideRight, max(0, field.width() - 4))


QDir.addSearchPath("deck", str(Path(__file__).resolve().parent.parent / "web"))
COMBO_STYLE = """
QComboBox { selection-background-color: #e5dccd; selection-color: #1b1815; }
QComboBox::drop-down { width: 28px; border: none; background: transparent; }
QComboBox::down-arrow, QSpinBox::down-arrow, QPushButton::menu-indicator {
  image: url(deck:down.svg); width: 12px; height: 8px;
}
QPushButton::menu-indicator { subcontrol-position: center right; right: 8px; }
"""

EDITOR_STYLE = COMBO_STYLE + """
QDialog#editor { background: #f3efe8; }
QLabel, QPushButton, QComboBox, QCheckBox, QLineEdit, QSpinBox, QRadioButton {
  color: #262421; font-size: 13px;
}
QLabel#heading { font-size: 18px; font-weight: 800; }
QLabel#sub { color: #615c55; font-size: 12px; }
QLabel#section { color: #615c55; font-size: 12px; font-weight: 700; }
QFrame#card {
  background: #fffcf7; border: 1px solid #dcd6ce; border-radius: 12px;
}
QFrame#rule { background: #dcd6ce; }
QListWidget#buttonList {
  background: #fffcf7; border: 1px solid #dcd6ce; border-radius: 12px;
  padding: 6px; outline: 0;
}
QListWidget#buttonList::item {
  border-radius: 8px; padding: 8px 10px; margin: 2px 0; color: #262421;
}
QListWidget#buttonList::item:hover { background: #f1ebe0; }
QListWidget#buttonList::item:selected {
  background: #e5dccd; color: #1b1815; font-weight: 600;
}
QLineEdit, QComboBox, QSpinBox {
  background: #ffffff; border: 1px solid #d0c9bf; border-radius: 8px;
  padding: 6px 10px; min-height: 20px;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
  border-color: #ef6b00;
}
QPushButton {
  background: #fffcf7; border: 1px solid #d0c9bf; border-radius: 8px;
  padding: 6px 12px; font-weight: 600;
}
QPushButton:has-menu { padding-right: 26px; }
QPushButton:hover { background: #e8e2d8; }
QPushButton:pressed { background: #dcd4c9; }
QPushButton:disabled { color: #9c958b; background: #f3efe8; }
QPushButton#primary {
  background: #292724; color: #ffffff; border-color: #292724;
  padding: 8px 18px;
}
QPushButton#primary:hover { background: #46423d; }
QPushButton#primary:pressed { background: #1d1b19; }
QPushButton#primary:disabled { background: #e8e2d8; color: #756f65; border-color: #dcd6ce; }
QPushButton#danger { color: #9c2b18; }
QPushButton#danger:hover { background: #f6e4e0; border-color: #dfb7af; }
QPushButton#moveBtn { padding: 6px 0; }
QPushButton#ghost {
  border: 0; background: transparent; color: #645e55; padding: 6px 4px;
}
QPushButton#ghost:hover { color: #bf5000; background: transparent; }
QPushButton#capture[recording="true"] {
  background: #ef6b00; color: #ffffff; border-color: #d45d00;
}
QCheckBox, QRadioButton { spacing: 5px; min-height: 20px; }
QSpinBox::up-button, QSpinBox::down-button { width: 24px; border: none; background: transparent; }
QSpinBox::up-arrow { image: url(deck:up.svg); width: 12px; height: 8px; }
QWidget#presets { background: #fffcf7; border-radius: 10px; }
PresetCheckBox { border-radius: 5px; spacing: 8px; }
PresetCheckBox:focus { border: 1px solid #bf5000; }
PresetCheckBox:hover { background: #f1ebe0; }
PresetCheckBox:checked { background: #e5dccd; }
QScrollArea { border: 0; background: transparent; }
QWidget#detail, QWidget#emptyPage { background: transparent; }
QLabel#keycapGlyph, QLabel#keycapText { border: 0; background: transparent; }
"""
