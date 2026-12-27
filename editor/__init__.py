"""데스크톱 버튼 편집기."""
from PySide6.QtWidgets import QMessageBox

from .config_utils import build_shell_value, make_button_id, normalize_url, split_shell_value
from .dialog import ButtonEditorDialog
from .preset_picker import PresetPickerDialog
from .presets import build_presets
