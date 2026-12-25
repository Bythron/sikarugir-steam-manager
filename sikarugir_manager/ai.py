"""Textos para «Modo IA» y para la salida de --status."""

from __future__ import annotations

from pathlib import Path


def tilde(path) -> str:
    """Sustituye la carpeta personal por ~ para no filtrar el nombre de usuario en rutas."""
    text, home = str(path), str(Path.home())
    return "~" + text[len(home):] if text == home or text.startswith(home + "/") else text


def _yes(value) -> str:
    return "desconocido" if value is None else ("sí" if value else "no")


def _overrides(values: dict) -> str:
    # winetricks añade decenas de runtimes de Visual C++ y DirectX: se cuentan, no se listan.
    noise = ("api-ms-win-", "atl", "msvc", "ucrtbase", "vcomp", "vcruntime", "concrt", "mfc", "vcamp", "vccorlib",
             "d3dcompiler_", "d3dx", "x3daudio", "xapofx", "xaudio", "xactengine")
    shown = ["{}={}".format(k, v) for k, v in sorted(values.items()) if not k.lstrip("*").startswith(noise)]
    hidden = len(values) - len(shown)
    text = ", ".join(shown) if shown else "ninguno destacable"
    if hidden:
        text += " (+{} de runtimes de Visual C++/DirectX)".format(hidden)
    return text


def summary(status: dict) -> str:
    backend = status.get("backend") or {}
    if "d3dmetal" not in backend:
        graphics = "desconocido"
    elif backend["d3dmetal"]:
        graphics = "D3DMetal activado"
    else:
        graphics = "D3DMetal desactivado" + (" (DXVK activado)" if backend.get("dxvk") else " (DXMT)")
    system = status.get("system") or {}
    lines = [
        "Wrapper: {}".format(tilde(status["wrapper"])),
        "user.reg: {}".format(tilde(status["user_reg"])),
        "Usuario de Windows (drive_c/users): {}".format(status.get("active_user") or "no detectado"),
        "wineserver: {}".format("ACTIVO" if status["wineserver_running"] else "detenido"),
        "Steam: {}".format("corriendo" if status["steam_running"] else "detenido"),
        "DisableHWAcceleration: {}".format("activado (dword:00000001)" if status["disable_hw_acceleration"] else "no configurado"),
        "DllOverrides: {}".format(_overrides(status["dll_overrides"])),
        "Gráficos: {}".format(graphics),
        "Lanzador oficial presente: {}".format(_yes(status.get("launcher_present"))),
        "macOS {} · Apple Silicon: {} · Rosetta 2: {}".format(
            system.get("macos") or "?", _yes(system.get("apple_silicon")), _yes(system.get("rosetta"))
        ),
    ]
    if status.get("other_wineserver_pids"):
        lines.append("Aviso: hay otro wineserver activo (CrossOver u otro wrapper). Ciérralo antes de seguir.")
    return "\n".join(lines)


def advice(status: dict) -> list:
    tips = []
    system = status.get("system") or {}
    if system.get("rosetta") is False:
        tips.append("Falta Rosetta 2: ejecuta `softwareupdate --install-rosetta` antes de nada.")
    if status["wineserver_running"]:
        tips.append(
            "No edites user.reg todavía: wineserver está ACTIVO y sobrescribiría los cambios. "
            "Pide cerrar el wrapper (Cmd+Q) o usa el botón «Cerrar wineserver», y comprueba que queda detenido."
        )
    else:
        tips.append("wineserver está detenido: se puede editar user.reg, creando antes user.reg.bak.")
    if status.get("other_wineserver_pids"):
        tips.append("Cierra CrossOver (Cmd+Q) u otros wrappers antes de abrir este.")
    if status.get("launcher_present") is False:
        tips.append("Falta Contents/MacOS/Sikarugir: el wrapper está incompleto, conviene recrearlo.")
    return tips


RULES = """Reglas estrictas:
- Lanza programas con <wrapper>.app/Contents/MacOS/Sikarugir <ruta absoluta al .exe>. Nunca con Contents/SharedSupport/wine/bin/wine.
- No edites user.reg con wineserver activo. Haz antes una copia user.reg.bak.
- En apps .NET/WPF define Logging__EventLog__LogLevel__Default=None.
- No abras Steam mientras haya una copia de juegos (cp -R) sin terminar.
- Los wrappers están en ~/Applications, no en /Applications.
- Pide confirmación antes de borrar o sobrescribir cualquier archivo."""


def context(status: dict) -> str:
    return "\n".join([
        "Contexto de mi wrapper de Steam en macOS Apple Silicon (Sikarugir). Ayúdame a configurarlo o depurarlo.",
        "(~ es mi carpeta personal.)",
        "",
        "## Estado actual",
        summary(status),
        "",
        "## Qué hacer según este estado",
        *["- " + tip for tip in advice(status)],
        "",
        RULES,
        "",
        "## Mi problema",
        "<describe aquí qué falla, qué juego y el mensaje de error exacto>",
    ])


def computer_use_prompt(status: dict) -> str:
    wrapper = tilde(status["wrapper"])
    return "\n".join([
        "Actúa como agente con terminal y/o Computer Use en mi Mac. Objetivo: dejar funcionando el wrapper {}.".format(wrapper),
        "Trabaja paso a paso: ejecuta, Verifica el resultado esperado y solo entonces continúa. Si algo no coincide, para y explícamelo.",
        "",
        "## Estado inicial",
        summary(status),
        "",
        "## Pasos",
        "1. `python3 app.py --status --json` en la carpeta del proyecto. Verifica: JSON con wineserver_running y user_reg.",
        "2. Si hay que editar el registro y wineserver_running es true: pídeme cerrar el wrapper (Cmd+Q). Verifica: wineserver_running false.",
        "3. Antes de editar: copia user.reg a user.reg.bak (la app lo hace sola). Verifica: el .bak existe.",
        "4. Aplica un único cambio y compruébalo con `grep` en user.reg.",
        "5. Prueba con `Logging__EventLog__LogLevel__Default=None \"{}/Contents/MacOS/Sikarugir\" \"<ruta absoluta .exe>\"` "
        "(sustituye ~ por $HOME). Verifica: aparece la ventana; una app WPF puede tardar unos segundos.".format(wrapper),
        "6. Resume qué cambiaste y cómo deshacerlo.",
        "",
        RULES,
        "- No introduzcas contraseñas ni códigos de Steam: esos los escribo yo.",
    ])
