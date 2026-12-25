"""Interfaz PyQt6 (tema oscuro)."""

from __future__ import annotations

import sys

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QMainWindow, QMessageBox, QPlainTextEdit, QPushButton, QTabWidget, QVBoxLayout, QWidget,
)

from . import ai, core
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
QTabBar::tab {{ background: {PANEL}; color: {MUTED}; padding: 8px 18px; }}
QTabBar::tab:selected {{ color: {CYAN}; border-bottom: 2px solid {CYAN}; }}
QTabWidget::pane {{ border: none; }}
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


class Window(QMainWindow):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.setWindowTitle("Sikarugir Steam Manager")
        self.resize(820, 700)

        self.combo = QComboBox()
        self.combo.textActivated.connect(self.select)
        choose = row(self.combo, button("Elegir…", self.choose), button("Actualizar", self.refresh))
        choose.setStretch(0, 1)
        self.detected = QLabel()
        self.detected.setStyleSheet("font-family: Menlo; font-size: 12px;")

        tabs = QTabWidget()
        tabs.addTab(self.registry_tab(), "Registro")
        tabs.addTab(self.actions_tab(), "Acciones")
        tabs.addTab(self.ai_tab(), "Modo IA (Copiar contexto)")

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.addWidget(group("Wrapper", choose, self.detected))
        layout.addWidget(tabs, 1)
        self.setCentralWidget(central)

        self.show_state()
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

    def poll(self):
        if not QApplication.activeModalWidget() and not self.combo.view().isVisible():
            self.refresh()

    def select(self, path):
        self.run(lambda: self.controller.select(path))

    def choose(self):
        dialog = QFileDialog(self, "Elige el wrapper .app", str(core.Path.home() / "Applications"))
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

    def confirm(self, question):
        return QMessageBox.question(self, "Confirmar", question) == QMessageBox.StandardButton.Yes

    def stop(self):
        if self.confirm("Se cerrarán Steam y los juegos de este wrapper sin guardar. ¿Continuar?"):
            self.run(lambda: core.stop_wineserver(self.controller.need_wrapper()))

    def pick_exe(self):
        start = self.controller.wrapper.prefix / "drive_c" if self.controller.wrapper else core.Path.home()
        path, _ = QFileDialog.getOpenFileName(self, "Elige un .exe", str(start), "Ejecutables de Windows (*.exe *.EXE)")
        return path

    def launch(self):
        exe = self.pick_exe()
        if exe:
            def action():
                core.launch_exe(self.controller.need_wrapper(), exe)
                return "Lanzado. La primera ventana puede tardar unos segundos."
            self.run(action)

    def create_command(self):
        exe = self.pick_exe()
        if not exe:
            return

        def action():
            wrapper = self.controller.need_wrapper()
            try:
                target = core.write_command_file(wrapper, exe)
            except FileExistsError as error:
                if not self.confirm("Ya existe {}. ¿Reemplazarlo?".format(ai.tilde(error))):
                    return None
                target = core.write_command_file(wrapper, exe, overwrite=True)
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
