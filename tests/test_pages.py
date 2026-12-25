import json
import unittest
from unittest import mock

from base import WrapperCase
from fixtures import make_wrapper
from sikarugir_manager import controller, core, library, pages, recipes, snapshots


class FakeUi:
    def __init__(self):
        self.texts, self.choices, self.files = [], [], []
        self.answer = True
        self.copied = self.shown = None
        self.questions = []

    def ask_text(self, title, label, initial="", multiline=False):
        return self.texts.pop(0)

    def ask_choice(self, title, label, options):
        return self.choices.pop(0)

    def open_file(self, title, start, kind):
        return self.files.pop(0)

    def save_file(self, title, suggestion):
        return self.files.pop(0)

    def confirm(self, question):
        self.questions.append(question)
        return self.answer

    def copy_text(self, text):
        self.copied = text

    def show_ai(self, text):
        self.shown = text


class Case(WrapperCase):
    def setUp(self):
        super().setUp()
        self.ui = FakeUi()
        self.ctl = controller.Controller(str(self.wrapper.path), config=self.config)
        self.pages = {p.key: p for p in pages.build(self.ctl, self.ui)}

    def press(self, key, label, row=None):
        button = next(b for b in self.pages[key].buttons() if b.label == label)
        return button.run(row)


class Pages(Case):
    def test_every_page_renders_rows_without_a_wrapper(self):
        self.ctl.wrapper = self.ctl.status = None
        for page in self.pages.values():
            page.rows()
            page.buttons()

    def test_setup_shows_the_six_steps_with_status_text(self):
        rows = self.pages["setup"].rows()
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(r.text.startswith(("[OK]", "[Falta]", "[Aviso]")) for r in rows))

    def test_library_flow_folder_exe_notes_and_launch(self):
        exe = self.wrapper.prefix / "drive_c" / "Tool.exe"
        exe.write_text("")
        self.ui.files = [str(exe)]
        self.ui.choices = ["Utilidades"]
        self.press("library", "Añadir .exe…")
        row = self.pages["library"].rows()[0]
        self.assertIn("Utilidades", row.text)
        self.ui.texts = ["nota", "DXVK_HUD=1\n\nDXMT_X=a=b"]
        self.ui.choices = ["DXMT"]
        self.press("library", "Notas y variables…", row.id)
        self.assertIn("DXMT_X=a=b", self.pages["library"].detail(row.id))
        with mock.patch.object(core, "launch_exe") as launch:
            self.press("library", "Abrir o lanzar", row.id)
        self.assertEqual(launch.call_args.kwargs["env"], {"DXVK_HUD": "1", "DXMT_X": "a=b"})

    def test_cancelling_a_dialog_changes_nothing(self):
        self.ui.files = [""]
        self.assertIsNone(self.press("library", "Añadir .exe…"))
        self.ui.texts = [None]
        self.assertIsNone(self.press("snapshots", "Guardar snapshot…"))
        self.assertEqual(snapshots.SnapshotStore(self.config).list(self.wrapper), [])
        self.assertEqual(library.Library(self.config).items, [])

    def test_snapshot_and_restore_ask_first(self):
        self.ui.texts = ["punto"]
        self.press("snapshots", "Guardar snapshot…")
        row = self.pages["snapshots"].rows()[0]
        core.add_override(self.wrapper, "winmm", core.WineState())
        self.assertIn("winmm", self.pages["snapshots"].detail(row.id))
        self.ui.answer = False
        self.press("snapshots", "Restaurar", row.id)
        self.assertIn("winmm", self.wrapper.overrides())
        self.ui.answer = True
        self.press("snapshots", "Restaurar", row.id)
        self.assertNotIn("winmm", self.wrapper.overrides())

    def test_import_recipe_previews_applies_and_stores_env(self):
        path = self.base / "r.json"
        recipes.save(recipes.Recipe("R", env={core.LOG_ENV: "None"}, dll_overrides=["winmm"]), path)
        self.ui.files = [str(path)]
        self.press("recipes", "Importar receta…")
        self.assertIn("winmm", self.ui.questions[0])
        self.assertIn("winmm", self.wrapper.overrides())
        self.assertEqual(library.Library(self.config).env_for(self.wrapper.path), {core.LOG_ENV: "None"})

    def test_export_writes_a_loadable_recipe(self):
        target = self.base / "salida.json"
        self.ui.texts = ["Mi config", "desc"]
        self.ui.files = [str(target)]
        self.press("recipes", "Exportar la configuración actual…")
        self.assertEqual(recipes.load(target).name, "Mi config")

    def test_doctor_sends_full_report_to_ai_mode(self):
        self.press("doctor", "Diagnosticar")
        self.assertTrue(self.pages["doctor"].rows())
        self.press("doctor", "Enviar diagnóstico a Modo IA")
        self.assertIn("## Diagnóstico (Doctor)", self.ui.copied)
        self.assertIn("## Estado actual", self.ui.copied)
        self.assertEqual(self.ui.shown, self.ui.copied)

    def test_tools_launch_local_installer_through_official_launcher(self):
        self.ui.files = [str(self.base / "setup.exe")]
        with mock.patch.object(core, "launch_exe") as launch:
            self.press("tools", "Ejecutar un instalador .exe descargado…")
        self.assertEqual(launch.call_args.args[1], str(self.base / "setup.exe"))
        labels = [label for label, _ in self.pages["tools"].rows()[0].actions]
        self.assertIn("Abrir página oficial", labels)

    def test_show_in_finder_reveals_the_misplaced_wrapper(self):
        self.press("doctor", "Diagnosticar")
        row = next(r for r in self.pages["doctor"].rows() if r.id == "location")
        with mock.patch.object(core, "reveal_path") as reveal:
            row.actions[0][1]()
        self.assertEqual(reveal.call_args.args[0], self.wrapper.path)


if __name__ == "__main__":
    unittest.main()
