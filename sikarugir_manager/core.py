"""Lógica sin interfaz gráfica. Solo biblioteca estándar, compatible con Python 3.9+."""

from __future__ import annotations

import os
import platform
import plistlib
import re
import shlex
import signal
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

LOG_ENV = "Logging__EventLog__LogLevel__Default"
AVALON = r"Software\\Microsoft\\Avalon.Graphics"
OVERRIDES = r"Software\\Wine\\DllOverrides"
HWACCEL = "DisableHWAcceleration"
TEMPLATE = Path(__file__).resolve().parent.parent / "scripts" / "launch_exe.sh.template"
# user.reg se lee y escribe como latin-1 para conservar cada byte tal cual.
ENCODING = "latin-1"


_RUNTIME_DLLS = ("api-ms-win-", "atl", "msvc", "ucrtbase", "vcomp", "vcruntime", "concrt", "mfc", "vcamp",
                 "vccorlib", "d3dcompiler_", "d3dx", "x3daudio", "xapofx", "xaudio", "xactengine")


class ManagerError(Exception):
    """Error con un mensaje que se puede mostrar tal cual a la persona usuaria."""


class WineRunningError(ManagerError):
    pass


@dataclass
class WineState:
    own_pids: list = field(default_factory=list)    # wineserver de este wrapper
    other_pids: list = field(default_factory=list)  # CrossOver u otros wrappers
    steam_running: bool = False

    @property
    def running(self) -> bool:
        return bool(self.own_pids)


def is_runtime_dll(name: str) -> bool:
    """Runtimes de Visual C++ / DirectX que winetricks añade por decenas."""
    return name.lower().lstrip("*").startswith(_RUNTIME_DLLS)


def config_dir() -> Path:
    override = os.environ.get("SSM_CONFIG_DIR")
    return Path(override) if override else Path.home() / ".config" / "sikarugir-steam-manager"


def check_env(env) -> dict:
    """Valida la sintaxis de unas variables de entorno {nombre: valor}."""
    if not isinstance(env, dict):
        raise ManagerError("Las variables de entorno deben ser un objeto {nombre: valor}.")
    for name, value in env.items():
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            raise ManagerError("Nombre de variable no válido: {!r}".format(name))
        if not isinstance(value, str) or any(c in value for c in "\r\n\0"):
            raise ManagerError("Valor no válido para {} (texto de una sola línea).".format(name))
    return dict(env)


def private_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    path.chmod(0o700)
    return path


def atomic_write(path: Path, data: bytes, mode: int = 0o600):
    """Escribe por completo o no escribe: nunca deja un archivo a medias."""
    handle, temporary = tempfile.mkstemp(dir=str(path.parent), prefix=".ssm-")
    try:
        with os.fdopen(handle, "wb") as out:
            out.write(data)
        os.chmod(temporary, mode)
        os.replace(temporary, str(path))
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


class Wrapper:
    def __init__(self, path):
        self.path = Path(path).expanduser().absolute()
        self.contents = self.path / "Contents"
        self.prefix = self.contents / "SharedSupport" / "prefix"
        self.user_reg = self.prefix / "user.reg"
        self.launcher = self.contents / "MacOS" / "Sikarugir"
        self.configure_app = self.contents / "Configure.app"
        self.wineserver = self.contents / "SharedSupport" / "wine" / "bin" / "wineserver"
        self.steamapps_common = (
            self.prefix / "drive_c" / "Program Files (x86)" / "Steam" / "steamapps" / "common"
        )

    def require(self) -> "Wrapper":
        if not self.user_reg.is_file():
            raise ManagerError(
                "No parece un wrapper de Sikarugir: falta Contents/SharedSupport/prefix/user.reg en {}"
                .format(self.path)
            )
        return self

    def users(self) -> list:
        folder = self.prefix / "drive_c" / "users"
        if not folder.is_dir():
            return []
        return sorted(p.name for p in folder.iterdir() if p.is_dir() and p.name != "Public")

    def active_user(self):
        users = self.users()
        match = re.search(r'^"USERNAME"="([^"]*)"', self.read_reg(), re.MULTILINE)
        if match and match.group(1) in users:
            return match.group(1)
        real = [u for u in users if u.lower() != "sikarugir"]
        return (real or users or [None])[0]

    def read_reg(self) -> str:
        if not self.user_reg.is_file():
            return ""
        return self.user_reg.read_bytes().decode(ENCODING)

    def hwaccel_disabled(self) -> bool:
        return section_values(self.read_reg(), AVALON).get(HWACCEL.lower(), ("", ""))[1] == "dword:00000001"

    def overrides(self) -> dict:
        values = section_values(self.read_reg(), OVERRIDES).values()
        return {name: raw.strip('"') for name, raw in values}

    def backend(self) -> dict:
        """Interruptores gráficos según Info.plist (lo que escribe Configure.app)."""
        try:
            with (self.contents / "Info.plist").open("rb") as handle:
                info = plistlib.load(handle)
        except (OSError, ValueError, plistlib.InvalidFileException):
            return {}
        flags = {"d3dmetal": "D3DMETAL", "dxvk": "DXVK", "msync": "WINEMSYNC"}
        return {out: str(info[key]) in ("1", "True") for out, key in flags.items() if key in info}

    def server_dir_name(self) -> str:
        """Carpeta que wineserver usa en /tmp para este prefijo concreto."""
        info = self.prefix.stat()
        return "server-{:x}-{:x}".format(info.st_dev, info.st_ino)


def find_wrappers(apps_dir=None) -> list:
    folder = Path(apps_dir) if apps_dir else Path.home() / "Applications"
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.glob("*.app") if Wrapper(p).user_reg.is_file())


# --- Procesos --------------------------------------------------------------

def list_processes() -> list:
    try:
        out = subprocess.run(
            ["/bin/ps", "axww", "-o", "pid=,command="],
            capture_output=True, check=True,
        ).stdout.decode("utf-8", "replace")
    except (OSError, subprocess.CalledProcessError) as error:
        # Sin lista de procesos no se puede garantizar que editar sea seguro.
        raise ManagerError("No se pudo consultar los procesos: {}".format(error))
    processes = []
    for line in out.splitlines():
        pid, _, command = line.strip().partition(" ")
        if pid.isdigit():
            processes.append((int(pid), command.strip()))
    return processes


def process_cwd(pid: int) -> str:
    try:
        out = subprocess.run(
            ["/usr/sbin/lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"],
            capture_output=True, timeout=10,
        ).stdout.decode("utf-8", "replace")
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return next((line[1:] for line in out.splitlines() if line.startswith("n")), "")


def wine_state(wrapper: Wrapper, processes=None, cwd_of=process_cwd) -> WineState:
    processes = list_processes() if processes is None else processes
    state = WineState()
    server_dir = wrapper.server_dir_name() if wrapper.prefix.is_dir() else None
    roots = {str(wrapper.path) + "/", str(wrapper.path.resolve()) + "/"}
    steam = False
    for pid, command in processes:
        if re.search(r"(?:^|/)wineserver(?:64)?(?:\s|$)", command):
            own = any(root in command for root in roots)
            if not own and server_dir:
                own = cwd_of(pid).rstrip("/").endswith("/" + server_dir)
            (state.own_pids if own else state.other_pids).append(pid)
        elif re.match(r"[A-Za-z]:\\.*\\steam\.exe(?:\s|$)", command, re.IGNORECASE):
            steam = True
    # Un Steam.exe sin wineserver propio pertenece a otro prefijo (p. ej. CrossOver).
    state.steam_running = steam and state.running
    return state


def _library_path(wrapper: Wrapper) -> str:
    """Las librerías que el lanzador oficial pone a disposición de Wine dentro del wrapper."""
    wine = wrapper.contents / "SharedSupport" / "wine"
    frameworks = wrapper.contents / "Frameworks"
    folders = (wine / "lib", wine / "lib64", frameworks, frameworks / "GStreamer.framework" / "Libraries")
    return ":".join([str(folder) for folder in folders] + ["/usr/lib"])


def stop_wineserver(wrapper: Wrapper, timeout: float = 15.0) -> str:
    """Cierra solo el wineserver de este wrapper, dando tiempo a guardar el registro."""
    wrapper.require()
    if not wine_state(wrapper).running:
        return "wineserver ya estaba detenido."
    if os.access(str(wrapper.wineserver), os.X_OK):
        env = dict(os.environ, WINEPREFIX=str(wrapper.prefix),
                   DYLD_FALLBACK_LIBRARY_PATH=_library_path(wrapper))
        try:
            subprocess.run([str(wrapper.wineserver), "-k"], env=env, capture_output=True, timeout=timeout)
        except (OSError, subprocess.TimeoutExpired):
            pass
    if _wait_until_stopped(wrapper, timeout / 2):
        return "wineserver detenido."
    for pid in wine_state(wrapper).own_pids:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    if _wait_until_stopped(wrapper, timeout / 2):
        return "wineserver detenido (SIGTERM). Pueden quedar procesos .exe sueltos: mira la FAQ."
    raise ManagerError("wineserver sigue activo. Cierra el wrapper con Cmd+Q y vuelve a intentarlo.")


def _wait_until_stopped(wrapper: Wrapper, timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while True:
        if not wine_state(wrapper).running:
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.5)


# --- Registro --------------------------------------------------------------

_VALUE = re.compile(r'^"((?:[^"\\]|\\.)*)"=(.*)$')


def _section_bounds(lines: list, section: str):
    header = "[{}]".format(section).lower()
    for start, line in enumerate(lines):
        if line.lower().startswith(header):
            end = start + 1
            while end < len(lines) and not lines[end].startswith("["):
                end += 1
            return start, end
    return None


def section_values(text: str, section: str) -> dict:
    """{nombre en minúsculas: (nombre original, valor en bruto)} de una clave."""
    lines = text.split("\n")
    bounds = _section_bounds(lines, section)
    values = {}
    if bounds:
        for line in lines[bounds[0] + 1:bounds[1]]:
            match = _VALUE.match(line.rstrip("\r"))
            if match:
                values[match.group(1).lower()] = (match.group(1), match.group(2))
    return values


def set_value(text: str, section: str, name: str, raw) -> str:
    """Devuelve el texto con el valor puesto, o quitado si raw es None."""
    lines = text.split("\n")
    bounds = _section_bounds(lines, section)
    if bounds is None:
        if raw is None:
            return text
        body = text.rstrip("\n")
        return '{}\n\n[{}] {}\n"{}"={}\n'.format(body, section, int(time.time()), name, raw)
    start, end = bounds
    for index in range(start + 1, end):
        match = _VALUE.match(lines[index])
        if match and match.group(1).lower() == name.lower():
            lines[index:index + 1] = [] if raw is None else ['"{}"={}'.format(name, raw)]
            return "\n".join(lines)
    if raw is not None:
        while end - 1 > start and not lines[end - 1].strip():
            end -= 1
        lines.insert(end, '"{}"={}'.format(name, raw))
    return "\n".join(lines)


def backup_registry(wrapper: Wrapper) -> Path:
    """user.reg.bak = estado justo antes del cambio; las copias previas se conservan."""
    backup = wrapper.prefix / "user.reg.bak"
    if backup.exists():
        stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(backup.stat().st_mtime))
        target = wrapper.prefix / "user.reg.{}.bak".format(stamp)
        counter = 1
        while target.exists():
            counter += 1
            target = wrapper.prefix / "user.reg.{}-{}.bak".format(stamp, counter)
        os.replace(str(backup), str(target))
    backup.write_bytes(wrapper.user_reg.read_bytes())
    return backup


def ensure_stopped(wrapper: Wrapper, state=None):
    state = wine_state(wrapper) if state is None else state
    if state.running:
        raise WineRunningError(
            "wineserver está activo: Wine sobrescribiría user.reg al cerrarse. "
            "Cierra el wrapper (o usa 'Cerrar wineserver') y repite."
        )


def write_registry(wrapper: Wrapper, text: str, state=None, repair: bool = False) -> bool:
    """Sustituye user.reg con copia previa. repair permite partir de un archivo dañado."""
    wrapper.require()
    ensure_stopped(wrapper, state)
    before = wrapper.read_reg()
    if not repair and not before.startswith("WINE REGISTRY"):
        raise ManagerError("user.reg está vacío o dañado; restaura user.reg.bak antes de editar.")
    if not text.startswith("WINE REGISTRY"):
        raise ManagerError("El contenido nuevo no es un registro de Wine; no se ha escrito nada.")
    if text == before:
        return False
    backup_registry(wrapper)
    atomic_write(wrapper.user_reg, text.encode(ENCODING), wrapper.user_reg.stat().st_mode & 0o777)
    return True


def _edit_registry(wrapper: Wrapper, section: str, name: str, raw, state=None) -> bool:
    """Aplica un cambio. Devuelve False si no había nada que cambiar."""
    wrapper.require()
    return write_registry(wrapper, set_value(wrapper.read_reg(), section, name, raw), state)


def set_hwaccel_disabled(wrapper: Wrapper, disabled: bool, state=None) -> bool:
    return _edit_registry(wrapper, AVALON, HWACCEL, "dword:00000001" if disabled else None, state)


def dll_name(name: str) -> str:
    name = name.strip().lower()
    if name.endswith(".dll"):
        name = name[:-4]
    if not re.fullmatch(r"\*?[a-z0-9_][a-z0-9_.\-]*", name):
        raise ManagerError("Nombre de DLL no válido: {!r} (ejemplos: winmm, dwmapi, xinput1_4)".format(name))
    return name


def add_override(wrapper: Wrapper, name: str, state=None) -> bool:
    return _edit_registry(wrapper, OVERRIDES, dll_name(name), '"native,builtin"', state)


def remove_override(wrapper: Wrapper, name: str, state=None) -> bool:
    return _edit_registry(wrapper, OVERRIDES, dll_name(name), None, state)


# --- Acciones --------------------------------------------------------------

def _open(target: Path, what: str):
    if not target.exists():
        raise ManagerError("No existe {}: {}".format(what, target))
    try:
        subprocess.run(["/usr/bin/open", str(target)], check=True, capture_output=True)
    except (OSError, subprocess.CalledProcessError) as error:
        raise ManagerError("No se pudo abrir {}: {}".format(what, error))


def open_path(path):
    _open(Path(path).expanduser(), "la ruta")


def reveal_path(path):
    """Muestra el elemento seleccionado en Finder, sin abrirlo."""
    try:
        subprocess.run(["/usr/bin/open", "-R", str(path)], check=True, capture_output=True)
    except (OSError, subprocess.CalledProcessError) as error:
        raise ManagerError("No se pudo abrir Finder: {}".format(error))


def open_url(url: str):
    if not url.startswith("https://"):
        raise ManagerError("Solo se abren direcciones https.")
    try:
        subprocess.run(["/usr/bin/open", url], check=True, capture_output=True)
    except (OSError, subprocess.CalledProcessError) as error:
        raise ManagerError("No se pudo abrir el navegador: {}".format(error))


def open_wrapper(wrapper: Wrapper):
    _open(wrapper.path, "el wrapper")


def open_configure(wrapper: Wrapper):
    _open(wrapper.configure_app, "Configure.app")


def open_common(wrapper: Wrapper):
    _open(wrapper.steamapps_common, "steamapps/common (¿está Steam instalado?)")


def _require_exe(wrapper: Wrapper, exe) -> Path:
    wrapper.require()
    exe = Path(exe).expanduser().absolute()
    if not exe.is_file() or exe.suffix.lower() != ".exe":
        raise ManagerError("Elige un archivo .exe existente.")
    if not os.access(str(wrapper.launcher), os.X_OK):
        raise ManagerError("No se encuentra el lanzador oficial Contents/MacOS/Sikarugir.")
    return exe


def launch_exe(wrapper: Wrapper, exe, env=None):
    exe = _require_exe(wrapper, exe)
    subprocess.Popen(
        [str(wrapper.launcher), str(exe)],
        env=dict(os.environ, **dict({LOG_ENV: "None"}, **check_env(env or {}))),
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def command_script(wrapper_path, exe, env=None) -> str:
    text = TEMPLATE.read_text(encoding="utf-8")
    for placeholder, value in (("__WRAPPER__", wrapper_path), ("__EXE__", exe)):
        name = placeholder.strip("_")
        line = "{}={}\n".format(name, placeholder)
        if line not in text:
            raise ManagerError("La plantilla no contiene la línea {}".format(line.strip()))
        text = text.replace(line, "{}={}\n".format(name, shlex.quote(str(value))), 1)
    exports = "".join(
        "export {}={}\n".format(key, shlex.quote(value)) for key, value in sorted(check_env(env or {}).items())
    )
    return text.replace("# __EXTRA_ENV__\n", exports, 1)


def write_command_file(wrapper: Wrapper, exe, folder=None, overwrite=False, env=None) -> Path:
    exe = _require_exe(wrapper, exe)
    folder = Path(folder) if folder else Path.home() / "Desktop"
    target = folder / "Lanzar {}.command".format(exe.stem)
    if target.exists() and not overwrite:
        raise FileExistsError(str(target))
    target.write_text(command_script(wrapper.path, exe, env), encoding="utf-8")
    target.chmod(0o755)
    return target


# --- Diagnóstico -----------------------------------------------------------

def system_info() -> dict:
    info = {"macos": platform.mac_ver()[0] or None, "apple_silicon": None, "rosetta": None}
    if platform.system() == "Darwin":
        try:
            out = subprocess.run(["/usr/sbin/sysctl", "-n", "hw.optional.arm64"], capture_output=True)
            info["apple_silicon"] = out.stdout.strip() == b"1"
            info["rosetta"] = subprocess.run(
                ["/usr/bin/arch", "-x86_64", "/usr/bin/true"], capture_output=True
            ).returncode == 0
        except OSError:
            pass
    return info


def status(wrapper: Wrapper, state=None) -> dict:
    wrapper.require()
    state = wine_state(wrapper) if state is None else state
    return {
        "wrapper": str(wrapper.path),
        "user_reg": str(wrapper.user_reg),
        "users": wrapper.users(),
        "active_user": wrapper.active_user(),
        "wineserver_running": state.running,
        "wineserver_pids": state.own_pids,
        "other_wineserver_pids": state.other_pids,
        "steam_running": state.steam_running,
        "disable_hw_acceleration": wrapper.hwaccel_disabled(),
        "dll_overrides": wrapper.overrides(),
        "backend": wrapper.backend(),
        "launcher_present": wrapper.launcher.is_file(),
        "system": system_info(),
    }
