"""Biblioteca propia: carpetas, notas y accesos a wrappers y a .exe internos; iconos."""

from __future__ import annotations

import hashlib
import json
import os
import plistlib
import shutil
import subprocess
import tempfile
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import core

DEFAULT_FOLDERS = ["Juegos", "Utilidades", "Pruebas"]
BACKENDS = ("", "DXMT", "D3DMetal", "DXVK")


def _store_path(path) -> str:
    """La carpeta personal se guarda como ~ para que el índice no lleve el nombre de usuario."""
    text, home = str(path), str(Path.home())
    return "~" + text[len(home):] if text.startswith(home + "/") else text


@dataclass
class Item:
    id: str
    kind: str  # "wrapper" o "exe"
    name: str
    path: str
    folder: str = ""
    notes: str = ""
    backend: str = ""
    env: dict = field(default_factory=dict)
    wrapper: str = ""  # wrapper que contiene un exe


class Library:
    def __init__(self, config=None):
        self.file = Path(config or core.config_dir()) / "library.json"
        self.folders = list(DEFAULT_FOLDERS)
        self.items = []
        if self.file.exists():
            self._load()

    def _load(self):
        try:
            data = json.loads(self.file.read_text(encoding="utf-8"))
            self.folders = [str(f) for f in data["folders"]]
            self.items = [Item(**raw) for raw in data["items"]]
            for item in self.items:
                item.path = os.path.expanduser(item.path)
                item.wrapper = os.path.expanduser(item.wrapper)
                core.check_env(item.env)
        except (OSError, ValueError, KeyError, TypeError) as error:
            # No se sobrescribe: la persona puede querer recuperar sus notas.
            raise core.ManagerError("No se pudo leer {}: {}".format(self.file, error))

    def save(self):
        items = []
        for item in self.items:
            raw = asdict(item)
            raw["path"], raw["wrapper"] = _store_path(item.path), _store_path(item.wrapper)
            items.append(raw)
        data = {"version": 1, "folders": self.folders, "items": items}
        core.private_dir(self.file.parent)
        core.atomic_write(self.file, (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))

    # -- carpetas -----------------------------------------------------------
    def _new_folder_name(self, name: str) -> str:
        name = " ".join(name.split())
        if not name or name in self.folders:
            raise core.ManagerError("Escribe un nombre de carpeta nuevo y no vacío.")
        return name

    def _require_folder(self, name: str):
        if name and name not in self.folders:
            raise core.ManagerError("No existe la carpeta «{}».".format(name))

    def add_folder(self, name: str):
        self.folders.append(self._new_folder_name(name))
        self.save()

    def rename_folder(self, old: str, new: str):
        if old not in self.folders:
            raise core.ManagerError("No existe la carpeta «{}».".format(old))
        new = self._new_folder_name(new)
        self.folders[self.folders.index(old)] = new
        for item in self.items:
            if item.folder == old:
                item.folder = new
        self.save()

    def remove_folder(self, name: str):
        self._require_folder(name)
        self.folders = [f for f in self.folders if f != name]
        for item in self.items:
            if item.folder == name:
                item.folder = ""
        self.save()

    # -- entradas -----------------------------------------------------------
    def get(self, item_id: str) -> Item:
        for item in self.items:
            if item.id == item_id:
                return item
        raise core.ManagerError("Elige primero una entrada de la biblioteca.")

    def _find(self, path) -> Item:
        return next((i for i in self.items if i.path == str(path)), None)

    def _add(self, kind: str, path: Path, folder: str, wrapper: str = "") -> Item:
        self._require_folder(folder)
        existing = self._find(path)
        if existing:
            return existing
        item = Item(uuid.uuid4().hex[:12], kind, path.stem, str(path), folder, wrapper=wrapper)
        self.items.append(item)
        self.save()
        return item

    def add_wrapper(self, path, folder: str = "") -> Item:
        return self._add("wrapper", core.Wrapper(path).require().path, folder)

    def add_exe(self, wrapper: core.Wrapper, exe, folder: str = "") -> Item:
        wrapper.require()
        exe = Path(exe).expanduser().absolute()
        drive_c = (wrapper.prefix / "drive_c").resolve()
        if not exe.is_file() or exe.suffix.lower() != ".exe" or drive_c not in exe.resolve().parents:
            raise core.ManagerError("Elige un .exe que esté dentro de drive_c de ese wrapper.")
        return self._add("exe", exe, folder, str(wrapper.path))

    def remove(self, item_id: str):
        """Olvida la entrada. Nunca borra archivos."""
        item = self.get(item_id)
        self.items.remove(item)
        self.save()

    def move(self, item_id: str, folder: str):
        self._require_folder(folder)
        self.get(item_id).folder = folder
        self.save()

    def set_notes(self, item_id: str, notes: str, backend: str, env: dict):
        if backend not in BACKENDS:
            raise core.ManagerError("Backend no válido: usa DXMT, D3DMetal, DXVK o déjalo vacío.")
        env = core.check_env(env)
        item = self.get(item_id)
        item.notes, item.backend, item.env = notes, backend, env
        self.save()

    def merge_wrapper_env(self, wrapper_path, env: dict):
        item = self.add_wrapper(wrapper_path)
        item.env = core.check_env(dict(item.env, **env))
        self.save()

    def env_for(self, wrapper_path, exe=None) -> dict:
        """Variables del wrapper más las del .exe, que tienen prioridad."""
        env = {}
        for path in (wrapper_path, exe):
            item = self._find(Path(path)) if path else None
            if item:
                env.update(item.env)
        return env


# --- Iconos ----------------------------------------------------------------

def icon_file(wrapper: core.Wrapper) -> Path:
    try:
        with (wrapper.contents / "Info.plist").open("rb") as handle:
            name = str(plistlib.load(handle)["CFBundleIconFile"])
    except (OSError, KeyError, ValueError, plistlib.InvalidFileException):
        raise core.ManagerError("El wrapper no declara un icono en Info.plist.")
    if "/" in name or name.startswith("."):
        raise core.ManagerError("Info.plist apunta a un icono fuera de Resources.")
    if not name.lower().endswith(".icns"):
        name += ".icns"
    return wrapper.contents / "Resources" / name


def icon_backups(wrapper: core.Wrapper, config=None) -> Path:
    digest = hashlib.sha1(str(wrapper.path).encode("utf-8")).hexdigest()[:8]
    return Path(config or core.config_dir()) / "icons" / "{}-{}".format(wrapper.path.stem, digest)


def _png_size(png: Path):
    try:
        with png.open("rb") as handle:
            head = handle.read(24)
    except OSError as error:
        raise core.ManagerError("No se pudo leer la imagen: {}".format(error))
    if len(head) < 24 or head[:8] != b"\x89PNG\r\n\x1a\n":
        raise core.ManagerError("Elige un archivo PNG.")
    return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")


def make_icns(png: Path, target: Path):
    """PNG -> .icns solo con sips e iconutil, que vienen con macOS."""
    width, height = _png_size(png)
    if not (0 < width <= 8192 and 0 < height <= 8192):
        raise core.ManagerError("La imagen debe medir como máximo 8192 px por lado.")

    def run(*command):
        try:
            subprocess.run(list(command), check=True, capture_output=True, timeout=60)
        except (OSError, subprocess.SubprocessError) as error:
            raise core.ManagerError("No se pudo convertir el icono con {}: {}".format(command[0], error))

    with tempfile.TemporaryDirectory() as temporary:
        square = Path(temporary) / "square.png"
        side = max(width, height)
        # -p rellena con transparencia hasta que sea cuadrada, sin deformar.
        run("/usr/bin/sips", "-p", str(side), str(side), str(png), "--out", str(square))
        iconset = Path(temporary) / "icon.iconset"
        iconset.mkdir()
        for size in (16, 32, 128, 256, 512):
            for scale in (1, 2):
                name = "icon_{0}x{0}{1}.png".format(size, "@2x" if scale == 2 else "")
                run("/usr/bin/sips", "-z", str(size * scale), str(size * scale), str(square),
                    "--out", str(iconset / name))
        run("/usr/bin/iconutil", "-c", "icns", str(iconset), "-o", str(target))


def set_icon(wrapper: core.Wrapper, png, config=None) -> Path:
    wrapper.require()
    current = icon_file(wrapper)
    png = Path(png).expanduser()
    with tempfile.TemporaryDirectory() as temporary:
        new = Path(temporary) / "new.icns"
        make_icns(png, new)
        if current.is_file():
            folder = core.private_dir(icon_backups(wrapper, config))
            original = folder / "original.icns"
            backup = original if not original.exists() else \
                folder / "{}-{}.icns".format(time.strftime("%Y%m%d-%H%M%S"), uuid.uuid4().hex[:4])
            shutil.copyfile(str(current), str(backup))
        current.parent.mkdir(exist_ok=True)
        core.atomic_write(current, new.read_bytes(), 0o644)
    os.utime(str(wrapper.path))  # para que Finder refresque el icono
    return current


def restore_icon(wrapper: core.Wrapper, config=None) -> Path:
    wrapper.require()
    original = icon_backups(wrapper, config) / "original.icns"
    if not original.is_file():
        raise core.ManagerError("No hay un icono anterior guardado para este wrapper.")
    current = icon_file(wrapper)
    core.atomic_write(current, original.read_bytes(), 0o644)
    os.utime(str(wrapper.path))
    return current
