"""Interfaz Tkinter (sin dependencias externas), mismo tema oscuro."""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from pathlib import Path

from . import ai, core, pages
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


LEVEL_COLORS = {"ok": CYAN, "warn": "#F5C451", "missing": "#FF6B81", "error": "#FF6B81"}
FILE_TYPES = {"exe": [("Ejecutables de Windows", "*.exe")], "png": [("Imágenes PNG", "*.png")],
              "json": [("Recetas JSON", "*.json")]}


class PageFrame(tk.Frame):
    def __init__(self, parent, window, page):
        super().__init__(parent, bg=BG)
        self.window, self.page, self.signature, self.cards, self.ids = window, page, None, [], []
        self.intro = tk.Label(self, text=page.intro, bg=BG, fg=MUTED, justify="left", anchor="w", wraplength=880)
        self.intro.pack(fill="x", padx=10, pady=6)
        buttons = tk.Frame(self, bg=BG)
        for index, spec in enumerate(page.buttons()):
            widget = button(buttons, spec.label, lambda s=spec: self.press(s), spec.primary)
            widget.grid(row=index // 4, column=index % 4, padx=3, pady=3, sticky="ew")
        if page.cards:
            buttons.pack(fill="x", padx=10)
            self.canvas = tk.Canvas(self, bg=BG, highlightthickness=0)
            scroll = ttk.Scrollbar(self, command=self.canvas.yview)
            self.canvas.configure(yscrollcommand=scroll.set)
            scroll.pack(side="right", fill="y")
            self.canvas.pack(fill="both", expand=True, padx=10, pady=5)
            self.inner = tk.Frame(self.canvas, bg=BG)
            inside = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
            self.inner.bind("<Configure>",
                            lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
            self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(inside, width=e.width))
            self.canvas.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(-1 if e.delta > 0 else 1, "units"))
        else:
            buttons.pack(side="bottom", fill="x", padx=10, pady=5)
            self.detail = tk.Text(self, bg=FIELD, fg=TEXT, relief="flat", wrap="word", font=MONO, height=6,
                                  highlightthickness=0, padx=8, pady=6, state="disabled")
            self.detail.pack(side="bottom", fill="x", padx=10, pady=5)
            self.list = tk.Listbox(self, bg=FIELD, fg=TEXT, selectbackground=VIOLET, selectforeground="#FFFFFF",
                                   relief="flat", font=MONO, height=6, highlightthickness=1,
                                   highlightbackground=BUTTON, highlightcolor=CYAN, exportselection=False)
            self.list.pack(fill="both", expand=True, padx=10)
            self.list.bind("<<ListboxSelect>>", lambda _e: self.show_detail())

    def selected(self):
        if self.page.cards:
            return None
        chosen = self.list.curselection()
        return self.ids[chosen[0]] if chosen else None

    def press(self, spec):
        row = self.selected()
        self.window.run(lambda: spec.run(row))

    def show_detail(self):
        row = self.selected()
        try:
            text = self.page.detail(row) if row else ""
        except (core.ManagerError, OSError) as error:
            text = str(error)
        self.detail.config(state="normal")
        self.detail.delete("1.0", "end")
        self.detail.insert("1.0", text)
        self.detail.config(state="disabled")

    def refresh(self):
        try:
            rows = self.page.rows()
            self.intro.config(text=self.page.intro)
        except (core.ManagerError, OSError) as error:
            rows = []
            self.intro.config(text=str(error))
        signature = [(r.id, r.text, r.level, [label for label, _ in r.actions]) for r in rows]
        if signature != self.signature:
            self.signature = signature
            self.rebuild(rows)
        if not self.page.cards:
            self.show_detail()

    def rebuild(self, rows):
        if not self.page.cards:
            current = self.selected()
            self.ids = [row.id for row in rows]
            self.list.delete(0, "end")
            for row in rows:
                self.list.insert("end", row.text)
            if current in self.ids:
                self.list.selection_set(self.ids.index(current))
            return
        for card in self.cards:
            card.destroy()
        self.cards = []
        for row in rows:
            card = tk.Frame(self.inner, bg=PANEL, padx=10, pady=8)
            card.pack(fill="x", pady=3)
            self.cards.append(card)
            for text, action in reversed(row.actions):
                button(card, text, lambda a=action: self.window.run(a)).pack(side="right", padx=(6, 0))
            tk.Label(card, text=row.text, bg=PANEL, fg=LEVEL_COLORS.get(row.level, TEXT), justify="left",
                     anchor="w", wraplength=880 - 200 * len(row.actions)).pack(side="left", fill="x", expand=True)


class Window:
    def __init__(self, root, controller):
        self.root = root
        self.controller = controller
        root.title("Sikarugir Steam Manager")
        root.geometry("960x760")
        root.minsize(900, 680)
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
        style.configure("TNotebook.Tab", background=PANEL, foreground=MUTED, padding=(10, 7), borderwidth=0)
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
        self.tabs = tabs = ttk.Notebook(root)
        tabs.pack(fill="both", expand=True, padx=10, pady=5)
        self.pages = {page.key: PageFrame(tabs, self, page) for page in pages.build(controller, self)}

        def classic(title, build):
            frame = tk.Frame(tabs, bg=BG)
            tabs.add(frame, text=title)
            build(frame)
            return frame

        def described(*keys):
            for key in keys:
                tabs.add(self.pages[key], text=self.pages[key].page.title)

        described("setup", "library")
        classic("Registro", self.registry_tab)
        described("snapshots", "recipes")
        classic("Acciones", self.actions_tab)
        described("doctor", "tools")
        self.ai_page = classic("Modo IA", self.ai_tab)

        self.show_state()
        tabs.bind("<<NotebookTabChanged>>", lambda _e: self.refresh_page())
        self.refresh_page()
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

    def refresh_page(self):
        current = self.tabs.select()
        for page in self.pages.values():
            if str(page) == current:
                page.refresh()

    # -- lo que piden las páginas -------------------------------------------
    def _dialog(self, title, label, make, read):
        """Cuadro modal oscuro. make crea el control; read devuelve su valor."""
        window = tk.Toplevel(self.root, bg=PANEL, padx=14, pady=12)
        window.title(title)
        window.transient(self.root)
        tk.Label(window, text=label, bg=PANEL, fg=TEXT, anchor="w").pack(fill="x", pady=(0, 6))
        field = make(window)
        field.pack(fill="both", expand=True)
        result = []

        def accept():
            result.append(read(field))
            window.destroy()

        row = tk.Frame(window, bg=PANEL)
        row.pack(fill="x", pady=(10, 0))
        button(row, "Aceptar", accept, True).pack(side="right")
        button(row, "Cancelar", window.destroy).pack(side="right", padx=8)
        window.bind("<Escape>", lambda _e: window.destroy())
        window.bind("<Command-Return>", lambda _e: accept())
        if isinstance(field, tk.Entry):
            field.bind("<Return>", lambda _e: accept())
        field.focus_set()
        window.wait_visibility()
        window.grab_set()
        self.root.wait_window(window)
        return result[0] if result else None

    def ask_text(self, title, label, initial="", multiline=False):
        def make(parent):
            if multiline:
                field = tk.Text(parent, bg=FIELD, fg=TEXT, insertbackground=CYAN, width=56, height=8, font=MONO)
                field.insert("1.0", initial or "")
            else:
                field = tk.Entry(parent, bg=FIELD, fg=TEXT, insertbackground=CYAN, width=48, font=MONO)
                field.insert(0, initial or "")
            return field

        read = (lambda f: f.get("1.0", "end-1c")) if multiline else (lambda f: f.get())
        return self._dialog(title, label, make, read)

    def ask_choice(self, title, label, options):
        def make(parent):
            field = ttk.Combobox(parent, state="readonly", values=list(options), width=44)
            field.current(0) if options else None
            return field

        return self._dialog(title, label, make, lambda f: f.get() or None)

    def open_file(self, title, start, kind):
        options = {"filetypes": FILE_TYPES[kind]} if kind in FILE_TYPES else {}
        return filedialog.askopenfilename(title=title, initialdir=str(start), **options) or ""

    def save_file(self, title, suggestion):
        return filedialog.asksaveasfilename(title=title, initialdir=str(Path.home()), initialfile=suggestion,
                                            defaultextension=".json") or ""

    def confirm(self, question):
        return messagebox.askyesno("Confirmar", question)

    def copy_text(self, text):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)

    def show_ai(self, text):
        self.set_ai_text(text)
        self.tabs.select(self.ai_page)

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
        self.refresh_page()

    def poll(self):
        self.refresh()
        self.root.after(4000, self.poll)

    def choose(self):
        path = filedialog.askopenfilename(
            title="Elige el wrapper .app", initialdir=str(Path.home() / "Applications"))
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
        start = self.controller.wrapper.prefix / "drive_c" if self.controller.wrapper else Path.home()
        return filedialog.askopenfilename(
            title="Elige un .exe", initialdir=str(start), filetypes=[("Ejecutables de Windows", "*.exe")])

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
                if not messagebox.askyesno("Confirmar", "Ya existe {}. ¿Reemplazarlo?".format(ai.tilde(error))):
                    return None
                target = core.write_command_file(wrapper, exe, overwrite=True,
                                                 env=self.controller.env_for(exe))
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
