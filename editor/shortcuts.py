import sys
from PySide6.QtCore import Qt

import server
import windows_actions

if server.WINDOWS:
    MODIFIER_OPTIONS = [
        ("ctrl", "Ctrl"),
        ("shift", "Shift"),
        ("alt", "Alt"),
        ("win", "Win"),
    ]
else:
    MODIFIER_OPTIONS = [
        ("cmd", "⌘ Cmd"),
        ("shift", "⇧ Shift"),
        ("opt", "⌥ Opt"),
        ("ctrl", "⌃ Ctrl"),
    ]

KEY_CHOICES = [
    *[c for c in "abcdefghijklmnopqrstuvwxyz"],
    *[str(n) for n in range(10)],
    *[f"f{i}" for i in range(1, 13)],
    "return", "space", "tab", "esc", "delete",
    *(["backspace"] if server.WINDOWS else []),
    "up", "down", "left", "right",
    "home", "end", "pageup", "pagedown",
    "-", "=", "[", "]", "\\", ";", "'", ",", ".", "/", "`",
]

QT_SPECIAL_KEYS = {
    Qt.Key.Key_Return: "return",
    Qt.Key.Key_Enter: "return",
    Qt.Key.Key_Space: "space",
    Qt.Key.Key_Tab: "tab",
    Qt.Key.Key_Escape: "esc",
    Qt.Key.Key_Delete: "delete",
    Qt.Key.Key_Backspace: "backspace" if server.WINDOWS else "delete",
    Qt.Key.Key_Up: "up",
    Qt.Key.Key_Down: "down",
    Qt.Key.Key_Left: "left",
    Qt.Key.Key_Right: "right",
    Qt.Key.Key_Home: "home",
    Qt.Key.Key_End: "end",
    Qt.Key.Key_PageUp: "pageup",
    Qt.Key.Key_PageDown: "pagedown",
    Qt.Key.Key_Minus: "-",
    Qt.Key.Key_Equal: "=",
    Qt.Key.Key_BracketLeft: "[",
    Qt.Key.Key_BracketRight: "]",
    Qt.Key.Key_Backslash: "\\",
    Qt.Key.Key_Semicolon: ";",
    Qt.Key.Key_Apostrophe: "'",
    Qt.Key.Key_Comma: ",",
    Qt.Key.Key_Period: ".",
    Qt.Key.Key_Slash: "/",
    Qt.Key.Key_QuoteLeft: "`",
}
for _i in range(1, 13):
    QT_SPECIAL_KEYS[getattr(Qt.Key, f"Key_F{_i}")] = f"f{_i}"


def split_shortcut(combo):
    """'cmd+shift+p'를 (보조키 집합, 기본 키)로 분해합니다."""
    parts = [p.strip().lower() for p in (combo or "").split("+") if p.strip()]
    if not parts:
        return set(), "p"
    *mods, key = parts
    if server.WINDOWS:
        mods = [{"opt": "alt", "cmd": "win"}.get(m, m) for m in mods]
        if key == "enter":
            key = "return"
    valid_mods = {code for code, _ in MODIFIER_OPTIONS}
    valid_keys = set(windows_actions.KEYS if server.WINDOWS else server.KEYCODES)
    return {m for m in mods if m in valid_mods}, (key if key in valid_keys else "p")


def join_shortcut(mods, key):
    ordered = [code for code, _ in MODIFIER_OPTIONS if code in mods]
    return "+".join([*ordered, key])


def qt_key_to_name(key_int):
    if Qt.Key.Key_A <= key_int <= Qt.Key.Key_Z:
        return chr(ord("a") + (key_int - Qt.Key.Key_A))
    if Qt.Key.Key_0 <= key_int <= Qt.Key.Key_9:
        return chr(ord("0") + (key_int - Qt.Key.Key_0))
    return QT_SPECIAL_KEYS.get(key_int)


def qt_modifiers_to_set(mods):
    result = set()
    if sys.platform == "darwin":
        if mods & Qt.KeyboardModifier.ControlModifier:
            result.add("cmd")
        if mods & Qt.KeyboardModifier.ShiftModifier:
            result.add("shift")
        if mods & Qt.KeyboardModifier.AltModifier:
            result.add("opt")
        if mods & Qt.KeyboardModifier.MetaModifier:
            result.add("ctrl")
    else:
        if mods & Qt.KeyboardModifier.ControlModifier:
            result.add("ctrl")
        if mods & Qt.KeyboardModifier.ShiftModifier:
            result.add("shift")
        if mods & Qt.KeyboardModifier.AltModifier:
            result.add("alt")
        if mods & Qt.KeyboardModifier.MetaModifier:
            result.add("win")
    return result
