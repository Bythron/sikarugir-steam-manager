"""Interfaz Tkinter (sin dependencias externas), mismo tema oscuro."""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import ai, core
from .controller import BG, CYAN, MUTED, PANEL, TEXT, VIOLET, Controller

FIELD = "#10111A"
BUTTON = "#262940"
MONO = ("Menlo", 11)


def button(parent, text, command, primary=False):
    # tk.Button ignora los colores en macOS; una etiqueta clicable sí los respeta.
    normal = VIOLET if primary else BUTTON
    widget = tk.Label(parent, text=text, bg=normal, fg="#FFFFFF", padx=12, pady=6, cursor="pointinghand",
                      takefocus=1, highlightthickness=1, highlightbackground=normal, highlightcolor=CYAN)
    widget.bind("<Button-1>", lambda _e: command())
    widget.bind("<space>", lambda _e: command())
    widget.bind("<Return>", lambda _e: command())
    widget.bind("<Enter>", lambda _e: widget.config(highlightbackground=CYAN))
    widget.bind("<Leave>", lambda _e: widget.config(highlightbackground=normal))
    return widget


def panel(parent, title, expand=False):
    outer = tk.Frame(parent, bg=PANEL, padx=12, pady=10)
    outer.pack(fill="both" if expand else "x", expand=expand, padx=10, pady=5)
    tk.Label(outer, text=title, bg=PANEL, fg=CYAN, anchor="w").pack(fill="x", pady=(0, 6))
    return outer


def bar(parent, *specs):
    frame = tk.Frame(parent, bg=PANEL)
    frame.pack(fill="x", pady=3)
    for text, command, primary in specs:
        button(frame, text, command, primary).pack(side="left", padx=(0, 8))
    return frame


class Window:
    def __init__(self, root, controller):
        self.root = root
        self.controller = controller
        root.title("Sikarugir Steam Manager")
        root.geometry("820x700")
        root.minsize(760, 620)
        root.configure(bg=BG)

        style = ttk.Style(root)
        style.theme_use("clam")
        # clam dibuja bordes claros por defecto: se oscurecen todos.
        style.configure(".", bordercolor=BUTTON, lightcolor=PANEL, darkcolor=PANEL, troughcolor=FIELD,
                        focuscolor=CYAN)
        style.configure("Vertical.TScrollbar", background=BUTTON, arrowcolor=CYAN, gripcount=0)
        style.map("Vertical.TScrollbar", background=[("active", VIOLET)])
        style.map("TNotebook.Tab", lightcolor=[("selected", BUTTON)])
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", background=PANEL, foreground=MUTED, padding=(16, 7), borderwidth=0)
        style.map("TNotebook.Tab", background=[("selected", BUTTON)], foreground=[("selected", CYAN)])
        style.configure("TCombobox", fieldbackground=FIELD, background=BUTTON, foreground=TEXT, arrowcolor=CYAN)
        style.map("TCombobox", fieldbackground=[("readonly", FIELD)], foreground=[("readonly", TEXT)])

        head = panel(root, "Wrapper")
        line = tk.Frame(head, bg=PANEL)
        line.pack(fill="x")
        button(line, "Actualizar", self.refresh).pack(side="right", padx=(8, 0))
        button(line, "Elegir…", self.choose).pack(side="right", padx=(8, 0))
        self.combo = ttk.Combobox(line, state="readonly")
        self.combo.pack(side="left", fill="x", expand=True)
        self.combo.bind("<<ComboboxSelected>>", lambda _e: self.run(lambda: controller.select(self.combo.get())))
        self.detected = tk.Label(head, bg=PANEL, fg=TEXT, justify="left", anchor="w", font=MONO, wraplength=760)
        self.detected.pack(fill="x", pady=(8, 0))

        self.message = tk.Label(root, bg=BG, fg=CYAN, anchor="w", padx=12)
        self.message.pack(side="bottom", fill="x", pady=(0, 6))
        tabs = ttk.Notebook(root)
        tabs.pack(fill="both", expand=True, padx=10, pady=5)
        for title, build in (("Registro", self.registry_tab), ("Acciones", self.actions_tab),
                             ("Modo IA (Copiar contexto)", self.ai_tab)):
            page = tk.Frame(tabs, bg=BG)
            tabs.add(page, text=title)
            build(page)

        self.show_state()
        root.after(4000, self.poll)

    def registry_tab(self, page):
        top = panel(page, "Avalon.Graphics")
        self.hwaccel = tk.BooleanVar()
        self.hwaccel_check = tk.Checkbutton(
            top, text="DisableHWAcceleration (arregla ventanas WPF en negro o gris)", variable=self.hwaccel,
            command=self.toggle_hwaccel, bg=PANEL, fg=TEXT, selectcolor=FIELD, activebackground=PANEL,
            activeforeground=TEXT, anchor="w", highlightthickness=0,
        )
        self.hwaccel_check.pack(fill="x")
        box = panel(page, "DllOverrides", expand=True)
        controls = tk.Frame(box, bg=PANEL)
        controls.pack(side="bottom", fill="x", pady=(8, 0))
        self.dll = tk.Entry(controls, bg=FIELD, fg=TEXT, insertbackground=CYAN, relief="flat", font=MONO,
                            highlightthickness=1, highlightbackground=BUTTON, highlightcolor=CYAN)
        self.dll.pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 8))
        self.dll.bind("<Return>", lambda _e: self.add_override())
        button(controls, "Añadir native,builtin", self.add_override, True).pack(side="left", padx=(0, 8))
        button(controls, "Quitar seleccionado", self.remove_override).pack(side="left")
        tk.Label(box, text="Nombre de la DLL sin extensión: winmm, dwmapi, xinput1_4, wsock32…",
                 bg=PANEL, fg=MUTED, anchor="w").pack(side="bottom", fill="x")
        holder = tk.Frame(box, bg=PANEL)
        holder.pack(fill="both", expand=True)
        scroll = ttk.Scrollbar(holder)
        scroll.pack(side="right", fill="y")
        self.listbox = tk.Listbox(holder, bg=FIELD, fg=TEXT, selectbackground=VIOLET, selectforeground="#FFFFFF",
                                  relief="flat", font=MONO, height=6, highlightthickness=0, exportselection=False,
                                  yscrollcommand=scroll.set)
        self.listbox.pack(side="left", fill="both", expand=True)
        scroll.config(command=self.listbox.yview)

    def actions_tab(self, page):
        box = panel(page, "Wrapper")
        bar(box, ("Abrir wrapper", lambda: self.run(lambda: core.open_wrapper(self.controller.need_wrapper())), True),
            ("Configure.app (D3DMetal / DXMT)", lambda: self.run(lambda: core.open_configure(self.controller.need_wrapper())), False))
        bar(box, ("Abrir steamapps/common", lambda: self.run(lambda: core.open_common(self.controller.need_wrapper())), False),
            ("Cerrar wineserver", self.stop, False))
        exe = panel(page, "Ejecutar un .exe")
        bar(exe, ("Lanzar .exe…", self.launch, True), ("Crear .command en el Escritorio…", self.create_command, False))

    def ai_tab(self, page):
        box = panel(page, "Texto para tu IA", expand=True)
        bar(box, ("Generar contexto", lambda: self.generate(False), True),
            ("Generar prompt para Computer Use", lambda: self.generate(True), False),
            ("Copiar al portapapeles", self.copy, False))
        tk.Label(box, text="Revisa el texto antes de pegarlo: incluye el nombre de tu usuario de Windows.",
                 bg=PANEL, fg=MUTED, anchor="w").pack(fill="x")
        self.ai_box = tk.Text(box, bg=FIELD, fg=TEXT, relief="flat", wrap="word", font=MONO, height=10,
                              highlightthickness=0, padx=8, pady=8)
        self.ai_box.pack(fill="both", expand=True, pady=(6, 0))
        self.ai_box.config(state="disabled")

    # -- estado -------------------------------------------------------------
    def show_state(self):
        c = self.controller
        self.combo["values"] = c.wrappers
        if c.wrapper:
            self.combo.set(str(c.wrapper.path))
        self.detected.config(text=c.detection_text())
        self.hwaccel.set(bool(c.status and c.status["disable_hw_acceleration"]))
        items = ["{}  =  {}".format(name, mode) for name, mode in c.overrides()]
        if list(self.listbox.get(0, "end")) != items:  # no perder selección ni scroll al refrescar
            self.listbox.delete(0, "end")
            for item in items:
                self.listbox.insert("end", item)

    def say(self, text):
        self.message.config(text=text)

    def run(self, action):
        try:
            message = action()
        except core.ManagerError as error:
            messagebox.showwarning("No se pudo completar", str(error))
        except OSError as error:
            messagebox.showerror("Error del sistema", str(error))
        else:
            if message:
                self.say(message)
        self.refresh()

    def refresh(self):
        try:
            self.controller.refresh()
        except (core.ManagerError, OSError) as error:
            self.say(str(error))
        self.show_state()

    def poll(self):
        self.refresh()
        self.root.after(4000, self.poll)

    def choose(self):
        path = filedialog.askopenfilename(
            title="Elige el wrapper .app", initialdir=str(core.Path.home() / "Applications"))
        if path:
            self.run(lambda: self.controller.select(path))

    def toggle_hwaccel(self):
        wanted = self.hwaccel.get()
        self.run(lambda: self.controller.set_hwaccel(wanted))

    def add_override(self):
        name = self.dll.get()
        if name.strip():
            self.run(lambda: self.controller.add_override(name))
            self.dll.delete(0, "end")

    def remove_override(self):
        selected = self.listbox.curselection()
        if not selected:
            return
        name = self.controller.overrides()[selected[0]][0]
        if messagebox.askyesno("Confirmar", "¿Quitar el override «{}»?".format(name)):
            self.run(lambda: self.controller.remove_override(name))

    def stop(self):
        if messagebox.askyesno("Confirmar", "Se cerrarán Steam y los juegos de este wrapper sin guardar. ¿Continuar?"):
            self.run(lambda: core.stop_wineserver(self.controller.need_wrapper()))

    def pick_exe(self):
        start = self.controller.wrapper.prefix / "drive_c" if self.controller.wrapper else core.Path.home()
        return filedialog.askopenfilename(
            title="Elige un .exe", initialdir=str(start), filetypes=[("Ejecutables de Windows", "*.exe")])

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
                if not messagebox.askyesno("Confirmar", "Ya existe {}. ¿Reemplazarlo?".format(ai.tilde(error))):
                    return None
                target = core.write_command_file(wrapper, exe, overwrite=True)
            return "Creado " + ai.tilde(target)
        self.run(action)

    def set_ai_text(self, text):
        self.ai_box.config(state="normal")
        self.ai_box.delete("1.0", "end")
        self.ai_box.insert("1.0", text)
        self.ai_box.config(state="disabled")

    def generate(self, computer_use):
        self.run(lambda: self.set_ai_text(self.controller.ai_text(computer_use)))

    def copy(self):
        if not self.ai_box.get("1.0", "end").strip():
            self.generate(False)
        text = self.ai_box.get("1.0", "end").strip()
        if text:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.say("Copiado al portapapeles.")


def run(path=None) -> int:
    root = tk.Tk()
    try:
        controller = Controller(path)
    except (core.ManagerError, OSError) as error:
        root.withdraw()
        messagebox.showerror("Sikarugir Steam Manager", str(error))
        return 2
    Window(root, controller)
    root.mainloop()
    return 0
