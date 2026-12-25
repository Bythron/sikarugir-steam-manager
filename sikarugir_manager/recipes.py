"""Recetas JSON: solo metadatos de configuración, nunca binarios."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from . import core

FORMAT = "sikarugir-steam-manager/recipe"
BACKENDS = ("DXMT", "D3DMetal", "DXVK")
_KEYS = {"format", "version", "name", "description", "backend", "disable_hw_acceleration", "dll_overrides", "env"}
# Las recetas vienen de terceros: solo variables que ajustan, ninguna que cargue código.
_ENV_EXACT = {core.LOG_ENV, "WINEMSYNC", "WINEESYNC", "WINEDEBUG", "MTL_HUD_ENABLED", "ROSETTA_ADVERTISE_AVX",
              "DOTNET_gcServer", "DOTNET_TieredCompilation"}
_ENV_PREFIXES = ("Logging__", "DXVK_", "DXMT_", "D3DM_")
_MAX_BYTES = 64 * 1024


@dataclass
class Recipe:
    name: str
    description: str = ""
    backend: str = None
    disable_hw_acceleration: bool = None  # None = no tocar
    dll_overrides: list = field(default_factory=list)
    env: dict = field(default_factory=dict)


def parse(data) -> Recipe:
    def fail(message):
        raise core.ManagerError("Receta no válida: " + message)

    if not isinstance(data, dict) or data.get("format") != FORMAT or data.get("version") != 1:
        fail("se esperaba format={!r} y version=1.".format(FORMAT))
    unknown = sorted(set(data) - _KEYS)
    if unknown:
        fail("claves desconocidas: " + ", ".join(unknown))
    name, description = data.get("name"), data.get("description", "")
    if not isinstance(name, str) or not name.strip() or not isinstance(description, str):
        fail("name (obligatorio) y description deben ser texto.")
    if len(name) > 80 or len(description) > 500:
        fail("name admite 80 caracteres y description 500.")
    backend = data.get("backend")
    if backend is not None and backend not in BACKENDS:
        fail("backend debe ser uno de " + ", ".join(BACKENDS))
    hwaccel = data.get("disable_hw_acceleration")
    if hwaccel is not None and not isinstance(hwaccel, bool):
        fail("disable_hw_acceleration debe ser true o false.")
    dlls = data.get("dll_overrides", [])
    if not isinstance(dlls, list) or not all(isinstance(d, str) for d in dlls):
        fail("dll_overrides debe ser una lista de nombres.")
    if len(dlls) > 64:
        fail("dll_overrides admite 64 nombres como máximo.")
    env = core.check_env(data.get("env", {}))
    for key in env:
        if key not in _ENV_EXACT and not key.startswith(_ENV_PREFIXES):
            fail("la variable {} no está permitida en recetas.".format(key))
    return Recipe(name.strip(), description, backend, hwaccel, sorted({core.dll_name(d) for d in dlls}), env)


def load(path) -> Recipe:
    path = Path(path)
    try:
        if path.stat().st_size > _MAX_BYTES:
            raise core.ManagerError("Receta no válida: el archivo es demasiado grande.")
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise core.ManagerError("No se pudo leer la receta: {}".format(error))
    return parse(data)


def to_dict(recipe: Recipe) -> dict:
    data = {"format": FORMAT, "version": 1, "name": recipe.name, "description": recipe.description,
            "backend": recipe.backend, "disable_hw_acceleration": recipe.disable_hw_acceleration,
            "dll_overrides": recipe.dll_overrides, "env": recipe.env}
    return {key: value for key, value in data.items() if value is not None}


def save(recipe: Recipe, path):
    parse(to_dict(recipe))
    Path(path).write_text(json.dumps(to_dict(recipe), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def describe(recipe: Recipe) -> str:
    hwaccel = {True: "se activará", False: "se quitará", None: "no se toca"}[recipe.disable_hw_acceleration]
    lines = [
        recipe.name,
        recipe.description,
        "",
        "DisableHWAcceleration: " + hwaccel,
        "DllOverrides native,builtin: " + (", ".join(recipe.dll_overrides) or "ninguno"),
        "Variables de entorno: " + (", ".join("{}={}".format(*i) for i in sorted(recipe.env.items())) or "ninguna"),
    ]
    if recipe.backend:
        lines.append("Backend recomendado: {} (cámbialo tú en Configure.app)".format(recipe.backend))
    return "\n".join(lines)


def current_backend(wrapper: core.Wrapper):
    flags = wrapper.backend()
    if "d3dmetal" not in flags:
        return None
    return "D3DMetal" if flags["d3dmetal"] else ("DXVK" if flags.get("dxvk") else "DXMT")


def export(wrapper: core.Wrapper, name: str, description: str = "", env=None) -> Recipe:
    """Receta con la configuración actual (sin los runtimes que instala winetricks)."""
    wrapper.require()
    dlls = [dll for dll, mode in wrapper.overrides().items()
            if mode == "native,builtin" and not core.is_runtime_dll(dll)]
    allowed = {k: v for k, v in (env or {}).items() if k in _ENV_EXACT or k.startswith(_ENV_PREFIXES)}
    return parse(to_dict(Recipe(name, description, current_backend(wrapper), wrapper.hwaccel_disabled(),
                                dlls, allowed)))


def apply(wrapper: core.Wrapper, recipe: Recipe, store, state=None):
    """Aplica el registro de la receta en una sola escritura. Devuelve el snapshot previo o None.

    Las variables de entorno no viven en el registro: quien llama las guarda en la biblioteca.
    """
    wrapper.require()
    state = core.wine_state(wrapper) if state is None else state
    core.ensure_stopped(wrapper, state)
    before = wrapper.read_reg()
    after = before
    if recipe.disable_hw_acceleration is not None:
        raw = "dword:00000001" if recipe.disable_hw_acceleration else None
        after = core.set_value(after, core.AVALON, core.HWACCEL, raw)
    for dll in recipe.dll_overrides:
        after = core.set_value(after, core.OVERRIDES, core.dll_name(dll), '"native,builtin"')
    if after == before:
        return None
    snapshot = store.create(wrapper, "antes de receta " + recipe.name, state=state)
    core.write_registry(wrapper, after, state)
    return snapshot
