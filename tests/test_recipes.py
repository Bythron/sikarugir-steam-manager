import json
import unittest

from base import BUSY, IDLE, ROOT, WrapperCase
from sikarugir_manager import core, recipes, snapshots


def data(**extra):
    base = {"format": recipes.FORMAT, "version": 1, "name": "Prueba"}
    base.update(extra)
    return base


class Validation(unittest.TestCase):
    def test_minimal_recipe(self):
        recipe = recipes.parse(data())
        self.assertEqual((recipe.backend, recipe.disable_hw_acceleration, recipe.dll_overrides, recipe.env),
                         (None, None, [], {}))

    def test_rejects_bad_documents(self):
        for bad in [[], {"name": "x"}, data(version=2), data(name=""), data(extra=1), data(backend="Vulkan"),
                    data(disable_hw_acceleration="si"), data(dll_overrides="winmm"),
                    data(dll_overrides=["a\nb"]), data(env={"A B": "1"}), data(env={"A": "x\ny"}),
                    data(env={"A": 1})]:
            with self.assertRaises(core.ManagerError, msg=repr(bad)):
                recipes.parse(bad)

    def test_rejects_variables_that_can_run_code(self):
        for name in ["DYLD_INSERT_LIBRARIES", "PATH", "LD_PRELOAD", "WINEDLLPATH", "WINEPREFIX",
                     "BASH_ENV", "HOME", "PYTHONPATH", "DOTNET_STARTUP_HOOKS", "CX_ROOT"]:
            with self.assertRaises(core.ManagerError, msg=name):
                recipes.parse(data(env={name: "x"}))

    def test_bundled_examples_are_valid(self):
        names = sorted(p.name for p in (ROOT / "recipes").glob("*.json"))
        self.assertEqual(names, ["dotnet-wpf-app.json", "gamepad-overrides.json",
                                 "rockstar-launcher.json", "steam-default.json"])
        for path in (ROOT / "recipes").glob("*.json"):
            recipes.load(path)
        wpf = recipes.load(ROOT / "recipes" / "dotnet-wpf-app.json")
        self.assertTrue(wpf.disable_hw_acceleration)
        self.assertEqual(wpf.env, {core.LOG_ENV: "None"})


class Apply(WrapperCase):
    def recipe(self):
        return recipes.parse(data(disable_hw_acceleration=True, dll_overrides=["winmm", "XInput1_4.dll"]))

    def apply(self, recipe, state=IDLE):
        return recipes.apply(self.wrapper, recipe, snapshots.SnapshotStore(self.config), state=state)

    def test_applies_everything_after_taking_a_snapshot(self):
        original = self.reg()
        snap = self.apply(self.recipe())
        self.assertTrue(self.wrapper.hwaccel_disabled())
        self.assertEqual(self.wrapper.overrides()["winmm"], "native,builtin")
        self.assertEqual(self.wrapper.overrides()["xinput1_4"], "native,builtin")
        self.assertEqual(snap.path.read_bytes().decode("latin-1"), original)
        self.assertEqual((self.wrapper.prefix / "user.reg.bak").read_bytes().decode("latin-1"), original)

    def test_blocked_while_wineserver_runs_and_leaves_no_snapshot(self):
        before = self.reg()
        with self.assertRaises(core.WineRunningError):
            self.apply(self.recipe(), state=BUSY)
        self.assertEqual(self.reg(), before)
        self.assertEqual(snapshots.SnapshotStore(self.config).list(self.wrapper), [])

    def test_nothing_to_change_means_no_snapshot(self):
        self.apply(self.recipe())
        self.assertIsNone(self.apply(self.recipe()))

    def test_export_skips_runtime_noise_and_round_trips(self):
        for name in ["winmm", "msvcp140", "d3dx9_30"]:
            core.add_override(self.wrapper, name, IDLE)
        core.set_hwaccel_disabled(self.wrapper, True, IDLE)
        recipe = recipes.export(self.wrapper, "Mía", "desc", env={core.LOG_ENV: "None"})
        self.assertEqual(recipe.dll_overrides, ["winmm"])
        self.assertTrue(recipe.disable_hw_acceleration)
        path = self.base / "mia.json"
        recipes.save(recipe, path)
        self.assertEqual(recipes.load(path), recipe)
        self.assertNotIn(str(self.base), path.read_text())
        self.assertEqual(json.loads(path.read_text())["format"], recipes.FORMAT)


class Limits(unittest.TestCase):
    def test_oversized_texts_are_rejected(self):
        base = {"format": recipes.FORMAT, "version": 1, "name": "x"}
        for extra in ({"name": "n" * 81}, {"description": "d" * 501}, {"dll_overrides": ["a%d" % i for i in range(65)]}):
            with self.assertRaises(core.ManagerError):
                recipes.parse(dict(base, **extra))


if __name__ == "__main__":
    unittest.main()
