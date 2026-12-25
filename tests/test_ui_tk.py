import tempfile
import unittest

import fixtures

try:
    import tkinter
    HAS_TK = tkinter.TkVersion >= 8.6
except ImportError:
    HAS_TK = False


@unittest.skipUnless(HAS_TK, "Tk 8.6+ no disponible")
class TkControls(unittest.TestCase):
    def setUp(self):
        from sikarugir_manager import controller, ui_tk
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.controller = controller.Controller(str(fixtures.make_wrapper(tmp.name)), config=tmp.name + "/config")
        self.root = tkinter.Tk()
        self.addCleanup(self.root.destroy)
        self.window = ui_tk.Window(self.root, self.controller)
        self.root.update()

    def test_checkbox_writes_and_reverts_the_registry(self):
        self.window.hwaccel_check.invoke()
        self.assertTrue(self.controller.wrapper.hwaccel_disabled())
        self.window.hwaccel_check.invoke()
        self.assertFalse(self.controller.wrapper.hwaccel_disabled())

    def test_add_button_path_stores_override_and_lists_it(self):
        self.window.dll.insert(0, "wsock32")
        self.window.add_override()
        self.assertIn("wsock32", self.controller.wrapper.overrides())
        self.assertIn("wsock32  =  native,builtin", self.window.listbox.get(0, "end"))
        self.assertEqual(self.window.dll.get(), "")

    def test_ai_tab_fills_and_copies_context(self):
        self.window.generate(True)
        self.assertIn("Computer Use", self.window.ai_box.get("1.0", "end"))

    def test_all_tabs_exist_in_order(self):
        tabs = self.window.tabs
        self.assertEqual([tabs.tab(i, "text") for i in tabs.tabs()], [
            "Setup", "Biblioteca", "Registro", "Snapshots", "Recetas", "Acciones", "Doctor", "Herramientas",
            "Modo IA"])

    def test_setup_cards_and_recipe_detail_render(self):
        self.assertEqual(len(self.window.pages["setup"].cards), 6)
        page = self.window.pages["recipes"]
        self.window.tabs.select(page)
        self.root.update()
        page.list.selection_set(0)
        page.show_detail()
        self.assertIn("DisableHWAcceleration", page.detail.get("1.0", "end"))

    def test_show_ai_switches_tab_and_fills_text(self):
        self.window.show_ai("informe")
        self.assertEqual(self.window.ai_box.get("1.0", "end").strip(), "informe")
        self.assertEqual(self.window.tabs.tab(self.window.tabs.select(), "text"), "Modo IA")
