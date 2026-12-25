"""Pasos de «desde cero hasta jugar», comprobados en vivo."""

from __future__ import annotations

from dataclasses import dataclass

from . import core, doctor, recipes

LABELS = {"ok": "OK", "missing": "Falta", "warn": "Aviso"}
BREW_COMMAND = ("brew trust Sikarugir-App/sikarugir && "
                "brew install --cask Sikarugir-App/sikarugir/sikarugir")


@dataclass
class Step:
    id: str
    title: str
    state: str  # "ok", "missing" o "warn"
    detail: str
    action: tuple = None  # ("copy"|"open"|"url"|"configure"|"stop", valor)
    action_label: str = ""


def _system(env) -> Step:
    title = "Apple Silicon y Rosetta 2"
    if env.system.get("apple_silicon") is False:
        return Step("system", title, "missing", "Este proyecto solo admite Apple Silicon.")
    if not env.system.get("rosetta"):
        return Step("system", title, "missing", "Falta Rosetta 2.", ("copy", doctor.ROSETTA_COMMAND),
                    "Copiar comando")
    return Step("system", title, "ok", "arm64 con Rosetta 2")


def _tools(env) -> Step:
    title = "Homebrew y Sikarugir Creator"
    if not env.brew:
        return Step("tools", title, "missing", "Falta Homebrew.", ("url", "https://brew.sh/"), "Abrir brew.sh")
    if not env.creator.exists():
        return Step("tools", title, "missing", "Falta Sikarugir Creator.", ("copy", BREW_COMMAND), "Copiar comando")
    return Step("tools", title, "ok", "Instalados", ("open", str(env.creator)), "Abrir Creator")


def _wrapper(env) -> Step:
    title = "Wrapper en ~/Applications"
    mine, misplaced = core.find_wrappers(env.user_apps), core.find_wrappers(env.system_apps)
    action = ("open", str(env.user_apps))
    if misplaced:
        names = ", ".join(p.name for p in misplaced)
        return Step("wrapper", title, "warn", "En /Applications hay: " + names, ("open", str(env.system_apps)),
                    "Abrir /Applications")
    if not mine:
        return Step("wrapper", title, "missing", "Crea uno con Sikarugir Creator.",
                    ("open", str(env.creator)), "Abrir Creator")
    return Step("wrapper", title, "ok", ", ".join(p.name for p in mine), action, "Abrir carpeta")


def _registry(wrapper) -> Step:
    title = "prefix/user.reg y usuario de Windows"
    if wrapper is None or not wrapper.user_reg.is_file():
        return Step("registry", title, "missing", "Aún no hay un wrapper con user.reg.")
    user = wrapper.active_user()
    action = ("open", str(wrapper.prefix))
    if not user:
        return Step("registry", title, "warn", "Sin usuario en drive_c/users: abre el wrapper una vez.",
                    action, "Abrir prefix")
    return Step("registry", title, "ok", "Usuario: " + user, action, "Abrir prefix")


def _renderer(wrapper) -> Step:
    title = "Renderizador gráfico"
    backend = recipes.current_backend(wrapper) if wrapper else None
    if not backend:
        return Step("renderer", title, "warn", "No se pudo leer: revísalo en Configure.app.",
                    ("configure", ""), "Abrir Configure")
    return Step("renderer", title, "ok", backend, ("configure", ""), "Cambiar en Configure")


def _wineserver(wrapper, env) -> Step:
    title = "wineserver"
    if wrapper is None or not wrapper.prefix.is_dir():
        return Step("wineserver", title, "warn", "Sin wrapper que comprobar.")
    if core.wine_state(wrapper, env.processes).running:
        return Step("wineserver", title, "warn", "Activo: no edites user.reg ahora.", ("stop", ""), "Cerrar wineserver")
    return Step("wineserver", title, "ok", "Detenido")


def steps(wrapper, env=None) -> list:
    env = env or doctor.current_env()
    return [_system(env), _tools(env), _wrapper(env), _registry(wrapper), _renderer(wrapper),
            _wineserver(wrapper, env)]
