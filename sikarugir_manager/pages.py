"""Pestañas nuevas descritas sin toolkit; PyQt6 y Tkinter solo las dibujan.

Una página es de «tarjetas» (cada fila con sus botones) o de «lista» (se elige una fila y se
usan los botones de abajo). `ui` es la ventana: sabe preguntar, elegir archivos y copiar.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from . import ai, catalog, checklist, core, doctor, library, recipes, snapshots

RECIPES_DIR = Path(__file__).resolve().parent.parent / "recipes"


# Nombres cortos para lectores de pantalla (el texto completo ya está en la tarjeta).
SHORT_NAMES = {
    "system": "Sistema", "tools": "Homebrew", "wrapper": "Wrapper", "registry": "Registro",
    "renderer": "Gráficos", "wineserver": "wineserver", "rosetta": "Rosetta", "location": "Ubicación",
    "launcher": "Lanzador", "other_wine": "otro wineserver", "gui": "Interfaz",
}


@dataclass
class Row:
    id: str
    text: str
    level: str = ""  # "ok", "warn", "missing" o "error"
    actions: list = field(default_factory=list)  # [(etiqueta, función sin argumentos)]
    name: str = ""  # nombre corto para lectores de pantalla


@dataclass
class Button:
    label: str
    run: object  # función(id de fila o None) -> mensaje o None
    primary: bool = False


class Page:
    key = title = intro = ""
    cards = False

    def __init__(self, controller, ui):
        self.controller = controller
        self.ui = ui

    def rows(self) -> list:
        return []

    def detail(self, row_id) -> str:
        return ""

    def buttons(self) -> list:
        return []

    def drop(self, row_id, path):
        return None

    # -- ayudas --------------------------------------------------------------
    def _stop_wineserver(self):
        if self.ui.confirm("Se cerrarán Steam y los juegos de este wrapper sin guardar. ¿Continuar?"):
            return core.stop_wineserver(self.controller.need_wrapper())
        return None


class SetupPage(Page):
    key, title, cards = "setup", "Setup", True
    intro = "Desde cero hasta jugar: se comprueba solo. Resuelve los pasos de arriba abajo."

    def rows(self):
        result = []
        for step in checklist.steps(self.controller.wrapper):
            text = "[{}] {} — {}".format(checklist.LABELS[step.state], step.title, step.detail)
            actions = [(step.action_label, lambda s=step: self._act(s))] if step.action else []
            result.append(Row(step.id, text, step.state, actions, SHORT_NAMES[step.id]))
        return result

    def _act(self, step):
        kind, value = step.action
        if kind == "copy":
            self.ui.copy_text(value)
            return "Comando copiado. Pégalo en Terminal."
        if kind == "url":
            core.open_url(value)
        elif kind == "open":
            core.open_path(value)
        elif kind == "configure":
            core.open_configure(self.controller.need_wrapper())
        elif kind == "stop":
            return self._stop_wineserver()
        return None


class LibraryPage(Page):
    key, title = "library", "Biblioteca"
    intro = ("Ordena wrappers y .exe en carpetas. «Quitar» solo olvida la entrada: no borra archivos. "
             "Las variables se usan al lanzar un .exe y en los .command, no al abrir el wrapper.")

    def rows(self):
        lib = self.controller.library()
        order = {name: index for index, name in enumerate(lib.folders)}
        rows = []
        for item in sorted(lib.items, key=lambda i: (order.get(i.folder, len(order)), i.name.lower())):
            extra = " · " + item.backend if item.backend else ""
            kind = "wrapper" if item.kind == "wrapper" else ".exe"
            rows.append(Row(item.id, "{}  ›  {}  ({}){}".format(item.folder or "Sin carpeta", item.name, kind, extra)))
        return rows

    def detail(self, row_id):
        item = self.controller.library().get(row_id)
        lines = [ai.tilde(item.path), "Backend: " + (item.backend or "sin anotar")]
        lines += ["{}={}".format(*pair) for pair in sorted(item.env.items())]
        if item.notes:
            lines += ["", item.notes]
        return "\n".join(lines)

    def buttons(self):
        return [
            Button("Abrir o lanzar", self._launch, True), Button("Añadir wrapper…", self._add_wrapper),
            Button("Añadir .exe…", self._add_exe), Button("Notas y variables…", self._notes),
            Button("Mover a carpeta…", self._move), Button("Nueva carpeta…", self._new_folder),
            Button("Renombrar carpeta…", self._rename_folder), Button("Quitar carpeta…", self._remove_folder),
            Button("Cambiar icono (.png)…", self._icon), Button("Restaurar icono", self._restore_icon),
            Button("Crear .command", self._command), Button("Quitar de la biblioteca", self._remove),
        ]

    def _folder(self, lib, title):
        none = "(sin carpeta)"
        choice = self.ui.ask_choice(title, "Carpeta", [none] + lib.folders)
        return None if choice is None else ("" if choice == none else choice)

    def _add_wrapper(self, _row):
        path = self.ui.open_file("Elige un wrapper .app", Path.home() / "Applications", "app")
        if not path:
            return None
        lib = self.controller.library()
        folder = self._folder(lib, "Añadir wrapper")
        if folder is None:
            return None
        return "Añadido: " + lib.add_wrapper(path, folder).name

    def _add_exe(self, _row):
        wrapper = self.controller.need_wrapper()
        path = self.ui.open_file("Elige un .exe del wrapper", wrapper.prefix / "drive_c", "exe")
        if not path:
            return None
        lib = self.controller.library()
        folder = self._folder(lib, "Añadir .exe")
        if folder is None:
            return None
        return "Añadido: " + lib.add_exe(wrapper, path, folder).name

    def _launch(self, row):
        lib = self.controller.library()
        item = lib.get(row)
        if item.kind == "wrapper":
            core.open_wrapper(core.Wrapper(item.path).require())
        else:
            core.launch_exe(core.Wrapper(item.wrapper), item.path, env=lib.env_for(item.wrapper, item.path))
        return "Lanzado: " + item.name

    def _notes(self, row):
        lib = self.controller.library()
        item = lib.get(row)
        notes = self.ui.ask_text("Notas", "Qué recordar de " + item.name, item.notes, multiline=True)
        if notes is None:
            return None
        backend = self.ui.ask_choice("Backend", "El que mejor rinde", ["sin anotar", "DXMT", "D3DMetal", "DXVK"])
        if backend is None:
            return None
        current = "\n".join("{}={}".format(*pair) for pair in sorted(item.env.items()))
        text = self.ui.ask_text("Variables de entorno", "Una NOMBRE=VALOR por línea", current, multiline=True)
        if text is None:
            return None
        env = {}
        for line in filter(None, (part.strip() for part in text.splitlines())):
            name, separator, value = line.partition("=")
            if not separator:
                raise core.ManagerError("Falta «=» en: " + line)
            env[name.strip()] = value
        lib.set_notes(row, notes, "" if backend == "sin anotar" else backend, env)
        return "Notas guardadas."

    def _move(self, row):
        lib = self.controller.library()
        lib.get(row)
        folder = self._folder(lib, "Mover")
        if folder is None:
            return None
        lib.move(row, folder)
        return "Movido."

    def _new_folder(self, _row):
        name = self.ui.ask_text("Nueva carpeta", "Nombre")
        if name is None:
            return None
        self.controller.library().add_folder(name)
        return "Carpeta creada."

    def _rename_folder(self, _row):
        lib = self.controller.library()
        old = self.ui.ask_choice("Renombrar carpeta", "Carpeta", lib.folders)
        new = self.ui.ask_text("Renombrar carpeta", "Nuevo nombre", old) if old else None
        if new is None:
            return None
        lib.rename_folder(old, new)
        return "Carpeta renombrada."

    def _remove_folder(self, _row):
        lib = self.controller.library()
        name = self.ui.ask_choice("Quitar carpeta", "Sus entradas pasan a «Sin carpeta»", lib.folders)
        if name is None:
            return None
        lib.remove_folder(name)
        return "Carpeta quitada."

    def _remove(self, row):
        lib = self.controller.library()
        item = lib.get(row)
        if not self.ui.confirm("¿Quitar «{}» de la biblioteca? No se borra ningún archivo.".format(item.name)):
            return None
        lib.remove(row)
        return "Quitado de la biblioteca."

    def _wrapper_item(self, row):
        item = self.controller.library().get(row)
        if item.kind != "wrapper":
            raise core.ManagerError("Solo los wrappers .app tienen icono propio.")
        return item, core.Wrapper(item.path)

    def _set_icon(self, row, png):
        item, wrapper = self._wrapper_item(row)
        if not self.ui.confirm("Se cambiará el icono de «{}» (se guarda el anterior). ¿Continuar?".format(item.name)):
            return None
        library.set_icon(wrapper, png, self.controller.config)
        return "Icono cambiado. Finder puede tardar en refrescarlo."

    def _icon(self, row):
        self._wrapper_item(row)
        png = self.ui.open_file("Elige un PNG", Path.home() / "Pictures", "png")
        return self._set_icon(row, png) if png else None

    def drop(self, row_id, path):
        return self._set_icon(row_id, path)

    def _restore_icon(self, row):
        item, wrapper = self._wrapper_item(row)
        if not self.ui.confirm("¿Recuperar el icono original de «{}»?".format(item.name)):
            return None
        library.restore_icon(wrapper, self.controller.config)
        return "Icono original recuperado."

    def _command(self, row):
        lib = self.controller.library()
        item = lib.get(row)
        if item.kind != "exe":
            raise core.ManagerError("Elige una entrada .exe.")
        wrapper, env = core.Wrapper(item.wrapper), lib.env_for(item.wrapper, item.path)
        try:
            target = core.write_command_file(wrapper, item.path, env=env)
        except FileExistsError as error:
            if not self.ui.confirm("Ya existe {}. ¿Reemplazarlo?".format(ai.tilde(error))):
                return None
            target = core.write_command_file(wrapper, item.path, overwrite=True, env=env)
        return "Creado " + ai.tilde(target)


class SnapshotsPage(Page):
    key, title = "snapshots", "Snapshots"
    intro = "Puntos de control de user.reg del wrapper elegido. Restaurar sustituye el archivo completo."

    def _store(self):
        return snapshots.SnapshotStore(self.controller.config)

    def _get(self, row_id):
        for snapshot in self._store().list(self.controller.need_wrapper()):
            if snapshot.id == row_id:
                return snapshot
        raise core.ManagerError("Elige primero un snapshot.")

    def rows(self):
        if not self.controller.wrapper:
            return []
        return [Row(s.id, s.label()) for s in self._store().list(self.controller.wrapper)]

    def detail(self, row_id):
        lines = self._store().diff(self.controller.need_wrapper(), self._get(row_id))
        return "\n".join(["Cambios desde este punto:"] + lines) if lines else \
            "Sin cambios en Avalon.Graphics ni DllOverrides desde este punto."

    def buttons(self):
        return [Button("Guardar snapshot…", self._create, True), Button("Restaurar", self._restore)]

    def _create(self, _row):
        wrapper = self.controller.need_wrapper()
        name = self.ui.ask_text("Nuevo snapshot", "Nombre", "antes-de-cambiar-overrides")
        if name is None:
            return None
        return "Guardado: " + self._store().create(wrapper, name).name

    def _restore(self, row):
        snapshot = self._get(row)
        if not self.ui.confirm("¿Restaurar «{}»? El user.reg actual queda en user.reg.bak.".format(snapshot.name)):
            return None
        changed = self._store().restore(self.controller.need_wrapper(), snapshot)
        return "Restaurado." if changed else "user.reg ya era idéntico a ese snapshot."


class RecipesPage(Page):
    key, title = "recipes", "Recetas"
    intro = "Configuraciones en JSON (solo metadatos). Antes de aplicar se guarda un snapshot."

    def rows(self):
        return [Row(path.name, path.stem) for path in sorted(RECIPES_DIR.glob("*.json"))]

    def detail(self, row_id):
        return recipes.describe(recipes.load(RECIPES_DIR / Path(row_id).name))

    def buttons(self):
        return [Button("Aplicar receta", self._apply_bundled, True), Button("Importar receta…", self._import),
                Button("Exportar la configuración actual…", self._export)]

    def _apply_bundled(self, row):
        if not row:
            raise core.ManagerError("Elige una receta de la lista.")
        return self._apply(recipes.load(RECIPES_DIR / Path(row).name))

    def _import(self, _row):
        path = self.ui.open_file("Elige una receta", Path.home() / "Downloads", "json")
        return self._apply(recipes.load(path)) if path else None

    def _apply(self, recipe):
        wrapper = self.controller.need_wrapper()
        if not self.ui.confirm(recipes.describe(recipe) + "\n\n¿Aplicar a {}?".format(wrapper.path.name)):
            return None
        lib = self.controller.library()  # si el índice está dañado, falla antes de tocar el registro
        snapshot = recipes.apply(wrapper, recipe, snapshots.SnapshotStore(self.controller.config))
        if recipe.env:
            lib.merge_wrapper_env(wrapper.path, recipe.env)
        parts = ["Receta aplicada (snapshot previo guardado)." if snapshot else "El registro ya estaba así."]
        if recipe.env:
            parts.append("Variables guardadas en la biblioteca.")
        if recipe.backend and recipe.backend != recipes.current_backend(wrapper):
            parts.append("Cambia a {} en Configure.app.".format(recipe.backend))
        return " ".join(parts)

    def _export(self, _row):
        wrapper = self.controller.need_wrapper()
        name = self.ui.ask_text("Exportar receta", "Nombre", wrapper.path.stem)
        description = None if name is None else self.ui.ask_text("Exportar receta", "Descripción")
        if description is None:
            return None
        target = self.ui.save_file("Guardar receta", "receta.json")
        if not target:
            return None
        env = self.controller.library().env_for(wrapper.path)
        recipes.save(recipes.export(wrapper, name, description, env), target)
        return "Receta exportada: " + ai.tilde(target)


class DoctorPage(Page):
    key, title, cards = "doctor", "Doctor", True
    intro = "Comprueba los fallos conocidos. Cada arreglo pide confirmación cuando cambia algo."

    def __init__(self, controller, ui):
        super().__init__(controller, ui)
        self.findings = []

    def rows(self):
        labels = {"ok": "[OK]", "warn": "[Aviso]", "error": "[Error]"}
        rows = []
        for finding in self.findings:
            detail = " — " + finding.detail.replace(str(Path.home()) + "/", "~/") if finding.detail else ""
            actions = [(finding.fix_label, lambda f=finding: self._fix(f))] if finding.fix else []
            rows.append(Row(finding.id, "{} {}{}".format(labels[finding.level], finding.title, detail),
                            finding.level, actions, SHORT_NAMES[finding.id]))
        return rows

    def buttons(self):
        return [Button("Diagnosticar", self._run, True), Button("Enviar diagnóstico a Modo IA", self._send)]

    def _run(self, _row):
        self.findings = doctor.run(self.controller.wrapper)
        problems = sum(f.level != "ok" for f in self.findings)
        return "Diagnóstico completo: {} por revisar.".format(problems)

    def _fix(self, finding):
        if finding.fix == "copy_rosetta":
            self.ui.copy_text(doctor.ROSETTA_COMMAND)
            return "Comando copiado."
        if finding.fix == "reveal":
            wrapper = self.controller.wrapper
            home_apps = (Path.home() / "Applications").resolve()
            if wrapper and home_apps not in wrapper.path.resolve().parents:
                core.reveal_path(wrapper.path)
            else:
                core.open_path("/Applications")
            return None
        if finding.fix == "stop_wineserver":
            message = self._stop_wineserver()
        elif finding.fix == "restore_bak" and not self.ui.confirm("¿Sustituir user.reg por user.reg.bak?"):
            return None
        else:
            message = doctor.apply_fix(finding.fix, self.controller.need_wrapper())
        self.findings = doctor.run(self.controller.wrapper)
        return message

    def _send(self, _row):
        self._run(None)
        text = doctor.report_text(self.findings)
        if self.controller.wrapper:
            self.controller.refresh()
            text = ai.context(self.controller.status) + "\n\n" + text
        else:
            text += "\n\n" + ai.RULES
        self.ui.copy_text(text)
        self.ui.show_ai(text)
        return "Informe copiado al portapapeles. Revísalo antes de pegarlo."


class ToolsPage(Page):
    key, title, cards = "tools", "Herramientas", True
    intro = "Páginas oficiales. No se descarga nada solo: baja el instalador y ejecútalo desde aquí."

    def rows(self):
        rows = []
        for entry in catalog.ENTRIES:
            actions = [("Abrir página oficial", lambda u=entry.url: core.open_url(u))]
            if entry.command:
                actions.append(("Copiar comando", lambda c=entry.command: self._copy(c)))
            rows.append(Row(entry.name, "{} — {}".format(entry.name, entry.detail), "", actions, entry.short or entry.name))
        return rows

    def _copy(self, command):
        self.ui.copy_text(command)
        return "Comando copiado (ajusta el nombre del wrapper si es otro)."

    def buttons(self):
        return [Button("Ejecutar un instalador .exe descargado…", self._install, True)]

    def _install(self, _row):
        wrapper = self.controller.need_wrapper()
        path = self.ui.open_file("Elige el instalador .exe", Path.home() / "Downloads", "exe")
        if not path or not self.ui.confirm("¿Ejecutar {} dentro de {}?".format(Path(path).name, wrapper.path.name)):
            return None
        core.launch_exe(wrapper, path, env=self.controller.env_for(path))
        return "Instalador lanzado."


def build(controller, ui) -> list:
    return [cls(controller, ui) for cls in
            (SetupPage, LibraryPage, SnapshotsPage, RecipesPage, DoctorPage, ToolsPage)]
