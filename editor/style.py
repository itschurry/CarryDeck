EDITOR_STYLE = """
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
QPushButton:hover { background: #e8e2d8; }
QPushButton:pressed { background: #dcd4c9; }
QPushButton:disabled { color: #9c958b; background: #f3efe8; }
QPushButton#primary {
  background: #292724; color: #ffffff; border-color: #292724;
  padding: 8px 18px;
}
QPushButton#primary:hover { background: #46423d; }
QPushButton#primary:pressed { background: #1d1b19; }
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
QCheckBox { spacing: 7px; }
QScrollArea { border: 0; background: transparent; }
QWidget#detail, QWidget#emptyPage { background: transparent; }
QLabel#keycapGlyph, QLabel#keycapText { border: 0; background: transparent; }
"""
