"""Estado y acciones compartidos por las dos interfaces (PyQt6 y Tkinter)."""

from __future__ import annotations

from . import ai, core, library

BG = "#0A0B10"
PANEL = "#171821"
CYAN = "#22D3EE"
VIOLET = "#8b6cff"
TEXT = "#E6E8F0"
MUTED = "#8A8FA3"


class Controller:
    def __init__(self, path=None, config=None):
        self.config = config
        self.wrapper = None
        self.status = None
        self.wrappers = [str(p) for p in core.find_wrappers()]
        chosen = path or next((w for w in self.wrappers if "steam" in w.lower()), None)
        chosen = chosen or (self.wrappers[0] if self.wrappers else None)
        if chosen:
            self.select(chosen)

    def select(self, path):
        self.wrapper = core.Wrapper(path).require()
        if str(self.wrapper.path) not in self.wrappers:
            self.wrappers.append(str(self.wrapper.path))
        self.refresh()

    def refresh(self):
        if self.wrapper:
            self.status = core.status(self.wrapper)

    def library(self) -> library.Library:
        """Se relee cada vez para que todas las pestañas vean lo mismo."""
        return library.Library(self.config)

    def env_for(self, exe) -> dict:
        return self.library().env_for(self.need_wrapper().path, exe)

    def need_wrapper(self) -> core.Wrapper:
        if not self.wrapper:
            raise core.ManagerError("Primero elige un wrapper .app.")
        return self.wrapper

    def detection_text(self) -> str:
        if not self.status:
            return "No se encontró ningún wrapper en ~/Applications.\nPulsa «Elegir…» para seleccionarlo."
        s = self.status
        return "\n".join([
            "user.reg      {}".format(ai.tilde(s["user_reg"])),
            "Usuario       {}".format(s["active_user"] or "no detectado"),
            "wineserver    {}".format("● ACTIVO — edición bloqueada" if s["wineserver_running"] else "○ detenido"),
            "Steam         {}".format("● corriendo" if s["steam_running"] else "○ detenido"),
        ] + (["Aviso         hay otro wineserver activo (CrossOver u otro wrapper)"]
             if s["other_wineserver_pids"] else []))

    def overrides(self) -> list:
        return sorted((self.status or {}).get("dll_overrides", {}).items())

    def set_hwaccel(self, disabled: bool) -> str:
        changed = core.set_hwaccel_disabled(self.need_wrapper(), disabled)
        return "Guardado en user.reg (copia en user.reg.bak)." if changed else "Ya estaba así; no se cambió nada."

    def add_override(self, name: str) -> str:
        changed = core.add_override(self.need_wrapper(), name)
        return "Override añadido (copia en user.reg.bak)." if changed else "Ese override ya existía."

    def remove_override(self, name: str) -> str:
        changed = core.remove_override(self.need_wrapper(), name)
        return "Override quitado (copia en user.reg.bak)." if changed else "Ese override no existe."

    def ai_text(self, computer_use: bool) -> str:
        self.need_wrapper()
        self.refresh()
        return (ai.computer_use_prompt if computer_use else ai.context)(self.status)
