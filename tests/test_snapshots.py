import os
import unittest

from base import BUSY, IDLE, WrapperCase
from sikarugir_manager import core, snapshots


class Snapshots(WrapperCase):
    def store(self):
        return snapshots.SnapshotStore(self.config)

    def test_create_and_list_newest_first_with_private_permissions(self):
        first = self.store().create(self.wrapper, "antes de tocar", now=1000, state=IDLE)
        second = self.store().create(self.wrapper, "después", now=2000, state=IDLE)
        listed = self.store().list(self.wrapper)
        self.assertEqual([s.id for s in listed], [second.id, first.id])
        self.assertEqual(listed[1].name, "antes de tocar")
        self.assertEqual(first.path.read_bytes(), self.wrapper.user_reg.read_bytes())
        self.assertEqual(os.stat(str(first.path)).st_mode & 0o077, 0)

    def test_same_second_and_name_do_not_overwrite(self):
        a = self.store().create(self.wrapper, "x", now=1000, state=IDLE)
        b = self.store().create(self.wrapper, "x", now=1000, state=IDLE)
        self.assertNotEqual(a.path, b.path)

    def test_hostile_name_stays_inside_the_store(self):
        snap = self.store().create(self.wrapper, "../../etc/pwn", now=1000, state=IDLE)
        self.assertIn(self.config, snap.path.parents)

    def test_taken_while_running_is_flagged(self):
        self.assertTrue(self.store().create(self.wrapper, "a", state=BUSY).while_running)

    def test_diff_reports_only_relevant_keys(self):
        snap = self.store().create(self.wrapper, "base", state=IDLE)
        self.assertEqual(self.store().diff(self.wrapper, snap), [])
        core.add_override(self.wrapper, "winmm", IDLE)
        core.set_hwaccel_disabled(self.wrapper, True, IDLE)
        core.remove_override(self.wrapper, "d3d11", IDLE)
        self.assertEqual(self.store().diff(self.wrapper, snap), [
            "Avalon.Graphics · DisableHWAcceleration: (no estaba) → dword:00000001",
            'DllOverrides · d3d11: "builtin" → (no está)',
            'DllOverrides · winmm: (no estaba) → "native,builtin"',
        ])

    def test_restore_brings_registry_back_and_keeps_a_backup(self):
        original = self.reg()
        snap = self.store().create(self.wrapper, "base", state=IDLE)
        core.add_override(self.wrapper, "winmm", IDLE)
        changed = self.reg()
        self.store().restore(self.wrapper, snap, state=IDLE)
        self.assertEqual(self.reg(), original)
        self.assertEqual((self.wrapper.prefix / "user.reg.bak").read_bytes().decode("latin-1"), changed)

    def test_restore_is_blocked_while_wineserver_runs(self):
        snap = self.store().create(self.wrapper, "base", state=IDLE)
        core.add_override(self.wrapper, "winmm", IDLE)
        before = self.reg()
        with self.assertRaises(core.WineRunningError):
            self.store().restore(self.wrapper, snap, state=BUSY)
        self.assertEqual(self.reg(), before)

    def test_restore_refuses_a_damaged_snapshot(self):
        snap = self.store().create(self.wrapper, "base", state=IDLE)
        snap.path.write_text("basura")
        before = self.reg()
        with self.assertRaises(core.ManagerError):
            self.store().restore(self.wrapper, snap, state=IDLE)
        self.assertEqual(self.reg(), before)


if __name__ == "__main__":
    unittest.main()
