#!/usr/bin/env python3
"""Sikarugir Steam Manager.

  python3 app.py                  abre la interfaz (PyQt6 o, si no está, Tkinter 8.6+)
  python3 app.py --status         imprime el estado, sin interfaz gráfica
  python3 app.py --status --json  lo mismo, en JSON
  python3 app.py --doctor         busca problemas conocidos (también con --json)
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys

if sys.version_info < (3, 9):
    sys.exit("Se necesita Python 3.9 o posterior.")

from sikarugir_manager import ai, core, doctor  # noqa: E402



def pick_wrapper(path):
    if path:
        return core.Wrapper(path).require()
    found = core.find_wrappers()
    if not found:
        raise core.ManagerError(
            "No hay wrappers en ~/Applications con Contents/SharedSupport/prefix/user.reg. Usa --wrapper RUTA."
        )
    preferred = [p for p in found if "steam" in p.name.lower()]
    return core.Wrapper((preferred or found)[0])


def print_status(path, as_json) -> int:
    try:
        report = core.status(pick_wrapper(path))
    except core.ManagerError as error:
        print(error, file=sys.stderr)
        return 2
    if as_json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(ai.summary(report))
        for tip in ai.advice(report):
            print("-> " + tip)
    return 0


def print_doctor(path, as_json) -> int:
    """Funciona también sin wrapper: es justo cuando más falta hace."""
    try:
        wrapper = pick_wrapper(path)
    except core.ManagerError:
        wrapper = None
    try:
        findings = doctor.run(wrapper)
    except (core.ManagerError, OSError) as error:
        print(error, file=sys.stderr)
        return 2
    if as_json:
        print(json.dumps(doctor.to_dict(findings), indent=2, ensure_ascii=False))
    else:
        print(doctor.report_text(findings))
    return doctor.exit_code(findings)


def tk_version():
    try:
        import tkinter
    except ImportError:
        return None
    return tkinter.TkVersion


def choose_toolkit(requested, has_pyqt, tk):
    """"qt", "tk" o None. El Tk 8.5 de Apple dibuja la ventana en blanco: no vale."""
    if requested in (None, "qt") and has_pyqt:
        return "qt"
    if requested in (None, "tk") and tk is not None and tk >= 8.6:
        return "tk"
    return None


def run_gui(path, requested) -> int:
    toolkit = choose_toolkit(requested, bool(importlib.util.find_spec("PyQt6")), tk_version())
    if toolkit == "qt":
        from sikarugir_manager import ui_qt
        return ui_qt.run(path)
    if toolkit == "tk":
        from sikarugir_manager import ui_tk
        return ui_tk.run(path)
    print(
        "No hay una interfaz gráfica utilizable con este Python (hace falta PyQt6 o Tk 8.6+;\n"
        "el Tk 8.5 de /usr/bin/python3 muestra la ventana en blanco).\n\n"
        "Opción 1, PyQt6 en un entorno virtual:\n"
        "  python3 -m venv .venv && .venv/bin/pip install -r requirements.txt\n"
        "  .venv/bin/python app.py\n\n"
        "Opción 2, Tkinter de Homebrew (con la versión de tu python3, p. ej. 3.13):\n"
        "  brew install python-tk@3.13\n\n"
        "Sin interfaz siempre funciona: python3 app.py --status",
        file=sys.stderr,
    )
    return 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Gestor de wrappers de Sikarugir para Steam.")
    parser.add_argument("--wrapper", help="ruta al .app (por defecto se busca en ~/Applications)")
    parser.add_argument("--status", action="store_true", help="diagnóstico en consola, solo lectura")
    parser.add_argument("--doctor", action="store_true", help="diagnóstico de problemas conocidos")
    parser.add_argument("--json", action="store_true", help="con --status o --doctor, salida JSON")
    parser.add_argument("--ui", choices=["qt", "tk"], help="fuerza la interfaz gráfica")
    args = parser.parse_args(argv)
    if args.json and not (args.status or args.doctor):
        parser.error("--json requiere --status o --doctor")
    if args.doctor:
        return print_doctor(args.wrapper, args.json)
    if args.status:
        return print_status(args.wrapper, args.json)
    return run_gui(args.wrapper, args.ui)


if __name__ == "__main__":
    sys.exit(main())
