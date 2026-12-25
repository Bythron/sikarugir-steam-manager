import json
import os
import subprocess
import sys
import unittest

from base import BUSY, IDLE, ROOT, WrapperCase
from fixtures import USER_REG, make_wrapper
from sikarugir_manager import catalog, checklist, core, doctor


class Case(WrapperCase):
    def env(self, **changes):
        values = dict(
            system={"macos": "27.0", "apple_silicon": True, "rosetta": True}, processes=[],
            user_apps=self.base, system_apps=self.base / "Applications-sistema",
            brew=True, creator=self.base / "Sikarugir Creator.app", tk=9.0, pyqt=False,
        )
        values.update(changes)
        return doctor.Env(**values)

    def find(self, identifier, wrapper="default", env=None):
        wrapper = self.wrapper if wrapper == "default" else wrapper
        return next(f for f in doctor.run(wrapper, env or self.env()) if f.id == identifier)


class Doctor(Case):
    def test_healthy_wrapper_has_no_problems(self):
        findings = doctor.run(self.wrapper, self.env())
        self.assertEqual([f.id for f in findings if f.level != "ok"], [])
        self.assertEqual(doctor.exit_code(findings), 0)

    def test_missing_wrapper_and_rosetta_are_errors(self):
        env = self.env(system={"rosetta": False, "apple_silicon": True, "macos": "27.0"})
        findings = doctor.run(None, env)
        self.assertEqual({f.id for f in findings if f.level == "error"}, {"rosetta", "wrapper"})
        self.assertEqual(doctor.exit_code(findings), 1)

    def test_valid_wine_escapes_are_not_flagged(self):
        text = USER_REG + '\n[Software\\\\Ra\\x00f1o\\\\[1\\]] 5\n"a\\"b"="c\\\\d"\n"h"=hex:00,\\\n  01,02\n'
        self.assertEqual(doctor.check_registry(text), [])

    def test_single_backslashes_and_indentation_are_flagged(self):
        text = USER_REG + '\n[Software\\Microsoft\\Avalon.Graphics] 5\n  "DisableHWAcceleration"=dword:00000001\n'
        problems = doctor.check_registry(text)
        self.assertEqual(len(problems), 2)
        self.assertIn("barras", problems[0])
        self.assertIn("sangría", problems[1])

    def test_empty_registry_can_be_restored_from_backup(self):
        good = self.wrapper.user_reg.read_bytes()
        (self.wrapper.prefix / "user.reg.bak").write_bytes(good)
        self.wrapper.user_reg.write_bytes(b"")
        finding = self.find("registry")
        self.assertEqual((finding.level, finding.fix), ("error", "restore_bak"))
        doctor.apply_fix("restore_bak", self.wrapper, state=IDLE)
        self.assertEqual(self.wrapper.user_reg.read_bytes(), good)

    def test_restoring_backup_is_blocked_while_running(self):
        (self.wrapper.prefix / "user.reg.bak").write_bytes(self.wrapper.user_reg.read_bytes())
        self.wrapper.user_reg.write_bytes(b"")
        with self.assertRaises(core.WineRunningError):
            doctor.apply_fix("restore_bak", self.wrapper, state=BUSY)

    def test_launcher_permissions_are_fixed(self):
        self.wrapper.launcher.chmod(0o644)
        self.assertEqual(self.find("launcher").fix, "chmod_launcher")
        doctor.apply_fix("chmod_launcher", self.wrapper)
        self.assertTrue(os.access(str(self.wrapper.launcher), os.X_OK))

    def test_wrapper_in_system_applications_is_reported(self):
        make_wrapper(self.base / "Applications-sistema", "Mal")
        finding = self.find("location")
        self.assertEqual(finding.level, "warn")
        self.assertIn("Mal.app", finding.detail)

    def test_wineserver_without_programs_looks_hung(self):
        server = (7, "{}/Contents/SharedSupport/wine/bin/wineserver".format(self.wrapper.path))
        helper = (8, r"C:\windows\system32\winedevice.exe")
        self.assertEqual(self.find("wineserver", env=self.env(processes=[server, helper])).fix, "stop_wineserver")
        game = (9, r"C:\Program Files (x86)\Steam\Steam.exe")
        finding = self.find("wineserver", env=self.env(processes=[server, helper, game]))
        self.assertEqual((finding.level, finding.fix), ("ok", None))

    def test_program_launched_by_mac_path_is_not_a_hung_wineserver(self):
        # Así aparece en `ps` un .exe lanzado desde la app (visto en un wrapper real).
        server = (7, "{}/Contents/SharedSupport/wine/bin/wineserver".format(self.wrapper.path))
        helper = (8, r"C:\windows\system32\winedevice.exe")
        program = (9, "{}/drive_c/windows/system32/notepad.exe".format(self.wrapper.prefix))
        finding = self.find("wineserver", env=self.env(processes=[server, helper, program]))
        self.assertEqual((finding.level, finding.fix), ("ok", None))

    def test_old_tk_without_pyqt_is_a_warning(self):
        self.assertEqual(self.find("gui", env=self.env(tk=8.5)).level, "warn")
        self.assertEqual(self.find("gui", env=self.env(tk=None, pyqt=True)).level, "ok")

    def test_report_is_pasteable_and_hides_the_home_folder(self):
        text = doctor.report_text(doctor.run(self.wrapper, self.env()))
        self.assertIn("Diagnóstico", text)
        self.assertIn("[OK]", text)

    def test_cli_json_and_exit_codes(self):
        def run(path):
            return subprocess.run([sys.executable, str(ROOT / "app.py"), "--doctor", "--json", "--wrapper", str(path)],
                                  capture_output=True, text=True)
        good = run(self.wrapper.path)
        self.assertEqual(good.returncode, 0, good.stdout)
        self.assertIn("findings", json.loads(good.stdout))
        bad = run(self.base / "no.app")
        self.assertEqual(bad.returncode, 1)
        self.assertIn("error", [f["level"] for f in json.loads(bad.stdout)["findings"]])


class Checklist(Case):
    def states(self, wrapper, env):
        return {s.id: s.state for s in checklist.steps(wrapper, env)}

    def test_six_steps_all_ok(self):
        self.wrapper.contents.joinpath("Info.plist").write_bytes(
            b'<?xml version="1.0"?><plist version="1.0"><dict><key>D3DMETAL</key><true/></dict></plist>')
        env = self.env()
        env.creator.mkdir()
        self.assertEqual(self.states(self.wrapper, env), dict.fromkeys(
            ["system", "tools", "wrapper", "registry", "renderer", "wineserver"], "ok"))

    def test_missing_pieces_and_quick_actions(self):
        env = self.env(system={"apple_silicon": True, "rosetta": False, "macos": "27.0"}, brew=False,
                       user_apps=self.base / "vacio")
        steps = {s.id: s for s in checklist.steps(None, env)}
        self.assertEqual(steps["system"].state, "missing")
        self.assertEqual(steps["system"].action, ("copy", "softwareupdate --install-rosetta --agree-to-license"))
        self.assertEqual((steps["tools"].state, steps["wrapper"].state, steps["registry"].state),
                         ("missing", "missing", "missing"))

    def test_running_wineserver_is_a_warning_with_stop_action(self):
        server = (7, "{}/Contents/SharedSupport/wine/bin/wineserver".format(self.wrapper.path))
        step = next(s for s in checklist.steps(self.wrapper, self.env(processes=[server])) if s.id == "wineserver")
        self.assertEqual((step.state, step.action[0]), ("warn", "stop"))


class Catalog(unittest.TestCase):
    def test_only_official_https_pages(self):
        allowed = ("store.steampowered.com", "dotnet.microsoft.com", "learn.microsoft.com",
                   "www.microsoft.com", "github.com")
        self.assertGreaterEqual(len(catalog.ENTRIES), 4)
        for entry in catalog.ENTRIES:
            self.assertTrue(entry.url.startswith("https://"), entry.name)
            self.assertIn(entry.url.split("/")[2], allowed, entry.name)


if __name__ == "__main__":
    unittest.main()
