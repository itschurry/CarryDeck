"""외부 요청 없이 업데이트 확인, 오류 처리, 다시 확인과 예약을 검사합니다."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QSettings
from PySide6.QtNetwork import QNetworkReply
from PySide6.QtWidgets import QApplication, QWidget

import updates


class UpdateTests(unittest.TestCase):
    def test_stable_version(self):
        self.assertEqual(updates.release_version(b'{"tag_name":"v0.1.10"}'), "0.1.10")
        for data in (b'{"tag_name":"v1.2.3","draft":true}', b'{"tag_name":"v1.2.3","prerelease":true}',
                     b'{"tag_name":"v0.1.3-beta"}', b'{"tag_name":"build-70d8f3f"}',
                     b'{"tag_name":"v1.2.3/other"}', b'{"tag_name":null}', b'[]', b'invalid'):
            with self.subTest(data=data), self.assertRaises(ValueError):
                updates.release_version(data)

    def test_numeric_order_and_development_versions(self):
        self.assertTrue(updates.is_newer("0.1.10", "0.1.9+3"))
        self.assertTrue(updates.is_newer("1.0.0", "0.10.99"))
        self.assertFalse(updates.is_newer("0.1.0", "0.1.0"))
        self.assertFalse(updates.is_newer("0.1.0", "0.1.0+4"))
        self.assertFalse(updates.is_newer("0.1.9", "0.1.10"))


class DialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.addCleanup(self.app.setApplicationVersion, self.app.applicationVersion())
        self.app.setApplicationVersion("0.1.9")
        self.parent = QWidget()
        self.addCleanup(self.parent.deleteLater)
        self.ini = str(Path(self.enterContext(tempfile.TemporaryDirectory())) / "settings.ini")
        self.dialog = updates.UpdateDialog(QSettings(self.ini, QSettings.IniFormat), self.parent)
        self.addCleanup(self.dialog.close)
        self.get = Mock()
        self.dialog.network.get = self.get
        self.versions = []
        self.dialog.available.connect(self.versions.append)

    def respond(self, status=200, tag="v0.1.10", data=None):
        reply = self.get.return_value
        reply.attribute.return_value = status
        reply.error.return_value = QNetworkReply.NetworkError.NoError
        reply.readAll.return_value = data if data is not None else json.dumps({
            "tag_name": tag, "html_url": "https://example.invalid/",
        }).encode()
        reply.finished.connect.call_args.args[0]()

    def test_manual_check_refreshes_and_only_opens_official_release(self):
        self.dialog.show_check()
        self.dialog.check()
        self.get.assert_called_once()
        request = self.get.call_args.args[0]
        self.assertEqual(request.url().toString(), updates.API_URL)
        self.assertFalse(request.hasRawHeader("Authorization"))
        self.respond()
        self.assertEqual(self.versions, ["0.1.10"])
        self.assertTrue(self.dialog.timer.isActive())
        self.assertEqual(self.dialog.timer.interval(), updates.INTERVAL)
        with patch("updates.QDesktopServices.openUrl", return_value=True) as launch:
            self.dialog.page.click()
            self.assertEqual(launch.call_args.args[0].toString(), updates.RELEASES + "/tag/v0.1.10")
        self.dialog.close()
        self.dialog.show_check()
        self.assertEqual(self.get.call_count, 2)
        self.respond(tag="v0.1.9")
        self.assertEqual(self.versions[-1], "")
        self.assertIn("최신 버전", self.dialog.heading.text())

    def test_automatic_checks_can_be_disabled(self):
        self.assertEqual(self.dialog.timer.interval(), updates.FIRST_CHECK)
        self.assertTrue(self.dialog.timer.isActive())
        self.dialog.timer.timeout.emit()
        self.assertFalse(self.dialog.isVisible())
        self.dialog.auto.click()
        self.respond()
        self.assertFalse(self.dialog.timer.isActive())
        self.dialog.show_check()
        self.respond()
        self.assertFalse(self.dialog.timer.isActive())
        again = updates.UpdateDialog(QSettings(self.ini, QSettings.IniFormat), self.parent)
        self.assertFalse(again.timer.isActive())
        self.assertFalse(again.auto.isChecked())
        again.auto.click()
        self.assertTrue(again.timer.isActive())
        again.timer.stop()

    def test_automatic_then_manual_check_fits_result_and_error(self):
        from desktop import STYLE
        self.parent.setStyleSheet(STYLE)
        self.dialog.check()
        self.respond()
        self.dialog.show_check()
        for status in (200, 500):
            self.dialog.check()
            self.app.processEvents()
            self.respond(status=status)
            self.app.processEvents()
            details = self.dialog.details
            self.assertGreaterEqual(details.height(), details.heightForWidth(details.width()))
            for button in (self.dialog.page, self.dialog.retry):
                self.assertGreaterEqual(button.height(), button.sizeHint().height())

    def test_failure_is_not_reported_as_current(self):
        for status in (None, 403, 429, 500, 200):
            with self.subTest(status=status):
                self.dialog.check()
                self.respond(status=status, data=b'{}')
                self.assertIn("못했습니다", self.dialog.heading.text())
                self.assertTrue(self.dialog.retry.isEnabled())
                self.assertEqual(self.dialog.url, updates.RELEASES)
        self.assertEqual(self.versions, [])
        self.dialog.retry.click()
        self.respond()
        self.assertEqual(self.versions, ["0.1.10"])
