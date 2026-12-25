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
        self.controller = controller.Controller(str(fixtures.make_wrapper(tmp.name)), config=tmp.name + "/config")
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

    def test_all_tabs_exist_in_order(self):
        tabs = self.window.tabs
        self.assertEqual([tabs.tabText(i) for i in range(tabs.count())], [
            "Setup", "Biblioteca", "Registro", "Snapshots", "Recetas", "Acciones", "Doctor", "Herramientas",
            "Modo IA (Copiar contexto)"])

    def test_cards_expose_accessible_button_names(self):
        from PyQt6.QtWidgets import QPushButton
        page = self.window.pages["tools"]
        self.window.tabs.setCurrentWidget(page)
        names = [b.accessibleName() for b in page.findChildren(QPushButton)]
        # Nombre corto (acción + elemento): VoiceOver y Computer Use lo leen entero.
        self.assertIn("Abrir página oficial Steam", names)

    def test_selecting_a_recipe_shows_its_detail(self):
        page = self.window.pages["recipes"]
        self.window.tabs.setCurrentWidget(page)
        page.list.setCurrentRow(0)
        self.assertIn("DisableHWAcceleration", page.detail.toPlainText())
        self.assertEqual(page.list.accessibleName(), "Recetas")

    def test_show_ai_switches_tab_and_fills_text(self):
        self.window.show_ai("informe")
        self.assertEqual(self.window.ai_text.toPlainText(), "informe")
        self.assertEqual(self.window.tabs.tabText(self.window.tabs.currentIndex()), "Modo IA (Copiar contexto)")

    def test_accessible_names_stay_short(self):
        from PyQt6.QtWidgets import QPushButton
        for key in ("setup", "tools"):
            page = self.window.pages[key]
            self.window.tabs.setCurrentWidget(page)
            for widget in page.findChildren(QPushButton):
                self.assertLessEqual(len(widget.accessibleName()), 40, widget.accessibleName())

    def test_buttons_never_act_on_a_row_that_is_not_highlighted(self):
        from PyQt6.QtCore import QItemSelectionModel
        page = self.window.pages["recipes"]
        self.window.tabs.setCurrentWidget(page)
        page.list.setCurrentRow(0, QItemSelectionModel.SelectionFlag.NoUpdate)  # lo que hace Qt al dar foco
        self.assertIsNone(page.selected())
        self.assertEqual(page.detail.toPlainText(), "")
        page.list.setCurrentRow(0)
        self.assertIsNotNone(page.selected())

    def test_confirmation_never_renders_html_from_a_recipe(self):
        from PyQt6.QtCore import Qt
        box = self.window.confirm_box("<b>receta</b>")
        self.assertEqual(box.textFormat(), Qt.TextFormat.PlainText)
