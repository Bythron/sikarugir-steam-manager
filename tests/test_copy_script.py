import subprocess
import tempfile
import unittest
from pathlib import Path

import fixtures

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "copy_game_from_crossover.sh"
STEAM = Path("drive_c") / "Program Files (x86)" / "Steam" / "steamapps"


def manifest(installdir):
    return '"AppState"\n{{\n\t"appid"\t\t"42"\n\t"name"\t\t"Juego de Prueba"\n\t"StateFlags"\t\t"4"\n' \
           '\t"installdir"\t\t"{}"\n}}\n'.format(installdir)


class CopyScript(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.bottles = base / "Bot tles"
        self.apps = base / "Apps con espacio"
        self.source = self.bottles / "Steam" / STEAM
        (self.source / "common" / "Mi Juego" / "data").mkdir(parents=True)
        (self.source / "common" / "Mi Juego" / "data" / "a.bin").write_bytes(b"x" * 2048)
        (self.source / "appmanifest_42.acf").write_text(manifest("Mi Juego"))
        wrapper = fixtures.make_wrapper(self.apps)
        self.dest = wrapper / "Contents" / "SharedSupport" / "prefix" / STEAM
        self.dest.mkdir(parents=True)

    def run_script(self, answers):
        env = {"PATH": "/usr/bin:/bin:/usr/sbin", "HOME": self.tmp.name,
               "CROSSOVER_BOTTLES": str(self.bottles), "WRAPPERS_DIR": str(self.apps)}
        return subprocess.run(["/bin/bash", str(SCRIPT)], input=answers, env=env,
                              capture_output=True, text=True, timeout=60)

    def test_copies_game_then_manifest(self):
        result = self.run_script("1\ns\n")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((self.dest / "common" / "Mi Juego" / "data" / "a.bin").stat().st_size, 2048)
        self.assertEqual((self.dest / "appmanifest_42.acf").read_text(), manifest("Mi Juego"))
        self.assertEqual([p.name for p in (self.dest / "common").iterdir()], ["Mi Juego"])

    def test_nothing_changes_without_confirmation(self):
        for answers in ("q\n", "1\nn\n", ""):
            self.run_script(answers)
            self.assertFalse((self.dest / "appmanifest_42.acf").exists(), repr(answers))
            self.assertFalse((self.dest / "common" / "Mi Juego").exists(), repr(answers))

    def test_never_overwrites_an_existing_game(self):
        existing = self.dest / "common" / "Mi Juego"
        existing.mkdir(parents=True)
        (existing / "save.dat").write_text("mio")
        result = self.run_script("1\ns\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((existing / "save.dat").read_text(), "mio")
        self.assertFalse((existing / "data").exists())

    def test_rejects_manifest_that_points_outside_common(self):
        (self.source / "appmanifest_42.acf").write_text(manifest(".."))
        result = self.run_script("1\ns\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.dest / "appmanifest_42.acf").exists())


if __name__ == "__main__":
    unittest.main()
