import json
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import app  # noqa: E402
from fixtures import make_wrapper  # noqa: E402
from sikarugir_manager import ai, core  # noqa: E402

IDLE = core.WineState()
BUSY = core.WineState(own_pids=[123])


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.wrapper = core.Wrapper(make_wrapper(self.base))

    def reg(self):
        return self.wrapper.user_reg.read_bytes().decode("latin-1")


class Detection(Base):
    def test_find_wrappers_only_returns_apps_with_user_reg(self):
        (self.base / "Otra.app" / "Contents").mkdir(parents=True)
        self.assertEqual(core.find_wrappers(self.base), [self.wrapper.path])

    def test_find_wrappers_on_missing_folder_is_empty(self):
        self.assertEqual(core.find_wrappers(self.base / "nada"), [])

    def test_active_user_comes_from_registry_and_skips_public(self):
        self.assertEqual(self.wrapper.users(), ["Sikarugir", "jugadora"])
        self.assertEqual(self.wrapper.active_user(), "jugadora")

    def test_active_user_without_registry_hint_skips_placeholder(self):
        wrapper = core.Wrapper(make_wrapper(self.base, "B", reg="WINE REGISTRY Version 2\n"))
        self.assertEqual(wrapper.active_user(), "jugadora")

    def test_wineserver_is_attributed_to_its_own_wrapper(self):
        procs = [
            (10, "{}/Contents/SharedSupport/wine/bin/wineserver".format(self.wrapper.path)),
            (11, "/Applications/CrossOver.app/Contents/SharedSupport/CrossOver/bin/wineserver"),
            (12, "pkill -f wineserver"),
            (13, r"C:\Program Files (x86)\Steam\Steam.exe -silent"),
        ]
        state = core.wine_state(self.wrapper, procs, cwd_of=lambda pid: "")
        self.assertEqual((state.own_pids, state.other_pids), ([10], [11]))
        self.assertTrue(state.steam_running)

    def test_wineserver_with_relative_path_is_matched_by_server_dir(self):
        cwd = "/private/tmp/.wine-501/" + self.wrapper.server_dir_name()
        state = core.wine_state(self.wrapper, [(20, "wineserver")], cwd_of=lambda pid: cwd)
        self.assertEqual(state.own_pids, [20])


class Registry(Base):
    def test_enable_hwaccel_flag_creates_section_and_backup(self):
        before = self.reg()
        self.assertFalse(self.wrapper.hwaccel_disabled())
        core.set_hwaccel_disabled(self.wrapper, True, IDLE)
        self.assertTrue(self.wrapper.hwaccel_disabled())
        self.assertIn(r"[Software\\Microsoft\\Avalon.Graphics]", self.reg())
        self.assertIn('"DisableHWAcceleration"=dword:00000001', self.reg())
        self.assertEqual((self.wrapper.prefix / "user.reg.bak").read_bytes().decode("latin-1"), before)

    def test_disable_flag_removes_only_that_value(self):
        core.set_hwaccel_disabled(self.wrapper, True, IDLE)
        core.set_hwaccel_disabled(self.wrapper, False, IDLE)
        self.assertNotIn("DisableHWAcceleration", self.reg())
        self.assertIn('"atl100"="native,builtin"', self.reg())

    def test_add_and_remove_override(self):
        core.add_override(self.wrapper, "WinMM.dll", IDLE)
        self.assertEqual(self.wrapper.overrides()["winmm"], "native,builtin")
        core.remove_override(self.wrapper, "winmm", IDLE)
        self.assertNotIn("winmm", self.wrapper.overrides())
        self.assertEqual(self.wrapper.overrides(), {"atl100": "native,builtin", "d3d11": "builtin"})

    def test_adding_existing_override_replaces_it_without_duplicating(self):
        core.add_override(self.wrapper, "D3D11", IDLE)
        self.assertEqual(self.reg().lower().count('"d3d11"='), 1)
        self.assertEqual(self.wrapper.overrides()["d3d11"], "native,builtin")

    def test_new_value_stays_inside_its_section(self):
        core.add_override(self.wrapper, "dwmapi", IDLE)
        text = self.reg()
        self.assertLess(text.index('"dwmapi"'), text.index("[Volatile Environment]"))

    def test_rejects_names_that_could_inject_registry_lines(self):
        for bad in ["", "a\"b", "x\n[Evil]", "../x", "a=b", "a b"]:
            with self.assertRaises(core.ManagerError, msg=repr(bad)):
                core.add_override(self.wrapper, bad, IDLE)

    def test_refuses_to_write_while_wineserver_runs(self):
        before = self.reg()
        with self.assertRaises(core.WineRunningError):
            core.add_override(self.wrapper, "winmm", BUSY)
        self.assertEqual(self.reg(), before)
        self.assertFalse((self.wrapper.prefix / "user.reg.bak").exists())

    def test_older_backup_is_never_overwritten(self):
        original = self.reg()
        core.add_override(self.wrapper, "winmm", IDLE)
        core.add_override(self.wrapper, "wsock32", IDLE)
        backups = sorted(self.wrapper.prefix.glob("user*.bak"))
        self.assertEqual(len(backups), 2)
        self.assertIn(original, [b.read_bytes().decode("latin-1") for b in backups])

    def test_non_ascii_bytes_survive_an_edit(self):
        with self.wrapper.user_reg.open("ab") as handle:
            handle.write(b'\n[Raro] 1\n"x"="\xf1\xff"\n')
        core.add_override(self.wrapper, "winmm", IDLE)
        self.assertIn(b'"x"="\xf1\xff"', self.wrapper.user_reg.read_bytes())


class Actions(Base):
    def test_command_file_quotes_awkward_paths(self):
        exe = self.base / "Juegos de O'Brien" / "run $(touch pwned).exe"
        exe.parent.mkdir()
        exe.write_text("")
        launcher = self.wrapper.launcher
        launcher.write_text('#!/bin/sh\nprintf "%s|%s" "$1" "$Logging__EventLog__LogLevel__Default" > "{}"\n'.format(self.base / "out"))
        launcher.chmod(0o755)
        command = core.write_command_file(self.wrapper, exe, self.base)
        subprocess.run([str(command)], check=True, cwd=str(self.base), capture_output=True)
        self.assertEqual((self.base / "out").read_text(), "{}|None".format(exe))
        self.assertFalse((self.base / "pwned").exists())

    def test_command_file_is_not_overwritten_silently(self):
        exe = self.base / "a.exe"
        exe.write_text("")
        core.write_command_file(self.wrapper, exe, self.base)
        with self.assertRaises(FileExistsError):
            core.write_command_file(self.wrapper, exe, self.base)
        core.write_command_file(self.wrapper, exe, self.base, overwrite=True)


class StopWineserver(Base):
    def test_stops_only_the_wineserver_of_this_wrapper(self):
        # Wineserver falso que ignora -k: obliga a pasar al SIGTERM de reserva.
        fake = self.wrapper.wineserver
        fake.parent.mkdir(parents=True)
        fake.write_text('#!/bin/sh\n[ "$1" = "-k" ] && exit 0\nwhile :; do sleep 0.2; done\n')
        fake.chmod(0o755)
        process = subprocess.Popen([str(fake)])
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        self.assertTrue(core.wine_state(self.wrapper).running)
        self.assertIn("SIGTERM", core.stop_wineserver(self.wrapper, timeout=3))
        self.assertFalse(core.wine_state(self.wrapper).running)
        self.assertEqual(core.stop_wineserver(self.wrapper), "wineserver ya estaba detenido.")


    def test_dash_k_can_load_the_wrapper_libraries(self):
        # Suelto, el wineserver real muere con «Library not loaded: libinotify» y -k no hace nada.
        fake = self.wrapper.wineserver
        fake.parent.mkdir(parents=True)
        fake.write_text("")
        fake.chmod(0o755)
        states = [core.WineState(own_pids=[1])]
        with mock.patch.object(core, "wine_state", lambda *_: states.pop() if states else core.WineState()), \
                mock.patch.object(core.subprocess, "run") as run:
            self.assertEqual(core.stop_wineserver(self.wrapper), "wineserver detenido.")
        env = run.call_args.kwargs["env"]
        folders = env["DYLD_FALLBACK_LIBRARY_PATH"].split(":")
        self.assertIn(str(self.wrapper.contents / "Frameworks"), folders)
        self.assertIn(str(self.wrapper.contents / "SharedSupport" / "wine" / "lib"), folders)
        self.assertEqual(env["WINEPREFIX"], str(self.wrapper.prefix))


class Reports(Base):
    def test_status_reports_registry_and_processes(self):
        core.set_hwaccel_disabled(self.wrapper, True, IDLE)
        status = core.status(self.wrapper, BUSY)
        self.assertEqual(status["active_user"], "jugadora")
        self.assertTrue(status["wineserver_running"])
        self.assertTrue(status["disable_hw_acceleration"])
        self.assertIn("atl100", status["dll_overrides"])
        json.dumps(status)

    def test_ai_context_warns_to_close_wineserver(self):
        text = ai.context(core.status(self.wrapper, BUSY))
        self.assertIn("wineserver: ACTIVO", text)
        self.assertIn("No edites user.reg", text)

    def test_ai_context_when_idle_and_no_home_path_leak(self):
        status = core.status(self.wrapper, IDLE)
        status["wrapper"] = str(Path.home() / "Applications" / "X.app")
        text = ai.context(status)
        self.assertIn("wineserver: detenido", text)
        self.assertNotIn(str(Path.home()), text)

    def test_computer_use_prompt_has_verification_steps(self):
        text = ai.computer_use_prompt(core.status(self.wrapper, IDLE))
        self.assertIn("Verifica", text)
        self.assertIn("Contents/MacOS/Sikarugir", text)

    def test_summary_counts_runtime_dlls_instead_of_listing_them(self):
        status = core.status(self.wrapper, IDLE)
        status["dll_overrides"] = {"d3dx9_30": "native,builtin", "xaudio2_7": "native", "winmm": "native,builtin"}
        line = next(l for l in ai.summary(status).splitlines() if l.startswith("DllOverrides"))
        self.assertEqual(line, "DllOverrides: winmm=native,builtin (+2 de runtimes de Visual C++/DirectX)")

    def test_cli_status_json_runs_without_gui(self):
        out = subprocess.run(
            [sys.executable, str(ROOT / "app.py"), "--status", "--json", "--wrapper", str(self.wrapper.path)],
            capture_output=True, text=True, check=True,
        ).stdout
        self.assertEqual(json.loads(out)["active_user"], "jugadora")

    def test_cli_status_without_wrapper_exits_2(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "app.py"), "--status", "--wrapper", str(self.base / "no.app")],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("user.reg", result.stderr)


class Toolkit(unittest.TestCase):
    def test_prefers_pyqt_then_modern_tk(self):
        self.assertEqual(app.choose_toolkit(None, True, 8.6), "qt")
        self.assertEqual(app.choose_toolkit(None, False, 8.6), "tk")
        self.assertEqual(app.choose_toolkit("tk", True, 9.0), "tk")

    def test_rejects_apple_tk_85_which_renders_blank(self):
        self.assertIsNone(app.choose_toolkit(None, False, 8.5))
        self.assertIsNone(app.choose_toolkit("tk", True, 8.5))
        self.assertIsNone(app.choose_toolkit(None, False, None))
        self.assertIsNone(app.choose_toolkit("qt", False, 8.6))


if __name__ == "__main__":
    unittest.main()
