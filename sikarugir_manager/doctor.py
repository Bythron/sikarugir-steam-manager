"""Diagnóstico: comprueba los fallos conocidos y ofrece solo arreglos seguros."""

from __future__ import annotations

import os
import re
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path

from . import ai, core

ROSETTA_COMMAND = "softwareupdate --install-rosetta --agree-to-license"
_HEADER = re.compile(r"^\[(?:\\.|[^\\\]])*\](?: \d+)?\s*$")
_ESCAPE = re.compile(r"\\(.)")
_VALID_ESCAPES = set('\\"abefnrtvx01234567[]')
_VALUE_LINE = re.compile(r'^(?:@|"(?:\\.|[^"\\])*")=')
_SYSTEM_EXES = ("winedevice.exe", "services.exe", "plugplay.exe", "explorer.exe", "rpcss.exe", "svchost.exe",
                "winemenubuilder.exe", "wineboot.exe", "conhost.exe", "tabtip.exe")


@dataclass
class Env:
    """Lo que se sabe del sistema. Se inyecta para poder probar sin tocar el Mac real."""

    system: dict
    processes: list
    user_apps: Path
    system_apps: Path
    brew: bool
    creator: Path
    tk: float = None
    pyqt: bool = False


def current_env() -> Env:
    import importlib.util
    try:
        import tkinter
        tk = tkinter.TkVersion
    except ImportError:
        tk = None
    creator = Path("/Applications/Sikarugir Creator.app")
    if not creator.exists():
        creator = Path.home() / "Applications" / "Sikarugir Creator.app"
    brew = bool(shutil.which("brew")) or Path("/opt/homebrew/bin/brew").exists()
    return Env(core.system_info(), core.list_processes(), Path.home() / "Applications", Path("/Applications"),
               brew, creator, tk, bool(importlib.util.find_spec("PyQt6")))


@dataclass
class Finding:
    id: str
    level: str  # "ok", "warn" o "error"
    title: str
    detail: str
    fix: str = None
    fix_label: str = ""


def check_registry(text: str) -> list:
    """Problemas de formato de user.reg que hacen que Wine ignore o pierda datos."""
    if not text.startswith("WINE REGISTRY Version 2"):
        return ["Falta la cabecera «WINE REGISTRY Version 2»: el archivo está vacío o dañado."]
    problems = []
    for number, line in enumerate(text.split("\n"), 1):
        line = line.rstrip("\r")
        if line.startswith("["):
            if not _HEADER.match(line) or any(c not in _VALID_ESCAPES for c in _ESCAPE.findall(line)):
                problems.append("Línea {}: clave mal escrita (las barras deben ir dobles): {}".format(number, line[:80]))
        elif line.startswith('"') and not _VALUE_LINE.match(line):
            problems.append("Línea {}: valor mal formado: {}".format(number, line[:80]))
        elif re.match(r'^\s+"[^"]*"=', line):
            problems.append("Línea {}: valor con sangría, Wine puede ignorarlo: {}".format(number, line.strip()[:80]))
    return problems


def _backup_is_good(wrapper: core.Wrapper) -> bool:
    backup = wrapper.prefix / "user.reg.bak"
    return backup.is_file() and not check_registry(backup.read_bytes().decode(core.ENCODING))


def _system_finding(env: Env) -> Finding:
    rosetta = env.system.get("rosetta")
    if rosetta is False:
        return Finding("rosetta", "error", "Falta Rosetta 2", "Ejecuta: " + ROSETTA_COMMAND,
                       "copy_rosetta", "Copiar comando")
    if rosetta is None:
        return Finding("rosetta", "warn", "No se pudo comprobar Rosetta 2", "")
    return Finding("rosetta", "ok", "Rosetta 2 instalado", "")


def _location_finding(wrapper, env: Env) -> Finding:
    outside = core.find_wrappers(env.system_apps)
    if wrapper and env.user_apps.resolve() not in wrapper.path.resolve().parents:
        outside.append(wrapper.path)
    if outside:
        return Finding("location", "warn", "Hay wrappers fuera de ~/Applications",
                       ", ".join(sorted({ai.tilde(p) for p in outside})), "reveal", "Mostrar en Finder")
    return Finding("location", "ok", "Wrappers en ~/Applications", "")


def _launcher_finding(wrapper: core.Wrapper) -> Finding:
    if not wrapper.launcher.is_file():
        return Finding("launcher", "error", "Falta Contents/MacOS/Sikarugir",
                       "El wrapper está incompleto: recréalo con Sikarugir Creator.")
    if not os.access(str(wrapper.launcher), os.X_OK):
        return Finding("launcher", "error", "El lanzador no tiene permiso de ejecución",
                       ai.tilde(wrapper.launcher), "chmod_launcher", "Dar permiso")
    return Finding("launcher", "ok", "Lanzador oficial ejecutable", "")


def _registry_finding(wrapper: core.Wrapper) -> Finding:
    problems = check_registry(wrapper.read_reg())
    if not problems:
        return Finding("registry", "ok", "user.reg con formato correcto", "")
    detail = "\n".join(problems[:10])
    broken = not wrapper.read_reg().startswith("WINE REGISTRY")
    if _backup_is_good(wrapper):
        return Finding("registry", "error" if broken else "warn", "user.reg tiene problemas", detail,
                       "restore_bak", "Restaurar user.reg.bak")
    return Finding("registry", "error" if broken else "warn", "user.reg tiene problemas", detail)


def _wineserver_findings(wrapper: core.Wrapper, env: Env) -> list:
    state = core.wine_state(wrapper, env.processes)
    findings = []
    # Un programa sale como «C:\...» o, si se lanzó por su ruta de macOS, como «/.../prefix/.../x.exe».
    programs = [c for _pid, c in env.processes
                if (re.match(r"[A-Za-z]:\\", c) or (str(wrapper.path) in c and ".exe" in c.lower()))
                and not any(name in c.lower() for name in _SYSTEM_EXES)]
    if state.running and not programs and not state.other_pids:
        findings.append(Finding("wineserver", "warn", "wineserver sigue vivo sin ningún programa",
                                "Puede estar colgado (o a punto de cerrarse solo).",
                                "stop_wineserver", "Cerrar wineserver"))
    else:
        title = "wineserver activo" if state.running else "wineserver detenido"
        findings.append(Finding("wineserver", "ok", title, ""))
    if state.other_pids:
        findings.append(Finding("other_wine", "warn", "Hay otro wineserver activo",
                                "CrossOver u otro wrapper. Ciérralo antes de abrir este."))
    return findings


def run(wrapper, env: Env = None) -> list:
    env = env or current_env()
    findings = [_system_finding(env)]
    if wrapper is None or not wrapper.prefix.is_dir():
        findings.append(Finding("wrapper", "error", "No hay un wrapper utilizable",
                                "Créalo con Sikarugir Creator o indica su ruta con --wrapper."))
        findings.append(_location_finding(None, env))
    else:
        findings += [_location_finding(wrapper, env), _launcher_finding(wrapper), _registry_finding(wrapper)]
        findings += _wineserver_findings(wrapper, env)
    if env.pyqt or (env.tk or 0) >= 8.6:
        findings.append(Finding("gui", "ok", "Interfaz gráfica disponible",
                                "PyQt6" if env.pyqt else "Tk {}".format(env.tk)))
    else:
        findings.append(Finding("gui", "warn", "Sin interfaz gráfica utilizable",
                                "Tk {}: hace falta Tk 8.6+ o PyQt6.".format(env.tk or "no disponible")))
    return findings


def apply_fix(fix: str, wrapper, state=None) -> str:
    """Solo arreglos reversibles. Los que solo abren o copian los resuelve la interfaz."""
    if fix == "chmod_launcher":
        wrapper.launcher.chmod(wrapper.launcher.stat().st_mode | 0o111)
        return "Permiso de ejecución concedido."
    if fix == "restore_bak":
        if not _backup_is_good(wrapper):
            raise core.ManagerError("No hay un user.reg.bak válido.")
        text = (wrapper.prefix / "user.reg.bak").read_bytes().decode(core.ENCODING)
        core.write_registry(wrapper, text, state, repair=True)
        return "user.reg restaurado desde la copia."
    if fix == "stop_wineserver":
        return core.stop_wineserver(wrapper)
    raise core.ManagerError("Arreglo desconocido: {}".format(fix))


def exit_code(findings: list) -> int:
    return 1 if any(f.level == "error" for f in findings) else 0


def to_dict(findings: list) -> dict:
    summary = {level: sum(f.level == level for f in findings) for level in ("ok", "warn", "error")}
    return {"findings": [asdict(f) for f in findings], "summary": summary}


def report_text(findings: list) -> str:
    labels = {"ok": "OK", "warn": "AVISO", "error": "ERROR"}
    lines = ["## Diagnóstico (Doctor)"]
    for finding in findings:
        lines.append("[{}] {}".format(labels[finding.level], finding.title))
        lines += ["      " + part for part in finding.detail.split("\n") if part]
    return "\n".join(lines).replace(str(Path.home()) + "/", "~/")
