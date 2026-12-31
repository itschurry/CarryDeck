import copy
import json
import os
import threading
from pathlib import Path

from PySide6.QtCore import QEvent, QSize, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog,
    QFileDialog, QGridLayout, QInputDialog, QMenu, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMessageBox, QPushButton, QRadioButton,
    QScrollArea, QSpinBox, QStackedWidget, QVBoxLayout, QWidget,
)

import server
import window_focus
from .config_utils import (
    ACTION_OPTIONS, BUILTIN_IDS, COLOR_OPTIONS, ICON_OPTIONS, SYSTEM_OPTIONS,
    build_shell_value, button_summary, make_button_id, normalize_url, shell_defaults, split_shell_value,
)
from .preset_picker import PresetPickerDialog
from .preview import DeckPreview, KeycapPreview, draw_icon_pixmap, preview_palette
from .shortcuts import (
    KEY_CHOICES, MODIFIER_OPTIONS, join_shortcut, qt_key_to_name, qt_modifiers_to_set, split_shortcut,
)
from .style import EDITOR_STYLE, ElidedComboBox
from .trial import TestDialog


class ButtonEditorDialog(QDialog):
    """config.json을 GUI로 편집하고 검증 후 저장합니다."""

    def __init__(self, config_path, parent=None):
        super().__init__(parent)
        self.config_path = Path(config_path)
        self._loading = False
        self._recording = False
        self._shell = shell_defaults()
        self.profile = server.DEFAULT_PROFILE
        self._undo = []
        self._redo = []
        self._last_edit = None
        self._disk = None
        self.cfg = self._load_initial()
        self._snapshot = json.dumps(self.cfg, ensure_ascii=False, sort_keys=True)

        self.setObjectName("editor")
        self.setWindowTitle("버튼 설정")
        self.setStyleSheet(EDITOR_STYLE)
        self.resize(940, 742)
        self.setMinimumSize(840, 570)
        self._build_ui()
        self._populate_all()
        self.list_widget.setFocus()

    def _load_initial(self):
        try:
            self._disk = self.config_path.read_bytes()
            cfg = server.parse_config(self._disk)
        except (OSError, server.DeckError) as exc:
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Icon.Warning)
            box.setWindowTitle("설정 파일 읽기 오류")
            box.setText(f"현재 config.json을 읽지 못해 기본 구성을 불러옵니다.\n\n{exc}")
            box.exec()
            cfg = copy.deepcopy(server.load_config(server.DEFAULT_CONFIG))
        self._remember_targets(cfg)
        return cfg

    def _remember_targets(self, cfg):
        self._original_buttons = {
            b["id"]: (b["type"], b["value"]) for b in server.all_buttons(cfg)
            if b["id"] in BUILTIN_IDS
        }

    @property
    def buttons(self):
        return server.profiles(self.cfg)[self.profile]

    def _history_state(self):
        return (copy.deepcopy(self.cfg), self.profile, self.list_widget.currentRow(),
                self._original_buttons)

    def _checkpoint(self, field=None):
        # 연속 타이핑은 한 번에 되돌립니다.
        edit = (self.profile, self.list_widget.currentRow(), field) if field else None
        if edit and edit == self._last_edit:
            return
        self._last_edit = edit
        self._undo.append(self._history_state())
        del self._undo[:-60]
        self._redo.clear()
        self._update_history()

    def _update_history(self):
        self.undo_btn.setEnabled(bool(self._undo))
        self.redo_btn.setEnabled(bool(self._redo))

    def _travel(self, source, dest):
        if not source:
            return
        self._stop_capture()
        dest.append(self._history_state())
        self.cfg, self.profile, row, self._original_buttons = source.pop()
        self._last_edit = None
        self._populate_all(row)
        self._update_history()

    def _switch_profile(self, name):
        if self._loading or name not in server.profiles(self.cfg):
            return
        self._stop_capture()
        self.profile = name
        self._last_edit = None
        self._rebuild_list()
        self._load_selected_into_form()

    def _edit_profile(self, rename=False):
        if rename and self.profile == server.DEFAULT_PROFILE:
            return
        self._stop_capture()
        name, ok = QInputDialog.getText(self, "프로필 이름 변경" if rename else "프로필 추가",
                                        "프로필 이름", text=self.profile if rename else "")
        if not ok:
            return
        name = name.strip()
        if not name or name in server.profiles(self.cfg):
            QMessageBox.warning(self, "프로필", "비어 있거나 이미 사용 중인 이름입니다.")
            return
        self._checkpoint()
        extras = self.cfg.setdefault("profiles", {})
        extras[name] = extras.pop(self.profile) if rename else []
        self.profile = name
        self._populate_all()

    def _move_to_profile(self):
        self._stop_capture()
        options = [name for name in server.profiles(self.cfg) if name != self.profile]
        if not options or not self._current_button():
            return
        name, ok = QInputDialog.getItem(self, "버튼 이동", "대상 프로필", options, 0, False)
        if ok:
            self._checkpoint()
            button = self.buttons.pop(self.list_widget.currentRow())
            server.profiles(self.cfg)[name].append(button)
            self.profile = name
            self._populate_all(len(self.buttons) - 1)

    def _delete_profile(self):
        if self.profile == server.DEFAULT_PROFILE:
            return
        if QMessageBox.question(self, "프로필 삭제", f"‘{self.profile}’ 프로필과 버튼을 모두 삭제할까요?",
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        self._checkpoint()
        del self.cfg["profiles"][self.profile]
        self.profile = server.DEFAULT_PROFILE
        self._populate_all()

    def _preview_deck(self):
        self._stop_capture()
        dlg = DeckPreview(self.buttons, self.columns_spin.value(), self.profile, self)
        dlg.exec()
        dlg.deleteLater()

    def _test_button(self):
        self._stop_capture()
        button = self._current_button()
        if not button:
            return
        try:
            selected = copy.deepcopy(button)
            self._clean_button(selected)
            server.validate_config({"buttons": [selected]})
        except server.DeckError as exc:
            QMessageBox.warning(self, "실행할 수 없습니다", str(exc))
            return
        dlg = TestDialog(selected, self.cfg, self)
        dlg.exec()
        dlg.deleteLater()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 16)
        root.setSpacing(14)

        # 상단 헤더 + 전체 레이아웃 설정
        top = QHBoxLayout()
        top.setSpacing(14)
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("버튼 설정")
        title.setObjectName("heading")
        subtitle = QLabel("저장하면 약 5초 안에 기기의 버튼판에 자동 반영됩니다.")
        subtitle.setObjectName("sub")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        top.addLayout(title_box)
        top.addStretch()

        cols_label = QLabel("한 줄 버튼 수")
        cols_label.setObjectName("section")
        self.columns_spin = QSpinBox()
        self.columns_spin.setRange(1, 8)
        self.columns_spin.setFixedWidth(76)
        self.columns_spin.valueChanged.connect(self._on_global_changed)

        top.addWidget(cols_label)
        top.addWidget(self.columns_spin)
        root.addLayout(top)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        toolbar.addWidget(QLabel("프로필"))
        self.profile_combo = ElidedComboBox()
        self.profile_combo.setMinimumWidth(180)
        self.profile_combo.currentTextChanged.connect(self._switch_profile)
        toolbar.addWidget(self.profile_combo, 1)
        manage = QPushButton("관리")
        profile_menu = QMenu(manage)
        profile_menu.addAction("새 프로필…", lambda: self._edit_profile())
        self.rename_action = profile_menu.addAction("이름 변경…", lambda: self._edit_profile(True))
        self.move_action = profile_menu.addAction("선택 버튼을 다른 프로필로 이동…", self._move_to_profile)
        self.remove_action = profile_menu.addAction("프로필 삭제…", self._delete_profile)
        manage.setMenu(profile_menu)
        toolbar.addWidget(manage)
        toolbar.addStretch(1)
        self.undo_btn = QPushButton("실행 취소")
        self.redo_btn = QPushButton("다시 실행")
        self.undo_btn.clicked.connect(lambda: self._travel(self._undo, self._redo))
        self.redo_btn.clicked.connect(lambda: self._travel(self._redo, self._undo))
        self._update_history()
        toolbar.addWidget(self.undo_btn)
        toolbar.addWidget(self.redo_btn)
        preview_btn = QPushButton("전체 미리보기")
        preview_btn.clicked.connect(self._preview_deck)
        toolbar.addWidget(preview_btn)
        root.addLayout(toolbar)

        # 본문: 좌측 버튼 목록 / 우측 상세 편집
        body = QHBoxLayout()
        body.setSpacing(16)

        # 좌측 패널
        left = QVBoxLayout()
        left.setSpacing(8)
        list_header = QHBoxLayout()
        list_title = QLabel("버튼 목록 (드래그로 순서 변경)")
        list_title.setObjectName("section")
        list_header.addWidget(list_title)
        list_header.addStretch()
        self.count_label = QLabel("")
        self.count_label.setObjectName("sub")
        list_header.addWidget(self.count_label)
        left.addLayout(list_header)

        self.list_widget = QListWidget()
        self.list_widget.setObjectName("buttonList")
        self.list_widget.setMinimumWidth(260)
        self.list_widget.setIconSize(QSize(18, 18))
        self.list_widget.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.list_widget.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.list_widget.currentRowChanged.connect(self._on_select)
        self.list_widget.model().rowsMoved.connect(self._on_rows_moved)
        left.addWidget(self.list_widget, 1)

        list_actions = QHBoxLayout()
        list_actions.setSpacing(6)
        self.add_btn = QPushButton("+ 추가")
        self.add_btn.clicked.connect(self._add_button)
        self.preset_btn = QPushButton("프리셋…")
        self.preset_btn.setToolTip("CATIA, SolidWorks, FreeCAD, Office 등 기본 단축키 추가")
        self.preset_btn.clicked.connect(self._open_presets)
        self.dup_btn = QPushButton("복제")
        self.dup_btn.clicked.connect(self._duplicate_button)
        self.up_btn = QPushButton("▲")
        self.up_btn.setObjectName("moveBtn")
        self.up_btn.setFixedWidth(34)
        self.up_btn.setToolTip("위로 이동")
        self.up_btn.clicked.connect(lambda: self._move_selected(-1))
        self.down_btn = QPushButton("▼")
        self.down_btn.setObjectName("moveBtn")
        self.down_btn.setFixedWidth(34)
        self.down_btn.setToolTip("아래로 이동")
        self.down_btn.clicked.connect(lambda: self._move_selected(1))
        self.del_btn = QPushButton("삭제")
        self.del_btn.setObjectName("danger")
        self.del_btn.clicked.connect(self._delete_button)

        for btn in (self.add_btn, self.preset_btn, self.dup_btn, self.up_btn, self.down_btn, self.del_btn):
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            list_actions.addWidget(btn)
        left.addLayout(list_actions)
        body.addLayout(left, 5)

        # 우측 상세 편집 카드
        card = QFrame()
        card.setObjectName("card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(0, 0, 0, 0)

        self.right_stack = QStackedWidget()
        empty_page = QWidget()
        empty_page.setObjectName("emptyPage")
        empty_layout = QVBoxLayout(empty_page)
        empty_label = QLabel("편집할 버튼을 선택하거나\n왼쪽에서 [+ 추가]를 눌러 새 버튼을 만드세요.")
        empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_label.setObjectName("sub")
        empty_layout.addWidget(empty_label)
        self.right_stack.addWidget(empty_page)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        detail = QWidget()
        detail.setObjectName("detail")
        detail_layout = QVBoxLayout(detail)
        detail_layout.setContentsMargins(18, 16, 18, 16)
        detail_layout.setSpacing(14)

        form = QGridLayout()
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(12)
        form.setColumnStretch(1, 1)
        detail_layout.addLayout(form)
        detail_layout.addStretch()

        def add_field(row, text, field, span=2):
            label = QLabel(text)
            label.setBuddy(field)
            label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            label.setMinimumHeight(34)
            form.addWidget(label, row, 0, Qt.AlignTop)
            form.addWidget(field, row, 1, 1, span)

        self.preview = KeycapPreview()
        form.addWidget(self.preview, 0, 2, 2, 1)
        self.label_edit = QLineEdit()
        self.label_edit.setPlaceholderText("버튼에 표시할 이름 (예: Notion)")
        self.label_edit.textChanged.connect(self._on_field_changed)
        add_field(0, "이름", self.label_edit, 1)

        self.type_combo = QComboBox()
        for code, text in ACTION_OPTIONS:
            self.type_combo.addItem(text, code)
        self.type_combo.currentIndexChanged.connect(self._on_type_changed)
        add_field(1, "동작", self.type_combo, 1)

        target = QWidget()
        target_layout = QVBoxLayout(target)
        target_layout.setContentsMargins(0, 0, 0, 0)
        target_layout.setSpacing(6)
        add_field(2, "대상", target)

        # 앱을 선택합니다.
        app_page = QWidget()
        app_box = QVBoxLayout(app_page)
        app_box.setContentsMargins(0, 0, 0, 0)
        app_box.setSpacing(6)
        app_row = QHBoxLayout()
        app_row.setSpacing(8)
        self.app_edit = QLineEdit()
        self.app_edit.setPlaceholderText(
            "실행 파일명 또는 경로 (예: notepad.exe)" if server.WINDOWS else "앱 이름 (예: Slack, Safari, Cursor)"
        )
        self.app_edit.textChanged.connect(self._on_field_changed)
        self.browse_app_btn = QPushButton("앱 찾기…")
        self.browse_app_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.browse_app_btn.clicked.connect(self._browse_app)
        app_row.addWidget(self.app_edit, 1)
        app_row.addWidget(self.browse_app_btn)
        app_hint = QLabel(
            "앱 버튼은 설치된 앱의 공식 아이콘을 자동으로 표시합니다."
            if not server.WINDOWS else "PATH에 있는 실행 파일 이름이나 전체 경로를 입력하세요."
        )
        app_hint.setObjectName("sub")
        app_hint.setWordWrap(True)
        app_box.addLayout(app_row)
        app_box.addWidget(app_hint)

        # 웹 주소를 입력합니다.
        url_page = QWidget()
        url_box = QVBoxLayout(url_page)
        url_box.setContentsMargins(0, 0, 0, 0)
        url_box.setSpacing(6)
        self.url_edit = QLineEdit()
        self.url_edit.setPlaceholderText("https://notion.so")
        self.url_edit.textChanged.connect(self._on_field_changed)
        url_hint = QLabel("도메인만 입력해도 저장 시 https://가 자동으로 붙습니다.")
        url_hint.setObjectName("sub")
        url_hint.setWordWrap(True)
        url_box.addWidget(self.url_edit)
        url_box.addWidget(url_hint)

        # 단축키를 지정합니다.
        key_page = QWidget()
        key_box = QVBoxLayout(key_page)
        key_box.setContentsMargins(0, 0, 0, 0)
        key_box.setSpacing(8)
        mod_row = QHBoxLayout()
        mod_row.setSpacing(14)
        self.mod_checks = {}
        for code, text in MODIFIER_OPTIONS:
            cb = QCheckBox(text)
            cb.setAttribute(Qt.WA_LayoutUsesWidgetRect)
            cb.setCursor(Qt.CursorShape.PointingHandCursor)
            cb.toggled.connect(self._on_field_changed)
            self.mod_checks[code] = cb
            mod_row.addWidget(cb)
        mod_row.addStretch()
        key_row = QHBoxLayout()
        key_row.setSpacing(8)
        self.key_combo = QComboBox()
        for k in KEY_CHOICES:
            self.key_combo.addItem(k.upper() if len(k) == 1 else k, k)
        self.key_combo.currentIndexChanged.connect(self._on_field_changed)
        self.capture_btn = QPushButton("키보드 입력…")
        self.capture_btn.setObjectName("capture")
        self.capture_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.capture_btn.clicked.connect(self._toggle_capture)
        key_row.addWidget(self.key_combo, 1)
        key_row.addWidget(self.capture_btn)
        self.key_hint = QLabel("버튼을 누른 뒤 원하는 단축키를 직접 눌러 입력할 수 있습니다.")
        self.key_hint.setObjectName("sub")
        self.key_hint.setWordWrap(True)
        key_box.addLayout(mod_row)
        key_box.addLayout(key_row)
        key_box.addWidget(self.key_hint)

        # 시스템 동작을 선택합니다.
        sys_page = QWidget()
        sys_box = QVBoxLayout(sys_page)
        sys_box.setContentsMargins(0, 0, 0, 0)
        sys_box.setSpacing(6)
        self.system_combo = QComboBox()
        for code, text in SYSTEM_OPTIONS:
            self.system_combo.addItem(text, code)
        self.system_combo.currentIndexChanged.connect(self._on_field_changed)
        sys_hint = QLabel("컴퓨터의 기본 브라우저, 볼륨, 미디어, 캡처, 잠금을 제어합니다.")
        sys_hint.setObjectName("sub")
        sys_hint.setWordWrap(True)
        sys_box.addWidget(self.system_combo)
        sys_box.addWidget(sys_hint)

        # 명령 실행과 결과 표시가 같은 입력란을 사용합니다.
        shell_page = QWidget()
        shell_box = QVBoxLayout(shell_page)
        shell_box.setContentsMargins(0, 0, 0, 0)
        shell_box.setSpacing(6)
        self.shell_edit = QLineEdit()
        self.shell_edit.setPlaceholderText("예: dir && echo done" if server.WINDOWS else "예: cd ~/workspace/myapp && ./build.sh")
        self.shell_edit.textChanged.connect(self._on_field_changed)
        self.use_shell_check = QCheckBox("cmd.exe로 실행" if server.WINDOWS else "셸로 실행 (파이프 |, &&&&, ~ 경로 지원)")
        self.use_shell_check.setCursor(Qt.CursorShape.PointingHandCursor)
        self.use_shell_check.toggled.connect(self._on_field_changed)
        ssh_row = QHBoxLayout()
        ssh_row.setSpacing(8)
        ssh_label = QLabel("SSH 서버 (선택)")
        ssh_label.setObjectName("sub")
        self.server_edit = QLineEdit()
        self.server_edit.setPlaceholderText("명령에 {server}를 쓸 때만 입력 (~/.ssh/config)")
        self.server_edit.textChanged.connect(self._on_global_changed)
        ssh_row.addWidget(ssh_label)
        ssh_row.addWidget(self.server_edit, 1)
        shell_hint = QLabel("명령 안의 {server}는 위 SSH 서버 이름으로 치환됩니다. 최대 20초 실행.")
        shell_hint.setObjectName("sub")
        shell_hint.setWordWrap(True)
        shell_box.addWidget(self.shell_edit)
        shell_box.addWidget(self.use_shell_check)
        shell_box.addLayout(ssh_row)
        shell_box.addWidget(shell_hint)
        self.value_pages = {"app": app_page, "url": url_page, "key": key_page,
                            "system": sys_page, "shell": shell_page}
        for page in self.value_pages.values():
            target_layout.addWidget(page)

        self.focus_check = QCheckBox("이미 열려 있으면 앞으로 가져오기")
        self.focus_check.setAttribute(Qt.WA_LayoutUsesWidgetRect)
        self.focus_check.setCursor(Qt.CursorShape.PointingHandCursor)
        self.focus_check.toggled.connect(self._on_field_changed)
        self.focus_check.setToolTip("열려 있는 창이나 탭이 없으면 새로 엽니다.")
        self.focus_options = QWidget()
        options_layout = QVBoxLayout(self.focus_options)
        options_layout.setContentsMargins(0, 4, 0, 6)
        options_layout.setSpacing(8)
        options_layout.addWidget(self.focus_check)
        target_layout.addWidget(self.focus_options)
        self.tab_title = QLineEdit()
        self.tab_title.setPlaceholderText("탭 제목에 포함된 문구 (홈 주소는 생략 가능)")
        self.tab_title.setToolTip("Windows에서 특정 영상이나 문서를 찾으려면 제목의 고유한 부분을 입력하세요.")
        self.tab_title.textChanged.connect(self._on_field_changed)
        options_layout.addWidget(self.tab_title)

        # 아이콘 선택
        icon_col = QVBoxLayout()
        icon_col.setContentsMargins(0, 0, 0, 0)
        icon_col.setSpacing(4)
        self.icon_combo = QComboBox()
        self.icon_combo.setIconSize(QSize(18, 18))
        for code, text in ICON_OPTIONS:
            self.icon_combo.addItem(QIcon(draw_icon_pixmap(code, "#262421", 18)), text, code)
        self.icon_combo.currentIndexChanged.connect(self._on_field_changed)
        self.icon_hint = QLabel("앱과 웹사이트는 공식 아이콘을 우선 표시합니다.")
        self.icon_hint.setObjectName("sub")
        self.icon_hint.setWordWrap(True)
        icon_col.addWidget(self.icon_combo)
        icon_col.addWidget(self.icon_hint)
        icon_wrap = QWidget()
        icon_wrap.setLayout(icon_col)
        add_field(3, "기본 아이콘", icon_wrap)

        # 색상 선택
        color_row = QHBoxLayout()
        color_row.setSpacing(10)
        self.color_group = QButtonGroup(self)
        self.color_radios = {}
        for code, text, hex_color in COLOR_OPTIONS:
            rb = QRadioButton(text)
            rb.setCursor(Qt.CursorShape.PointingHandCursor)
            rb.setStyleSheet(f"QRadioButton {{ color: {hex_color}; font-weight: 700; }}")
            self.color_group.addButton(rb)
            self.color_radios[code] = rb
            rb.toggled.connect(self._on_field_changed)
            color_row.addWidget(rb)
        color_row.addStretch()
        color_wrap = QWidget()
        color_row.setContentsMargins(0, 6, 0, 6)
        color_wrap.setLayout(color_row)
        add_field(4, "색상", color_wrap)

        self.folder_edit = QLineEdit()
        self.folder_edit.setPlaceholderText("폴더 이름이 같으면 버튼이 한 폴더에 모입니다")
        self.folder_edit.textChanged.connect(self._on_field_changed)
        add_field(5, "폴더", self.folder_edit)

        # 배치/안전 옵션
        opt_box = QVBoxLayout()
        opt_box.setSpacing(10)
        self.new_row_check = QCheckBox("이 버튼부터 새 줄에서 시작")
        self.new_row_check.setCursor(Qt.CursorShape.PointingHandCursor)
        self.new_row_check.toggled.connect(self._on_field_changed)
        self.confirm_check = QCheckBox("두 번 눌러서 실행 (실수 방지)")
        self.confirm_check.setCursor(Qt.CursorShape.PointingHandCursor)
        self.confirm_check.toggled.connect(self._on_field_changed)
        opt_box.addWidget(self.new_row_check)
        opt_box.addWidget(self.confirm_check)
        opt_wrap = QWidget()
        opt_box.setContentsMargins(0, 6, 0, 2)
        opt_wrap.setLayout(opt_box)
        add_field(6, "옵션", opt_wrap)

        scroll.setWidget(detail)
        self.right_stack.addWidget(scroll)
        card_layout.addWidget(self.right_stack)
        body.addWidget(card, 7)
        root.addLayout(body, 1)

        # 하단 구분선 및 버튼
        rule = QFrame()
        rule.setObjectName("rule")
        rule.setFixedHeight(1)
        root.addWidget(rule)

        footer = QHBoxLayout()
        footer.setSpacing(10)
        reset_btn = QPushButton("기본값 복원")
        reset_btn.setObjectName("ghost")
        reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        reset_btn.clicked.connect(self._restore_defaults)

        cancel_btn = QPushButton("취소")
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)

        self.save_btn = QPushButton("저장")
        self.save_btn.setObjectName("primary")
        self.save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_btn.clicked.connect(self._save_and_close)

        files = QPushButton("설정 파일")
        menu = QMenu(files)
        menu.addAction("JSON 파일 열기", self._open_raw_json)
        menu.addAction("가져오기…", self._import_config)
        menu.addAction("내보내기…", self._export_config)
        files.setMenu(menu)
        footer.addWidget(files)
        footer.addWidget(reset_btn)
        self.test_btn = QPushButton("선택 버튼 테스트…")
        self.test_btn.clicked.connect(self._test_button)
        footer.addWidget(self.test_btn)
        footer.addStretch()
        footer.addWidget(cancel_btn)
        footer.addWidget(self.save_btn)
        root.addLayout(footer)

    def _populate_all(self, row=0):
        self._stop_capture()
        self._loading = True
        self.profile_combo.clear()
        self.profile_combo.addItems(list(server.profiles(self.cfg)))
        self.profile_combo.setCurrentText(self.profile)
        self.columns_spin.setValue(min(8, self.cfg.get("columns", 4)))
        self.server_edit.setText(str(self.cfg.get("server", "")))
        self._rebuild_list(select_row=row)
        self._loading = False
        self._load_selected_into_form()

    def _rebuild_list(self, select_row=0):
        self.list_widget.blockSignals(True)
        self.list_widget.clear()
        for b in self.buttons:
            item = QListWidgetItem()
            self._format_list_item(item, b)
            self.list_widget.addItem(item)
        self.list_widget.blockSignals(False)
        self._update_counts()
        if 0 <= select_row < self.list_widget.count():
            self.list_widget.setCurrentRow(select_row)
        elif self.list_widget.count() > 0:
            self.list_widget.setCurrentRow(0)
        else:
            self.list_widget.setCurrentRow(-1)
        self._update_list_buttons()

    def _format_list_item(self, item, b):
        label = b.get("label", b["id"]).strip() or "(이름 없음)"
        _, _, fg = preview_palette(b)
        item.setIcon(QIcon(draw_icon_pixmap(b.get("icon", "key"), fg, 18)))
        item.setText(f"{label}\n{button_summary(b)}")
        item.setData(Qt.ItemDataRole.UserRole, b["id"])

    def _update_counts(self):
        self.count_label.setText(f"총 {len(self.buttons)}개")

    def _update_list_buttons(self):
        row = self.list_widget.currentRow()
        count = len(self.buttons)
        has_sel = 0 <= row < count
        self.test_btn.setEnabled(has_sel)
        self.move_action.setEnabled(has_sel and bool(self.cfg.get("profiles")))
        self.rename_action.setEnabled(self.profile != server.DEFAULT_PROFILE)
        self.remove_action.setEnabled(self.profile != server.DEFAULT_PROFILE)
        self.dup_btn.setEnabled(has_sel)
        self.del_btn.setEnabled(has_sel)
        self.up_btn.setEnabled(has_sel and row > 0)
        self.down_btn.setEnabled(has_sel and row < count - 1)

    def _current_button(self):
        row = self.list_widget.currentRow()
        if 0 <= row < len(self.buttons):
            return self.buttons[row]
        return None

    def _on_select(self, _row):
        self._stop_capture()
        self._last_edit = None
        self._update_list_buttons()
        self._load_selected_into_form()

    def _on_rows_moved(self, *_args):
        order = [
            self.list_widget.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.list_widget.count())
        ]
        by_id = {b["id"]: b for b in self.buttons}
        if len(by_id) != len(order) or set(order) != set(by_id):
            self._rebuild_list()
            return
        self._checkpoint()
        self.buttons[:] = [by_id[bid] for bid in order]
        self._update_list_buttons()
        self._load_selected_into_form()

    def _load_selected_into_form(self):
        b = self._current_button()
        if b is None:
            self.right_stack.setCurrentIndex(0)
            return
        self.right_stack.setCurrentIndex(1)
        self.right_stack.currentWidget().verticalScrollBar().setValue(0)
        self._loading = True
        self.label_edit.setText(b.get("label", b["id"]))
        self.folder_edit.setText(b.get("folder", ""))
        kind = b.get("type", "app")
        t_idx = self.type_combo.findData(kind)
        self.type_combo.setCurrentIndex(max(0, t_idx))
        self._show_value_page(kind)

        val = b.get("value", "")
        if kind == "app":
            self.app_edit.setText(str(val) if isinstance(val, str) else "")
        elif kind == "url":
            self.url_edit.setText(str(val) if isinstance(val, str) else "")
        elif kind == "key":
            mods, key = split_shortcut(val if isinstance(val, str) else "")
            for code, cb in self.mod_checks.items():
                cb.setChecked(code in mods)
            k_idx = self.key_combo.findData(key)
            self.key_combo.setCurrentIndex(max(0, k_idx))
        elif kind == "system":
            s_idx = self.system_combo.findData(val)
            self.system_combo.setCurrentIndex(max(0, s_idx))
        elif kind in ("shell", "output"):
            use_shell, cmd_text, sh_bin, sh_flag = split_shell_value(val)
            self._shell = (sh_bin, sh_flag)
            if "_shell_error" in b:
                use_shell, cmd_text = False, b["_shell_error"]
            self.shell_edit.setText(cmd_text)
            self.use_shell_check.setChecked(use_shell)

        i_idx = self.icon_combo.findData(b.get("icon", "key"))
        self.icon_combo.setCurrentIndex(max(0, i_idx))
        color = b.get("color", "gray")
        (self.color_radios.get(color) or self.color_radios["gray"]).setChecked(True)
        self.new_row_check.setChecked(bool(b.get("newRow")))
        self.confirm_check.setChecked(bool(b.get("confirm")))
        self.focus_check.setChecked(b.get("focusExisting", False))
        self.tab_title.setText(b.get("tabTitle", ""))
        self._show_focus_options(b)
        self.preview.update_button(b)
        self._loading = False

    def _show_value_page(self, kind):
        active = "shell" if kind == "output" else kind
        for name, page in self.value_pages.items():
            page.setVisible(name == active)

    def _show_focus_options(self, b):
        self.focus_options.setVisible(window_focus.supports(b["type"], b["value"]))
        self.tab_title.setVisible(server.WINDOWS and b["type"] == "url" and self.focus_check.isChecked())

    def _on_global_changed(self):
        if self._loading:
            return
        self._checkpoint(self.sender() if self.sender() is self.server_edit else None)
        if self.sender() is self.columns_spin:
            self.cfg["columns"] = self.columns_spin.value()
            return
        srv = self.server_edit.text().strip()
        if srv:
            self.cfg["server"] = srv
        else:
            self.cfg.pop("server", None)

    def _on_type_changed(self):
        if self._loading:
            return
        self._stop_capture()
        b = self._current_button()
        if b is None:
            return
        self._checkpoint()
        kind = self.type_combo.currentData()
        previous = b["type"]
        b["type"] = kind
        if kind not in ("shell", "output"):
            b.pop("_shell_error", None)
        self._loading = True
        self.tab_title.clear()
        self.focus_check.setChecked(False)
        self._show_value_page(kind)
        if kind == "app":
            self.app_edit.setText(b["value"] if isinstance(b.get("value"), str) and not b["value"].startswith("http") else "")
            b["value"] = self.app_edit.text().strip()
        elif kind == "url":
            self.url_edit.setText(b["value"] if isinstance(b.get("value"), str) and b["value"].startswith("http") else "")
            b["value"] = self.url_edit.text().strip()
        elif kind == "key":
            default_mod = "ctrl" if server.WINDOWS else "cmd"
            for code, cb in self.mod_checks.items():
                cb.setChecked(code == default_mod)
            self.key_combo.setCurrentIndex(max(0, self.key_combo.findData("k")))
            b["value"] = f"{default_mod}+k"
        elif kind == "system":
            self.system_combo.setCurrentIndex(0)
            b["value"] = self.system_combo.currentData()
        elif kind in ("shell", "output") and previous not in ("shell", "output"):
            self._shell = shell_defaults()
            self.shell_edit.setText("")
            self.use_shell_check.setChecked(True)
            b["value"] = []
        self._loading = False
        self._on_field_changed(record=False)

    def _on_field_changed(self, *args, record=True):
        if self._loading:
            return
        b = self._current_button()
        if b is None:
            return
        sender = self.sender()
        if isinstance(sender, QRadioButton) and not sender.isChecked():
            return
        if record:
            self._checkpoint(sender if isinstance(sender, QLineEdit) else None)
        b["label"] = self.label_edit.text().strip()
        folder = self.folder_edit.text().strip()
        if folder:
            b["folder"] = folder
        else:
            b.pop("folder", None)
        kind = self.type_combo.currentData()
        b["type"] = kind
        if kind == "app":
            b["value"] = self.app_edit.text().strip()
        elif kind == "url":
            b["value"] = self.url_edit.text().strip()
        elif kind == "key":
            mods = {code for code, cb in self.mod_checks.items() if cb.isChecked()}
            b["value"] = join_shortcut(mods, self.key_combo.currentData())
        elif kind == "system":
            b["value"] = self.system_combo.currentData()
        elif kind in ("shell", "output"):
            sh_bin, sh_flag = self._shell
            try:
                b["value"] = build_shell_value(
                    self.shell_edit.text(), self.use_shell_check.isChecked(), sh_bin, sh_flag
                )
                b.pop("_shell_error", None)
            except ValueError:
                b["value"] = []
                b["_shell_error"] = self.shell_edit.text()

        b["icon"] = self.icon_combo.currentData() or "key"
        for code, rb in self.color_radios.items():
            if rb.isChecked():
                b["color"] = code
                break

        if self.new_row_check.isChecked():
            b["newRow"] = True
        else:
            b.pop("newRow", None)
        if self.confirm_check.isChecked():
            b["confirm"] = True
        else:
            b.pop("confirm", None)

        if not window_focus.supports(kind, b["value"]):
            self.focus_check.blockSignals(True)
            self.focus_check.setChecked(False)
            self.focus_check.blockSignals(False)
        self._show_focus_options(b)
        if self.focus_check.isChecked():
            b["focusExisting"] = True
        else:
            b.pop("focusExisting", None)
        if kind == "url" and b.get("focusExisting") and self.tab_title.text().strip():
            b["tabTitle"] = self.tab_title.text().strip()
        else:
            b.pop("tabTitle", None)

        self.preview.update_button(b)
        row = self.list_widget.currentRow()
        if 0 <= row < self.list_widget.count():
            self._format_list_item(self.list_widget.item(row), b)

    def _browse_app(self):
        if server.WINDOWS:
            chosen, _ = QFileDialog.getOpenFileName(
                self, "실행 파일 선택", "", "실행 파일 (*.exe *.lnk *.bat *.cmd);;모든 파일 (*)"
            )
            if not chosen:
                return
            value = chosen
            app_name = Path(chosen).stem
        else:
            chosen, _ = QFileDialog.getOpenFileName(
                self, "앱 선택", "/Applications", "응용 프로그램 (*.app);;모든 파일 (*)"
            )
            if not chosen:
                return
            path = Path(chosen)
            app_name = path.stem if path.suffix.lower() == ".app" else path.name
            standard_roots = (Path("/Applications"), Path("/System/Applications"), Path.home() / "Applications")
            if path.suffix.lower() == ".app" and any(
                str(path).startswith(str(root) + os.sep) for root in standard_roots
            ):
                value = app_name
            else:
                value = str(path)

        self.app_edit.setText(value)
        if not self.label_edit.text().strip() or self.label_edit.text().strip() == "새 버튼":
            self.label_edit.setText(app_name)

    def _toggle_capture(self):
        if self._recording:
            self._stop_capture()
        else:
            self._recording = True
            self.capture_btn.setProperty("recording", True)
            self.capture_btn.style().unpolish(self.capture_btn)
            self.capture_btn.style().polish(self.capture_btn)
            self.capture_btn.setText("단축키 누르세요…")
            self.key_hint.setText("원하는 단축키를 누르세요. (Esc로 취소)")
            app = QApplication.instance()
            if app is not None:
                app.installEventFilter(self)
            else:
                self.installEventFilter(self)
            self.capture_btn.setFocus()

    def _stop_capture(self):
        if not self._recording:
            return
        self._recording = False
        app = QApplication.instance()
        if app is not None:
            app.removeEventFilter(self)
        self.removeEventFilter(self)
        self.capture_btn.setProperty("recording", False)
        self.capture_btn.style().unpolish(self.capture_btn)
        self.capture_btn.style().polish(self.capture_btn)
        self.capture_btn.setText("키보드 입력…")
        self.key_hint.setText("버튼을 누른 뒤 원하는 단축키를 직접 눌러 입력할 수 있습니다.")

    def eventFilter(self, obj, event):
        if self._recording and event.type() == QEvent.Type.KeyPress:
            key_int = event.key()
            if key_int in (
                Qt.Key.Key_Control, Qt.Key.Key_Shift, Qt.Key.Key_Alt, Qt.Key.Key_Meta,
            ):
                return True
            mods = qt_modifiers_to_set(event.modifiers())
            if key_int == Qt.Key.Key_Escape and not mods:
                self._stop_capture()
                return True
            key_name = qt_key_to_name(key_int)
            if key_name and self.key_combo.findData(key_name) >= 0:
                self._loading = True
                for code, cb in self.mod_checks.items():
                    cb.setChecked(code in mods)
                self.key_combo.setCurrentIndex(self.key_combo.findData(key_name))
                self._loading = False
                self._on_field_changed()
                self._stop_capture()
            else:
                self.key_hint.setText("지원하지 않는 키입니다. 다른 키를 눌러 주세요. (Esc로 취소)")
            return True
        return super().eventFilter(obj, event)

    def _open_presets(self):
        self._stop_capture()
        picker = PresetPickerDialog(self)
        accepted = picker.exec() == QDialog.DialogCode.Accepted
        chosen = picker.selected_buttons() if accepted else []
        picker.deleteLater()
        if not chosen:
            return
        self._add_preset_buttons(chosen)

    def _add_preset_buttons(self, items):
        self._checkpoint()
        used = BUILTIN_IDS | {b["id"] for b in server.all_buttons(self.cfg)}
        row = self.list_widget.currentRow()
        insert_at = row + 1 if 0 <= row < len(self.buttons) else len(self.buttons)
        for offset, raw in enumerate(items):
            btn = copy.deepcopy(raw)
            btn["id"] = make_button_id(btn.get("label") or "key", used, fallback="key")
            used.add(btn["id"])
            self.buttons.insert(insert_at + offset, btn)
        self._rebuild_list(select_row=insert_at)
        self._load_selected_into_form()

    def _add_button(self):
        self._stop_capture()
        self._checkpoint()
        used = BUILTIN_IDS | {b["id"] for b in server.all_buttons(self.cfg)}
        new_btn = {
            "id": make_button_id("btn", used),
            "label": "새 버튼",
            "icon": "key",
            "color": "blue",
            "type": "app",
            "value": "",
        }
        row = self.list_widget.currentRow()
        insert_at = row + 1 if 0 <= row < len(self.buttons) else len(self.buttons)
        self.buttons.insert(insert_at, new_btn)
        self._rebuild_list(select_row=insert_at)
        self._load_selected_into_form()
        self.label_edit.setFocus()
        self.label_edit.selectAll()

    def _duplicate_button(self):
        self._stop_capture()
        row = self.list_widget.currentRow()
        if not (0 <= row < len(self.buttons)):
            return
        src = copy.deepcopy(self.buttons[row])
        self._checkpoint()
        used = BUILTIN_IDS | {b["id"] for b in server.all_buttons(self.cfg)}
        src["id"] = make_button_id(src.get("label") or src["id"], used)
        if src.get("label"):
            src["label"] = f"{src['label']} 복사"
        self.buttons.insert(row + 1, src)
        self._rebuild_list(select_row=row + 1)
        self._load_selected_into_form()

    def _delete_button(self):
        self._stop_capture()
        row = self.list_widget.currentRow()
        if not (0 <= row < len(self.buttons)):
            return
        self._checkpoint()
        self.buttons.pop(row)
        next_row = min(row, len(self.buttons) - 1)
        self._rebuild_list(select_row=next_row)
        self._load_selected_into_form()

    def _move_selected(self, delta):
        self._stop_capture()
        row = self.list_widget.currentRow()
        target = row + delta
        if not (0 <= row < len(self.buttons) and 0 <= target < len(self.buttons)):
            return
        self._checkpoint()
        btns = self.buttons
        btns[row], btns[target] = btns[target], btns[row]
        self._rebuild_list(select_row=target)
        self._load_selected_into_form()

    def _open_raw_json(self):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.config_path))):
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.config_path.parent)))

    def _restore_defaults(self):
        reply = QMessageBox.question(
            self,
            "기본값 복원",
            "모든 버튼을 초기 기본 구성으로 되돌릴까요?\n(저장 버튼을 눌러야 반영됩니다.)",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self._replace_config(server.load_config(server.DEFAULT_CONFIG))

    def _replace_config(self, cfg):
        self._checkpoint()
        self.cfg = cfg
        self._remember_targets(cfg)
        self.profile = server.DEFAULT_PROFILE
        self._populate_all()

    def _import_config(self):
        self._stop_capture()
        path, _ = QFileDialog.getOpenFileName(self, "설정 가져오기", "", "JSON (*.json)")
        if not path:
            return
        try:
            cfg = server.load_config(path)
        except server.DeckError as exc:
            QMessageBox.warning(self, "가져올 수 없습니다", str(exc))
            return
        count = sum(1 for _ in server.all_buttons(cfg))
        if QMessageBox.question(
            self, "설정 가져오기",
            f"현재 편집 내용을 버튼 {count}개로 교체할까요? 저장 전까지 실행 취소할 수 있습니다.\n"
            "명령이 포함될 수 있으니 신뢰하는 파일만 가져오세요.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        ) == QMessageBox.Yes:
            self._replace_config(cfg)

    def _export_config(self):
        self._stop_capture()
        try:
            cfg = self._prepare_config_for_save()
            path, _ = QFileDialog.getSaveFileName(self, "전체 설정 내보내기", "CarryDeck-backup.json", "JSON (*.json)")
            if not path:
                return
            dest = Path(path)
            if dest.resolve() == self.config_path.resolve():
                raise server.DeckError("현재 설정 파일과 다른 위치를 선택해 주세요")
            server.save_config(dest, cfg)
        except (server.DeckError, OSError) as exc:
            QMessageBox.warning(self, "내보낼 수 없습니다", str(exc))

    @staticmethod
    def _clean_button(b):
        label = b.get("label", b["id"]).strip()
        if not label:
            raise server.DeckError("버튼 이름을 입력해 주세요")
        b["label"] = label
        kind = b["type"]
        if "_shell_error" in b:
            b.pop("_shell_error")
            if kind in ("shell", "output"):
                raise server.DeckError(f"'{label}' 명령어의 따옴표가 맞지 않습니다")
        if kind == "url":
            b["value"] = normalize_url(b["value"])
        if kind in ("app", "url") and not b["value"].strip():
            raise server.DeckError(f"'{label}' 버튼의 대상을 입력해 주세요")
        if kind in ("shell", "output") and not b["value"]:
            raise server.DeckError(f"'{label}' 버튼의 실행 명령을 입력해 주세요")

    def _prepare_config_for_save(self):
        cfg = copy.deepcopy(self.cfg)
        used = BUILTIN_IDS | {b["id"] for b in server.all_buttons(cfg)}
        for name, buttons in server.profiles(cfg).items():
            for idx, b in enumerate(buttons):
                try:
                    self._clean_button(b)
                except server.DeckError:
                    self.profile_combo.setCurrentText(name)
                    self.list_widget.setCurrentRow(idx)
                    raise
                original = self._original_buttons.get(b["id"])
                if original and original != (b["type"], b["value"]):
                    b["id"] = make_button_id(b["label"], used)
                    used.add(b["id"])
        return server.validate_config(cfg)

    def _check_disk(self):
        try:
            disk = self.config_path.read_bytes()
        except FileNotFoundError:
            disk = None
        if disk == self._disk:
            return True
        box = QMessageBox(self)
        box.setWindowTitle("설정 파일 변경 감지")
        box.setText("다른 곳에서 설정 파일을 변경했습니다. 다시 불러오면 현재 편집 내용을 교체합니다.")
        reload_btn = box.addButton("다시 불러오기", QMessageBox.AcceptRole)
        reload_btn.setEnabled(disk is not None)
        overwrite = box.addButton("덮어쓰기", QMessageBox.DestructiveRole)
        box.setDefaultButton(box.addButton(QMessageBox.Cancel))
        box.exec()
        if box.clickedButton() is reload_btn:
            cfg = server.parse_config(disk)
            self._replace_config(cfg)
            self._snapshot = json.dumps(cfg, ensure_ascii=False, sort_keys=True)
            self._disk = disk
        if box.clickedButton() is overwrite:
            try:
                latest = self.config_path.read_bytes()
            except FileNotFoundError:
                latest = None
            if latest != disk:
                raise server.DeckError("설정 파일이 다시 변경되었습니다. 다시 확인해 주세요.")
            return True
        return False

    def _save_and_close(self):
        self._stop_capture()
        try:
            if not self._check_disk():
                return
            final_cfg = self._prepare_config_for_save()
            server.save_config(self.config_path, final_cfg)
        except (server.DeckError, OSError) as exc:
            QMessageBox.warning(self, "저장할 수 없습니다", str(exc))
            return
        self.cfg = final_cfg
        self._snapshot = json.dumps(self.cfg, ensure_ascii=False, sort_keys=True)
        if not server.WINDOWS:
            threading.Thread(target=server.warm_icons, args=(self.config_path,), daemon=True).start()
        self.accept()

    def _is_dirty(self):
        return json.dumps(self.cfg, ensure_ascii=False, sort_keys=True) != self._snapshot

    def closeEvent(self, event):
        self._stop_capture()
        super().closeEvent(event)

    def reject(self):
        self._stop_capture()
        if self._is_dirty():
            reply = QMessageBox.question(
                self,
                "변경 사항 닫기",
                "저장하지 않은 변경 사항이 있습니다. 저장하지 않고 닫을까요?",
                QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            if reply != QMessageBox.StandardButton.Discard:
                return
        super().reject()
