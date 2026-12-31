"""버튼 편집기 로직과 GUI 동작을 확인합니다."""
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["CARRYDECK_STATE"] = tempfile.mkdtemp()
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import server  # noqa: E402

HAS_PYSIDE = importlib.util.find_spec("PySide6") is not None
if HAS_PYSIDE:
    from PySide6.QtCore import QEvent, Qt, QTimer
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog, QMessageBox
    import editor  # noqa: E402


class SaveConfigTest(unittest.TestCase):
    def test_save_and_reload(self):
        path = Path(tempfile.mkdtemp()) / "config.json"
        cfg = {
            "columns": 4,
            "buttons": [
                {"id": "slack", "label": "Slack", "icon": "chat", "color": "blue",
                 "type": "app", "value": "Slack"},
            ],
        }
        server.save_config(path, cfg)
        self.assertEqual(server.load_config(path), cfg)

    def test_save_rejects_invalid_columns(self):
        path = Path(tempfile.mkdtemp()) / "config.json"
        with self.assertRaises(server.DeckError):
            server.save_config(path, {"columns": 0, "buttons": []})
        self.assertFalse(path.exists())


@unittest.skipUnless(HAS_PYSIDE, "requires desktop dependencies")
class EditorHelpersTest(unittest.TestCase):
    def test_make_button_id(self):
        self.assertEqual(editor.make_button_id("My App!", set()), "my-app")
        self.assertEqual(editor.make_button_id("노션", set()), "btn")
        self.assertEqual(editor.make_button_id("노션", {"btn"}), "btn-2")
        self.assertEqual(editor.make_button_id("Slack", {"slack", "slack-2"}), "slack-3")

    def test_shell_roundtrip(self):
        use_sh, cmd, sh_bin, sh_flag = editor.split_shell_value(["/bin/zsh", "-lc", "ls -la | head"])
        self.assertEqual((use_sh, cmd, sh_bin, sh_flag), (True, "ls -la | head", "/bin/zsh", "-lc"))
        self.assertEqual(editor.build_shell_value(cmd, use_sh, sh_bin, sh_flag),
                         ["/bin/zsh", "-lc", "ls -la | head"])

        use_sh2, cmd2, _, _ = editor.split_shell_value(["ssh", "{server}", "uptime"])
        self.assertFalse(use_sh2)
        self.assertEqual(editor.build_shell_value(cmd2, False), ["ssh", "{server}", "uptime"])

    @patch.object(server, "WINDOWS", True)
    def test_windows_shell_and_argv(self):
        import windows_actions
        command = r'"C:\Program Files\example.exe" "a b" && echo done'
        args = editor.build_shell_value(command, True)
        self.assertEqual(args, ["cmd.exe", "/c", command])
        self.assertEqual(editor.split_shell_value(args), (True, command, "cmd.exe", "/c"))
        self.assertTrue(windows_actions.command_line(args).endswith(' /d /s /c "' + command + '"'))
        direct = [r"C:\Program Files\Tools\x.exe", r"C:\logs", "file name", "", 'a"b', "a b\\", "x\\"]
        use_shell, cmd, *_ = editor.split_shell_value(direct)
        self.assertFalse(use_shell)
        self.assertEqual(editor.build_shell_value(cmd, False), direct)
        self.assertEqual(editor.build_shell_value(r"C:\Tools\test.exe -r", False),
                         [r"C:\Tools\test.exe", "-r"])
        with self.assertRaises(ValueError):
            editor.build_shell_value('test "bad', False)

    def test_normalize_url(self):
        self.assertEqual(editor.normalize_url("notion.so"), "https://notion.so")
        self.assertEqual(editor.normalize_url("http://localhost:3000"), "http://localhost:3000")
        self.assertEqual(editor.normalize_url(""), "")


@unittest.skipUnless(HAS_PYSIDE, "requires desktop dependencies")
class EditorDialogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def _make_config(self):
        path = Path(tempfile.mkdtemp()) / "config.json"
        shutil.copyfile(ROOT / "config.json", path)
        return path

    @patch.object(server, "WINDOWS", True)
    def test_focus_option_per_button(self):
        path = self._make_config()
        dlg = editor.ButtonEditorDialog(path)
        dlg.list_widget.setCurrentRow(0)
        self.assertFalse(dlg.focus_options.isHidden())
        self.assertFalse(dlg.focus_check.isChecked())
        dlg.focus_check.click()
        self.assertTrue(dlg.tab_title.isHidden())
        dlg.list_widget.setCurrentRow(5)
        self.assertFalse(dlg.focus_check.isChecked())
        dlg.focus_check.click()
        self.assertTrue(dlg.buttons[5]["focusExisting"])
        dlg.system_combo.setCurrentIndex(dlg.system_combo.findData("mute"))
        self.assertTrue(dlg.focus_options.isHidden())
        self.assertNotIn("focusExisting", dlg.buttons[5])
        dlg.list_widget.setCurrentRow(6)
        self.assertTrue(dlg.tab_title.isHidden())
        dlg.focus_check.click()
        self.assertFalse(dlg.tab_title.isHidden())
        dlg.tab_title.setText("  YouTube  ")
        with patch.object(server, "warm_icons"):
            dlg._save_and_close()

        reopened = editor.ButtonEditorDialog(path)
        self.assertTrue(reopened.buttons[0]["focusExisting"])
        reopened.list_widget.setCurrentRow(6)
        self.assertTrue(reopened.focus_check.isChecked())
        self.assertEqual(reopened.tab_title.text(), "YouTube")
        reopened.focus_check.click()
        self.assertNotIn("tabTitle", reopened.buttons[6])
        self.assertNotIn("focusExisting", reopened.buttons[6])
        reopened._save_and_close()
        self.assertNotIn("focusExisting", server.load_config(path)["buttons"][6])

    def test_add_edit_reorder_and_save(self):
        path = self._make_config()
        dlg = editor.ButtonEditorDialog(path)
        initial_count = dlg.list_widget.count()
        self.assertEqual(initial_count, 13)

        # 새 웹사이트 버튼 추가
        dlg._add_button()
        self.assertEqual(dlg.list_widget.count(), initial_count + 1)
        dlg.label_edit.setText("노션")
        dlg.type_combo.setCurrentIndex(dlg.type_combo.findData("url"))
        dlg.url_edit.setText("notion.so")
        dlg.icon_combo.setCurrentIndex(dlg.icon_combo.findData("box"))
        dlg.color_radios["green"].setChecked(True)
        dlg.confirm_check.setChecked(True)
        dlg.new_row_check.setChecked(True)

        # 위로 이동
        row_before = dlg.list_widget.currentRow()
        dlg._move_selected(-1)
        self.assertEqual(dlg.list_widget.currentRow(), row_before - 1)

        # 열 수와 서버 수정 후 저장
        dlg.columns_spin.setValue(4)
        dlg.server_edit.setText("dev-box")

        with patch.object(server, "warm_icons"):
            dlg._save_and_close()

        saved = server.load_config(path)
        self.assertEqual(saved["columns"], 4)
        self.assertEqual(saved["server"], "dev-box")
        self.assertEqual(len(saved["buttons"]), initial_count + 1)
        added = saved["buttons"][row_before - 1]
        self.assertEqual(added["label"], "노션")
        self.assertEqual(added["type"], "url")
        self.assertEqual(added["value"], "https://notion.so")
        self.assertEqual(added["icon"], "box")
        self.assertEqual(added["color"], "green")
        self.assertTrue(added["confirm"])
        self.assertTrue(added["newRow"])

    def test_shortcut_capture_and_shell_and_builtin_reid(self):
        path = self._make_config()
        dlg = editor.ButtonEditorDialog(path)

        # 기본 내장 버튼(claude)의 대상을 Cursor로 바꾸면 새 ID가 부여되어야 함
        dlg.list_widget.setCurrentRow(0)
        dlg.label_edit.setText("Cursor")
        dlg.app_edit.setText("Cursor")

        # 단축키 버튼 추가 및 키보드 캡처 시뮬레이션
        dlg._add_button()
        dlg.label_edit.setText("명령 팔레트")
        dlg.type_combo.setCurrentIndex(dlg.type_combo.findData("key"))
        dlg._toggle_capture()
        ev = QKeyEvent(
            QEvent.Type.KeyPress,
            Qt.Key.Key_P,
            Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier,
        )
        dlg.eventFilter(dlg.capture_btn, ev)
        self.assertFalse(dlg._recording)
        self.assertEqual(dlg._current_button()["value"], "ctrl+shift+p" if server.WINDOWS else "cmd+shift+p")

        # 쉘 출력 버튼 추가
        dlg._add_button()
        dlg.label_edit.setText("상태")
        dlg.type_combo.setCurrentIndex(dlg.type_combo.findData("output"))
        dlg.shell_edit.setText("git status -s")
        dlg.use_shell_check.setChecked(False)

        with patch.object(server, "warm_icons"):
            dlg._save_and_close()

        saved = server.load_config(path)
        self.assertNotEqual(saved["buttons"][0]["id"], "claude")
        self.assertEqual(saved["buttons"][0]["value"], "Cursor")
        self.assertEqual(saved["buttons"][2]["value"], ["git", "status", "-s"])

    def test_reassign_preserves_later_ids_and_labels(self):
        path = self._make_config()
        cfg = server.load_config(path)
        del cfg["buttons"][2]["label"]
        server.save_config(path, cfg)
        dlg = editor.ButtonEditorDialog(path)
        dlg.app_edit.setText("Cursor")
        self.assertNotEqual(dlg._prepare_config_for_save()["buttons"][0]["id"], "claude")
        dlg.label_edit.setText("Gemini")
        saved = dlg._prepare_config_for_save()
        self.assertEqual(saved["buttons"][0]["id"], "gemini-2")
        self.assertEqual(saved["buttons"][1]["id"], "gemini")
        self.assertEqual(saved["buttons"][2]["label"], "antigravity")

    def test_shell_error_and_type_changes(self):
        dlg = editor.ButtonEditorDialog(self._make_config())
        dlg._add_button()
        dlg.type_combo.setCurrentIndex(dlg.type_combo.findData("shell"))
        dlg.shell_edit.setText("git status")
        dlg.type_combo.setCurrentIndex(dlg.type_combo.findData("output"))
        self.assertEqual(dlg.shell_edit.text(), "git status")
        dlg.use_shell_check.setChecked(False)
        dlg.shell_edit.setText('echo "hello')
        dlg.list_widget.setCurrentRow(0)
        with self.assertRaises(server.DeckError):
            dlg._prepare_config_for_save()
        self.assertEqual(dlg.shell_edit.text(), 'echo "hello')
        dlg.type_combo.setCurrentIndex(dlg.type_combo.findData("system"))
        self.assertNotIn("_shell_error", dlg._prepare_config_for_save()["buttons"][1])

    def test_profile_move_folder_reorder_undo(self):
        from editor.preview import deck_rows, DeckPreview
        dlg = editor.ButtonEditorDialog(self._make_config())
        with patch.object(QInputDialog, "getText", return_value=("작업", True)):
            dlg._edit_profile()
        self.assertEqual(dlg.buttons, [])
        self.assertFalse(dlg.test_btn.isEnabled())
        dlg.profile_combo.setCurrentIndex(0)
        with patch.object(QInputDialog, "getItem", return_value=("작업", True)):
            dlg._move_to_profile()
        self.assertEqual(dlg.buttons[0]["id"], "claude")
        dlg.folder_edit.setText("AI")
        dlg._duplicate_button()
        dlg._move_selected(-1)
        self.assertEqual(dlg.buttons[1]["id"], "claude")
        dlg.undo_btn.click()
        self.assertEqual(dlg.buttons[0]["id"], "claude")
        dlg.redo_btn.click()
        self.assertEqual(dlg.buttons[1]["id"], "claude")
        dlg._delete_button()
        dlg.undo_btn.click()
        self.assertEqual(len(dlg.buttons), 2)
        rows = list(deck_rows(dlg.buttons, 5))
        self.assertEqual(rows[0][0][0]["openFolder"], "AI")
        self.assertEqual(len(list(deck_rows(dlg.buttons, 5, "AI"))[0]), 2)
        preview = DeckPreview(dlg.buttons, 5, dlg.profile, dlg)
        preview._show_folder("AI")
        preview.portrait.click()
        self.assertEqual(preview.scroll.widget().layout().count(), 2)
        with patch.object(QInputDialog, "getText", return_value=("AI 도구", True)):
            dlg._edit_profile(True)
        cfg = dlg._prepare_config_for_save()
        self.assertEqual(len(cfg["profiles"]["AI 도구"]), 2)
        self.assertEqual(len(cfg["buttons"]), 12)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            dlg._delete_profile()
        self.assertEqual(dlg.profile, server.DEFAULT_PROFILE)
        dlg.undo_btn.click()
        self.assertEqual(dlg.profile, "AI 도구")

    def test_layout(self):
        from editor.preview import deck_rows
        buttons = server.load_config(self._make_config())["buttons"]
        self.assertEqual([len(row) for row in deck_rows(buttons, 3)], [3, 3, 3, 2, 2])
        self.assertEqual([span for b, span in list(deck_rows(buttons, 5))[-1]], [2, 4, 2, 2])

    def test_compact_editor_shows_selected_button_from_top(self):
        dlg = editor.ButtonEditorDialog(self._make_config())
        self.addCleanup(dlg.deleteLater)
        dlg.resize(dlg.minimumSize())
        dlg.show()
        self.app.processEvents()
        scroll = dlg.right_stack.currentWidget()
        self.assertEqual(scroll.horizontalScrollBar().maximum(), 0)
        self.assertTrue(dlg.focus_options.rect().contains(dlg.focus_check.geometry()))
        self.assertEqual(dlg.preview.text.text(), "Claude")
        dlg.label_edit.setText("프로젝트 전체 빌드 및 실행")
        self.assertTrue(dlg.preview.text.text().endswith("…"))
        self.assertEqual(dlg.preview.text.toolTip(), dlg.label_edit.text())
        scroll.verticalScrollBar().setValue(scroll.verticalScrollBar().maximum())
        dlg.list_widget.setCurrentRow(1)
        self.assertEqual(scroll.verticalScrollBar().value(), 0)
        self.assertEqual(dlg.preview.text.text(), "Gemini")

    def test_preview_orientation_and_label_width(self):
        from editor.preview import DeckPreview, ElidedLabel, ICONS
        from editor.config_utils import ICON_OPTIONS
        self.assertEqual(set(ICONS), {"folder"} | {name for name, _ in ICON_OPTIONS})
        buttons = server.load_config(self._make_config())["buttons"]
        buttons[0]["label"] = "프로젝트 전체 빌드 및 실행"
        preview = DeckPreview(buttons, 8, "기본")
        self.addCleanup(preview.deleteLater)
        preview.show()
        self.app.processEvents()
        original = preview.size()
        title = preview.scroll.widget().findChild(ElidedLabel)
        self.assertTrue(title.text().endswith("…"))
        self.assertEqual(title.toolTip(), buttons[0]["label"])
        preview.portrait.click()
        self.app.processEvents()
        self.assertGreater(preview.height(), preview.width())
        self.assertIn("3열", preview.heading.text())
        preview.portrait.click()
        self.assertEqual(preview.size(), original)

    def test_file_import_export(self):
        path = self._make_config()
        dest = path.with_name("backup.json")
        dlg = editor.ButtonEditorDialog(path)
        dlg.label_edit.setText("테스트")
        with patch.object(QFileDialog, "getSaveFileName", return_value=(str(dest), "")):
            dlg._export_config()
        self.assertEqual(server.load_config(dest)["buttons"][0]["label"], "테스트")
        dlg._delete_button()
        with patch.object(QFileDialog, "getOpenFileName", return_value=(str(dest), "")), \
                patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            dlg._import_config()
        self.assertEqual(dlg.buttons[0]["label"], "테스트")
        self.assertEqual(server.load_config(path)["buttons"][0]["label"], "Claude")
        dlg.undo_btn.click()
        self.assertEqual(dlg.buttons[0]["label"], "Gemini")

    @patch.object(server, "warm_icons")
    def test_file_conflict(self, _warm):
        path = self._make_config()
        dlg = editor.ButtonEditorDialog(path)
        dlg.label_edit.setText("local")
        cfg = server.load_config(path)
        cfg["buttons"][0]["label"] = "external"
        server.save_config(path, cfg)

        def choose(text):
            box = QApplication.activeModalWidget()
            if text:
                next(b for b in box.buttons() if b.text() == text).click()
            else:
                box.reject()

        QTimer.singleShot(0, lambda: choose(None))
        dlg._save_and_close()
        self.assertEqual(server.load_config(path), cfg)
        self.assertEqual(dlg.label_edit.text(), "local")
        QTimer.singleShot(0, lambda: choose("다시 불러오기"))
        dlg._save_and_close()
        self.assertFalse(dlg._is_dirty())
        self.assertEqual(dlg.label_edit.text(), "external")
        cfg["buttons"][0]["label"] = "external 2"
        server.save_config(path, cfg)
        dlg.label_edit.setText("final")
        QTimer.singleShot(0, lambda: choose("덮어쓰기"))
        dlg._save_and_close()
        self.assertEqual(server.load_config(path)["buttons"][0]["label"], "final")

    @patch.object(server, "execute", return_value="ok")
    def test_local_trial_requires_click(self, execute):
        from editor.trial import TestDialog
        dlg = TestDialog({"type": "output", "value": ["example"], "label": "Test"}, {})
        execute.assert_not_called()
        dlg.finished_run.connect(lambda *_: dlg.accept())
        QTimer.singleShot(0, dlg.start.click)
        QTimer.singleShot(3000, dlg.reject)
        dlg.exec()
        execute.assert_called_once()
        self.assertEqual(dlg.detail.toPlainText(), "ok")

    def test_duplicate_and_delete(self):
        path = self._make_config()
        dlg = editor.ButtonEditorDialog(path)
        count = dlg.list_widget.count()
        dlg.list_widget.setCurrentRow(0)
        dlg._duplicate_button()
        self.assertEqual(dlg.list_widget.count(), count + 1)
        self.assertTrue(dlg.cfg["buttons"][1]["label"].endswith("복사"))
        dlg._delete_button()
        self.assertEqual(dlg.list_widget.count(), count)

    def test_validation_error_blocks_save(self):
        path = self._make_config()
        dlg = editor.ButtonEditorDialog(path)
        dlg._add_button()
        # value가 비어있는 상태
        with patch.object(editor.QMessageBox, "warning") as warn:
            dlg._save_and_close()
            warn.assert_called_once()
        # 원본 파일은 덮어쓰지 않음
        self.assertEqual(len(server.load_config(path)["buttons"]), 13)

    def test_all_presets_valid_for_macos_and_windows(self):
        import windows_actions

        mac_presets = editor.build_presets(windows=False)
        win_presets = editor.build_presets(windows=True)
        cat_names = [name for name, _ in mac_presets]
        for expected in ("CATIA", "SolidWorks", "FreeCAD", "Outlook", "Word", "Excel"):
            self.assertIn(expected, cat_names)

        with patch.object(server, "WINDOWS", False):
            for name, items in mac_presets:
                for item in items:
                    with self.subTest(os="macOS", category=name, label=item["label"]):
                        server.parse_key(item["value"])

        for name, items in win_presets:
            for item in items:
                with self.subTest(os="Windows", category=name, label=item["label"]):
                    windows_actions.parse_key(item["value"])

    def test_preset_picker_adds_checked_buttons(self):
        path = self._make_config()
        dlg = editor.ButtonEditorDialog(path)
        picker = editor.PresetPickerDialog(dlg)
        # SolidWorks 카테고리 선택 후 전체 선택
        sw_idx = [name for name, _ in picker.presets].index("SolidWorks")
        picker.cat_list.setCurrentRow(sw_idx)
        picker._set_all_in_cat(True)
        picker.new_row_first.setChecked(True)
        chosen = picker.selected_buttons()
        self.assertGreaterEqual(len(chosen), 10)
        self.assertTrue(chosen[0].get("newRow"))

        before = len(dlg.cfg["buttons"])
        dlg._add_preset_buttons(chosen)
        self.assertEqual(len(dlg.cfg["buttons"]), before + len(chosen))

        with patch.object(server, "warm_icons"):
            dlg._save_and_close()
        saved = server.load_config(path)
        self.assertEqual(len(saved["buttons"]), before + len(chosen))

    def test_preset_row_selection_survives_category_switch(self):
        from PySide6.QtTest import QTest
        picker = editor.PresetPickerDialog()
        self.addCleanup(picker.deleteLater)
        picker.show()
        self.app.processEvents()
        self.assertFalse(picker.add_btn.isEnabled())
        QTest.mouseClick(picker.checks[1], Qt.LeftButton)
        picker.checks[3].click()
        self.assertTrue(picker.add_btn.isEnabled())
        self.assertEqual(picker.selected_count.text(), "2개 선택됨")
        picker.cat_list.setCurrentRow(1)
        picker.select_all_btn.click()
        picker.clear_all_btn.click()
        picker.cat_list.setCurrentRow(0)
        self.assertEqual([i for i, box in enumerate(picker.checks) if box.isChecked()], [1, 3])
        self.assertEqual(picker.selected_buttons(), [picker.presets[0][1][i] for i in (1, 3)])
        picker.clear_all_btn.click()
        self.assertFalse(picker.add_btn.isEnabled())


if __name__ == "__main__":
    unittest.main()
