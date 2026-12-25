"""Interfaz PyQt6 (tema oscuro)."""

from __future__ import annotations

import re
import sys

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFrame, QGridLayout, QGroupBox, QHBoxLayout,
    QInputDialog, QLabel, QLineEdit, QListWidget, QMainWindow, QMessageBox, QPlainTextEdit, QPushButton,
    QScrollArea, QTabWidget, QVBoxLayout, QWidget,
)

from pathlib import Path

from . import ai, core, pages
from .controller import BG, CYAN, MUTED, PANEL, TEXT, VIOLET, Controller

STYLE = """
QWidget {{ background: {BG}; color: {TEXT}; font-size: 13px; }}
QGroupBox {{ background: {PANEL}; border: 1px solid #262838; border-radius: 10px; margin-top: 18px; padding: 12px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 8px; color: {CYAN}; }}
QGroupBox QWidget {{ background: {PANEL}; }}
QPushButton {{ background: #222436; border: 1px solid #30334A; border-radius: 7px; padding: 7px 14px; }}
QPushButton:hover {{ border-color: {CYAN}; }}
QPushButton#primary {{ background: {VIOLET}; border: none; color: white; }}
QComboBox, QLineEdit, QListWidget, QPlainTextEdit {{ background: {BG}; border: 1px solid #30334A; border-radius: 7px; padding: 5px; }}
QComboBox:focus, QLineEdit:focus, QListWidget:focus {{ border-color: {CYAN}; }}
QListWidget::item:selected {{ background: {VIOLET}; color: white; }}
QTabBar::tab {{ background: {PANEL}; color: {MUTED}; padding: 8px 12px; }}
QTabBar::tab:selected {{ color: {CYAN}; border-bottom: 2px solid {CYAN}; }}
QTabWidget::pane {{ border: none; }}
QFrame#card {{ background: {PANEL}; border: 1px solid #262838; border-radius: 10px; }}
QFrame#card QLabel {{ background: {PANEL}; border: none; }}
QScrollArea {{ border: none; }}
""".format(BG=BG, PANEL=PANEL, CYAN=CYAN, VIOLET=VIOLET, TEXT=TEXT, MUTED=MUTED)


def button(text, slot, primary=False):
    widget = QPushButton(text)
    if primary:
        widget.setObjectName("primary")
    widget.clicked.connect(lambda _checked=False: slot())
    return widget


def row(*widgets):
    layout = QHBoxLayout()
    for widget in widgets:
        layout.addWidget(widget)
    return layout


def group(title, *items):
    box = QGroupBox(title)
    layout = QVBoxLayout(box)
    for item in items:
        if isinstance(item, QWidget):
            layout.addWidget(item)
        else:
            layout.addLayout(item)
    return box


LEVEL_COLORS = {"ok": CYAN, "warn": "#F5C451", "missing": "#FF6B81", "error": "#FF6B81"}
FILTERS = {"exe": "Ejecutables de Windows (*.exe *.EXE)", "png": "Imágenes PNG (*.png)",
           "json": "Recetas JSON (*.json)"}


def plain(name):
    return " ".join(re.sub(r"[^\w .()/+-]", " ", name).split())


def clear(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().deleteLater()


class RowList(QListWidget):
    """Lista que acepta soltar un PNG sobre una fila (para cambiar iconos)."""

    def __init__(self, on_drop):
        super().__init__()
        self.on_drop = on_drop
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event):
        if any(url.toLocalFile().lower().endswith(".png") for url in event.mimeData().urls()):
            event.acceptProposedAction()

    dragMoveEvent = dragEnterEvent

    def dropEvent(self, event):
        item = self.itemAt(event.position().toPoint())
        paths = [u.toLocalFile() for u in event.mimeData().urls() if u.toLocalFile().lower().endswith(".png")]
        if item and paths:
            event.acceptProposedAction()
            self.on_drop(item.data(256), paths[0])


class PageWidget(QWidget):
    def __init__(self, window, page):
        super().__init__()
        self.window, self.page, self.signature = window, page, None
        layout = QVBoxLayout(self)
        self.intro = QLabel(page.intro)
        self.intro.setWordWrap(True)
        self.intro.setStyleSheet("color: {};".format(MUTED))
        layout.addWidget(self.intro)
        buttons = QGridLayout()
        for index, spec in enumerate(page.buttons()):
            widget = button(spec.label, lambda s=spec: self.press(s), spec.primary)
            buttons.addWidget(widget, index // 4, index % 4)
        if page.cards:
            layout.addLayout(buttons)
            holder = QWidget()
            self.cards = QVBoxLayout(holder)
            self.cards.setContentsMargins(0, 0, 0, 0)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(holder)
            layout.addWidget(scroll, 1)
        else:
            self.list = RowList(lambda row, path: window.run(lambda: page.drop(row, path)))
            self.list.setAccessibleName(page.title)
            self.list.itemSelectionChanged.connect(self.show_detail)
            self.detail = QPlainTextEdit()
            self.detail.setReadOnly(True)
            self.detail.setMaximumHeight(130)
            self.detail.setAccessibleName("Detalle de " + page.title)
            layout.addWidget(self.list, 1)
            layout.addWidget(self.detail)
            layout.addLayout(buttons)

    def selected(self):
        # Solo la fila resaltada: la «actual» puede no estarlo y no debe recibir acciones.
        chosen = self.list.selectedItems() if not self.page.cards else []
        return chosen[0].data(256) if chosen else None

    def press(self, spec):
        row = self.selected()
        self.window.run(lambda: spec.run(row))

    def show_detail(self):
        row = self.selected()
        try:
            text = self.page.detail(row) if row else ""
        except (core.ManagerError, OSError) as error:
            text = str(error)
        if text != self.detail.toPlainText():
            self.detail.setPlainText(text)

    def refresh(self):
        try:
            rows = self.page.rows()
            self.intro.setText(self.page.intro)
        except (core.ManagerError, OSError) as error:
            rows = []
            self.intro.setText(str(error))
        signature = [(r.id, r.text, r.level, [label for label, _ in r.actions]) for r in rows]
        if signature != self.signature:  # reconstruir solo si cambia: no se pierde el foco
            self.signature = signature
            self.rebuild(rows)
        if not self.page.cards:
            self.show_detail()

    def rebuild(self, rows):
        if not self.page.cards:
            current = self.selected()
            self.list.clear()
            for row in rows:
                self.list.addItem(row.text)
                item = self.list.item(self.list.count() - 1)
                item.setData(256, row.id)
                if row.id == current:
                    self.list.setCurrentItem(item)
            return
        clear(self.cards)
        for row in rows:
            card = QFrame()
            card.setObjectName("card")
            line = QHBoxLayout(card)
            label = QLabel(row.text)
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setWordWrap(True)
            if row.level in LEVEL_COLORS:
                label.setStyleSheet("color: {};".format(LEVEL_COLORS[row.level]))
            line.addWidget(label, 1)
            for text, action in row.actions:
                widget = button(text, lambda a=action: self.window.run(a))
                # Sin «:» ni comas: algunas herramientas de accesibilidad ocultan esos nombres.
                widget.setAccessibleName(plain("{} {}".format(text, row.name or row.text)))
                line.addWidget(widget)
            self.cards.addWidget(card)
        self.cards.addStretch(1)


class Window(QMainWindow):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.setWindowTitle("Sikarugir Steam Manager")
        self.resize(980, 760)

        self.combo = QComboBox()
        self.combo.textActivated.connect(self.select)
        choose = row(self.combo, button("Elegir…", self.choose), button("Actualizar", self.refresh))
        choose.setStretch(0, 1)
        self.detected = QLabel()
        self.detected.setStyleSheet("font-family: Menlo; font-size: 12px;")

        self.tabs = tabs = QTabWidget()
        self.pages = {page.key: PageWidget(self, page) for page in pages.build(controller, self)}
        for key in ("setup", "library"):
            tabs.addTab(self.pages[key], self.pages[key].page.title)
        tabs.addTab(self.registry_tab(), "Registro")
        for key in ("snapshots", "recipes"):
            tabs.addTab(self.pages[key], self.pages[key].page.title)
        tabs.addTab(self.actions_tab(), "Acciones")
        for key in ("doctor", "tools"):
            tabs.addTab(self.pages[key], self.pages[key].page.title)
        self.ai_page = self.ai_tab()
        tabs.addTab(self.ai_page, "Modo IA (Copiar contexto)")

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.addWidget(group("Wrapper", choose, self.detected))
        layout.addWidget(tabs, 1)
        self.setCentralWidget(central)

        self.show_state()
        tabs.currentChanged.connect(lambda _index: self.refresh_page())
        self.refresh_page()
        timer = QTimer(self)
        timer.timeout.connect(self.poll)
        timer.start(4000)

    def registry_tab(self):
        self.hwaccel = QCheckBox("DisableHWAcceleration (arregla ventanas WPF en negro o gris)")
        self.hwaccel.toggled.connect(self.toggle_hwaccel)
        self.overrides = QListWidget()
        self.dll = QLineEdit()
        self.dll.setPlaceholderText("winmm, dwmapi, xinput1_4, wsock32…")
        self.dll.returnPressed.connect(self.add_override)
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(group("Avalon.Graphics", self.hwaccel))
        layout.addWidget(group(
            "DllOverrides", self.overrides,
            row(self.dll, button("Añadir native,builtin", self.add_override, True),
                button("Quitar seleccionado", self.remove_override)),
        ), 1)
        return page

    def actions_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(group(
            "Wrapper",
            row(button("Abrir wrapper", lambda: self.run(lambda: core.open_wrapper(self.controller.need_wrapper())), True),
                button("Configure.app (D3DMetal / DXMT)", lambda: self.run(lambda: core.open_configure(self.controller.need_wrapper())))),
            row(button("Abrir steamapps/common", lambda: self.run(lambda: core.open_common(self.controller.need_wrapper()))),
                button("Cerrar wineserver", self.stop)),
        ))
        layout.addWidget(group(
            "Ejecutar un .exe",
            button("Lanzar .exe…", self.launch, True),
            button("Crear .command en el Escritorio…", self.create_command),
        ))
        layout.addStretch(1)
        return page

    def ai_tab(self):
        self.ai_text = QPlainTextEdit()
        self.ai_text.setReadOnly(True)
        self.ai_text.setPlaceholderText("Genera un texto con el estado real de tu wrapper para pegarlo en tu IA.")
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addLayout(row(
            button("Generar contexto", lambda: self.generate(False), True),
            button("Generar prompt para Computer Use", lambda: self.generate(True)),
            button("Copiar al portapapeles", self.copy),
        ))
        note = QLabel("Revisa el texto antes de pegarlo: incluye el nombre de tu usuario de Windows.")
        note.setStyleSheet("color: {};".format(MUTED))
        layout.addWidget(note)
        layout.addWidget(self.ai_text, 1)
        return page

    # -- estado -------------------------------------------------------------
    def show_state(self):
        c = self.controller
        self.combo.clear()
        for path in c.wrappers:
            self.combo.addItem(path)
        if c.wrapper:
            self.combo.setCurrentText(str(c.wrapper.path))
        self.detected.setText(c.detection_text())
        # Sin señales: refrescar la vista no debe escribir en el registro.
        self.hwaccel.blockSignals(True)
        self.hwaccel.setChecked(bool(c.status and c.status["disable_hw_acceleration"]))
        self.hwaccel.blockSignals(False)
        current = self.overrides.currentItem().data(256) if self.overrides.currentItem() else None
        self.overrides.clear()
        for name, mode in c.overrides():
            self.overrides.addItem("{}  =  {}".format(name, mode))
            item = self.overrides.item(self.overrides.count() - 1)
            item.setData(256, name)
            if name == current:
                self.overrides.setCurrentItem(item)

    def refresh_page(self):
        page = self.tabs.currentWidget()
        if isinstance(page, PageWidget):
            page.refresh()

    # -- lo que piden las páginas -------------------------------------------
    def ask_text(self, title, label, initial="", multiline=False):
        ask = QInputDialog.getMultiLineText if multiline else QInputDialog.getText
        if multiline:
            text, accepted = ask(self, title, label, initial or "")
        else:
            text, accepted = ask(self, title, label, QLineEdit.EchoMode.Normal, initial or "")
        return text if accepted else None

    def ask_choice(self, title, label, options):
        text, accepted = QInputDialog.getItem(self, title, label, list(options), 0, False)
        return text if accepted else None

    def open_file(self, title, start, kind):
        if kind == "app":
            dialog = QFileDialog(self, title, str(start))
            dialog.setFileMode(QFileDialog.FileMode.ExistingFile)
            dialog.setNameFilter("Wrappers (*.app)")
            return dialog.selectedFiles()[0] if dialog.exec() else ""
        return QFileDialog.getOpenFileName(self, title, str(start), FILTERS[kind])[0]

    def save_file(self, title, suggestion):
        return QFileDialog.getSaveFileName(self, title, str(Path.home() / suggestion), FILTERS["json"])[0]

    def show_ai(self, text):
        self.ai_text.setPlainText(text)
        self.tabs.setCurrentWidget(self.ai_page)

    def run(self, action):
        """Ejecuta una acción, muestra su resultado o error y refresca."""
        try:
            message = action()
        except core.ManagerError as error:
            QMessageBox.warning(self, "No se pudo completar", str(error))
        except OSError as error:
            QMessageBox.critical(self, "Error del sistema", str(error))
        else:
            if message:
                self.statusBar().showMessage(message, 8000)
        self.refresh()

    def refresh(self):
        try:
            self.controller.refresh()
        except (core.ManagerError, OSError) as error:
            self.statusBar().showMessage(str(error), 8000)
        self.show_state()
        self.refresh_page()

    def poll(self):
        if not QApplication.activeModalWidget() and not self.combo.view().isVisible():
            self.refresh()

    def select(self, path):
        self.run(lambda: self.controller.select(path))

    def choose(self):
        dialog = QFileDialog(self, "Elige el wrapper .app", str(Path.home() / "Applications"))
        dialog.setFileMode(QFileDialog.FileMode.ExistingFile)
        # El diálogo nativo de macOS trata los .app como archivos seleccionables.
        dialog.setNameFilter("Wrappers (*.app)")
        if dialog.exec():
            self.select(dialog.selectedFiles()[0])

    def toggle_hwaccel(self, checked):
        self.run(lambda: self.controller.set_hwaccel(checked))

    def add_override(self):
        name = self.dll.text()
        if name.strip():
            self.run(lambda: self.controller.add_override(name))
            self.dll.clear()

    def remove_override(self):
        item = self.overrides.currentItem()
        if item and self.confirm("¿Quitar el override «{}»?".format(item.data(256))):
            self.run(lambda: self.controller.remove_override(item.data(256)))

    def copy_text(self, text):
        QApplication.clipboard().setText(text)

    def confirm_box(self, question):
        buttons = QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        box = QMessageBox(QMessageBox.Icon.Question, "Confirmar", "", buttons, self)
        box.setTextFormat(Qt.TextFormat.PlainText)  # el texto puede venir de una receta ajena
        box.setText(question)
        return box

    def confirm(self, question):
        return self.confirm_box(question).exec() == QMessageBox.StandardButton.Yes

    def stop(self):
        if self.confirm("Se cerrarán Steam y los juegos de este wrapper sin guardar. ¿Continuar?"):
            self.run(lambda: core.stop_wineserver(self.controller.need_wrapper()))

    def pick_exe(self):
        start = self.controller.wrapper.prefix / "drive_c" if self.controller.wrapper else Path.home()
        path, _ = QFileDialog.getOpenFileName(self, "Elige un .exe", str(start), "Ejecutables de Windows (*.exe *.EXE)")
        return path

    def launch(self):
        exe = self.pick_exe()
        if exe:
            def action():
                core.launch_exe(self.controller.need_wrapper(), exe, env=self.controller.env_for(exe))
                return "Lanzado. La primera ventana puede tardar unos segundos."
            self.run(action)

    def create_command(self):
        exe = self.pick_exe()
        if not exe:
            return

        def action():
            wrapper = self.controller.need_wrapper()
            try:
                target = core.write_command_file(wrapper, exe, env=self.controller.env_for(exe))
            except FileExistsError as error:
                if not self.confirm("Ya existe {}. ¿Reemplazarlo?".format(ai.tilde(error))):
                    return None
                target = core.write_command_file(wrapper, exe, overwrite=True,
                                                 env=self.controller.env_for(exe))
            return "Creado " + ai.tilde(target)
        self.run(action)

    def generate(self, computer_use):
        self.run(lambda: self.ai_text.setPlainText(self.controller.ai_text(computer_use)))

    def copy(self):
        if not self.ai_text.toPlainText():
            self.generate(False)
        if self.ai_text.toPlainText():
            QApplication.clipboard().setText(self.ai_text.toPlainText())
            self.statusBar().showMessage("Copiado al portapapeles.", 5000)


def run(path=None) -> int:
    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    try:
        controller = Controller(path)
    except (core.ManagerError, OSError) as error:
        QMessageBox.critical(None, "Sikarugir Steam Manager", str(error))
        return 2
    window = Window(controller)
    window.show()
    return app.exec()
