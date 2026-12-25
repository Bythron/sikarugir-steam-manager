import importlib.util
import os
import tempfile
import unittest

import fixtures

HAS_QT = importlib.util.find_spec("PyQt6") is not None


@unittest.skipUnless(HAS_QT, "PyQt6 no instalado")
class QtCheckbox(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from PyQt6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from sikarugir_manager import controller, ui_qt
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.controller = controller.Controller(str(fixtures.make_wrapper(tmp.name)))
        self.window = ui_qt.Window(self.controller)
        self.addCleanup(self.window.deleteLater)

    def test_toggle_from_accessibility_writes_the_registry(self):
        # VoiceOver y Computer Use usan toggle(), que no emite clicked.
        self.window.hwaccel.toggle()
        self.assertTrue(self.controller.wrapper.hwaccel_disabled())
        self.assertTrue(self.window.hwaccel.isChecked())

    def test_refreshing_the_view_never_writes(self):
        backup = self.controller.wrapper.prefix / "user.reg.bak"
        self.window.refresh()
        self.window.refresh()
        self.assertFalse(backup.exists())
