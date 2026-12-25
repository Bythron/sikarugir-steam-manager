import json
import plistlib
import shutil
import struct
import unittest
import zlib
from pathlib import Path
from unittest import mock

from base import WrapperCase
from sikarugir_manager import core, library


def write_png(path, width, height):
    raw = b"".join(b"\x00" + bytes([139, 108, 255, 255]) * width for _ in range(height))

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(raw))
                     + chunk(b"IEND", b""))
    return path


class Index(WrapperCase):
    def lib(self):
        return library.Library(self.config)

    def exe(self, name="Tool.exe"):
        path = self.wrapper.prefix / "drive_c" / "Tools" / name
        path.parent.mkdir(exist_ok=True)
        path.write_text("")
        return path

    def test_starts_with_default_folders_and_writes_nothing(self):
        self.assertEqual(self.lib().folders, ["Juegos", "Utilidades", "Pruebas"])
        self.assertFalse((self.config / "library.json").exists())

    def test_items_persist_between_sessions(self):
        item = self.lib().add_wrapper(self.wrapper.path, "Juegos")
        again = self.lib()
        self.assertEqual([(i.id, i.name, i.folder) for i in again.items], [(item.id, "SteamSikarugir", "Juegos")])

    def test_home_is_stored_as_tilde(self):
        with mock.patch.object(Path, "home", return_value=self.base), \
                mock.patch.dict("os.environ", {"HOME": str(self.base)}):
            self.lib().add_wrapper(self.wrapper.path)
            stored = (self.config / "library.json").read_text()
            self.assertNotIn(str(self.base), stored)
            self.assertEqual(self.lib().items[0].path, str(self.wrapper.path))

    def test_adding_twice_does_not_duplicate(self):
        lib = self.lib()
        self.assertEqual(lib.add_wrapper(self.wrapper.path).id, lib.add_wrapper(self.wrapper.path).id)
        self.assertEqual(len(lib.items), 1)

    def test_exe_must_live_inside_the_wrapper(self):
        outside = self.base / "fuera.exe"
        outside.write_text("")
        with self.assertRaises(core.ManagerError):
            self.lib().add_exe(self.wrapper, outside)
        item = self.lib().add_exe(self.wrapper, self.exe(), "Utilidades")
        self.assertEqual((item.kind, item.name, item.wrapper), ("exe", "Tool", str(self.wrapper.path)))

    def test_folders_can_be_renamed_and_removed_without_losing_items(self):
        lib = self.lib()
        item = lib.add_wrapper(self.wrapper.path, "Juegos")
        lib.rename_folder("Juegos", "Favoritos")
        self.assertEqual(self.lib().get(item.id).folder, "Favoritos")
        lib.remove_folder("Favoritos")
        self.assertEqual(self.lib().get(item.id).folder, "")
        with self.assertRaises(core.ManagerError):
            lib.add_folder("  ")
        with self.assertRaises(core.ManagerError):
            lib.move(item.id, "No existe")

    def test_notes_backend_and_env_are_saved_and_merged(self):
        lib = self.lib()
        outer = lib.add_wrapper(self.wrapper.path)
        inner = lib.add_exe(self.wrapper, self.exe())
        lib.set_notes(outer.id, "va mejor así", "DXMT", {"DXVK_HUD": "1", "A": "wrapper"})
        lib.set_notes(inner.id, "", "", {"A": "exe"})
        self.assertEqual(self.lib().get(outer.id).backend, "DXMT")
        self.assertEqual(self.lib().env_for(self.wrapper.path, inner.path), {"DXVK_HUD": "1", "A": "exe"})
        with self.assertRaises(core.ManagerError):
            lib.set_notes(outer.id, "", "Vulkan", {})

    def test_remove_only_forgets_the_entry(self):
        lib = self.lib()
        item = lib.add_wrapper(self.wrapper.path)
        lib.remove(item.id)
        self.assertEqual(self.lib().items, [])
        self.assertTrue(self.wrapper.user_reg.is_file())

    def test_damaged_index_is_reported_and_left_alone(self):
        self.config.mkdir()
        (self.config / "library.json").write_text("{roto")
        with self.assertRaises(core.ManagerError):
            self.lib()
        self.assertEqual((self.config / "library.json").read_text(), "{roto")

    def test_recipe_env_is_merged_into_the_wrapper_entry(self):
        lib = self.lib()
        lib.merge_wrapper_env(self.wrapper.path, {"A": "1"})
        lib.merge_wrapper_env(self.wrapper.path, {"B": "2"})
        self.assertEqual(self.lib().env_for(self.wrapper.path), {"A": "1", "B": "2"})
        self.assertEqual(len(self.lib().items), 1)


@unittest.skipUnless(shutil.which("sips") and shutil.which("iconutil"), "solo macOS")
class Icons(WrapperCase):
    def setUp(self):
        super().setUp()
        resources = self.wrapper.contents / "Resources"
        resources.mkdir()
        self.icns = resources / "Configure.icns"
        self.icns.write_bytes(b"icns-original")
        with (self.wrapper.contents / "Info.plist").open("wb") as handle:
            plistlib.dump({"CFBundleIconFile": "Configure.icns"}, handle)

    def test_png_becomes_icns_and_original_is_kept(self):
        library.set_icon(self.wrapper, write_png(self.base / "a.png", 300, 100), self.config)
        self.assertEqual(self.icns.read_bytes()[:4], b"icns")
        first = self.icns.read_bytes()
        library.set_icon(self.wrapper, write_png(self.base / "b.png", 64, 64), self.config)
        folder = library.icon_backups(self.wrapper, self.config)
        self.assertEqual((folder / "original.icns").read_bytes(), b"icns-original")
        self.assertIn(first, [p.read_bytes() for p in folder.glob("*.icns")])
        library.restore_icon(self.wrapper, self.config)
        self.assertEqual(self.icns.read_bytes(), b"icns-original")

    def test_non_png_changes_nothing(self):
        fake = self.base / "no.png"
        fake.write_text("hola")
        with self.assertRaises(core.ManagerError):
            library.set_icon(self.wrapper, fake, self.config)
        self.assertEqual(self.icns.read_bytes(), b"icns-original")
        with self.assertRaises(core.ManagerError):
            library.restore_icon(self.wrapper, self.config)

    def test_icon_name_cannot_escape_resources(self):
        with (self.wrapper.contents / "Info.plist").open("wb") as handle:
            plistlib.dump({"CFBundleIconFile": "../../../fuera"}, handle)
        with self.assertRaises(core.ManagerError):
            library.set_icon(self.wrapper, write_png(self.base / "a.png", 64, 64), self.config)
        self.assertFalse((self.base / "fuera.icns").exists())


if __name__ == "__main__":
    unittest.main()
