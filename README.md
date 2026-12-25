# Sikarugir Steam Manager

Configura y depura wrappers de **Steam para Windows en macOS Apple Silicon** con [Sikarugir](https://github.com/Sikarugir-App/Sikarugir), una alternativa gratuita a CrossOver. Incluye una mini app gráfica (asistente de instalación, biblioteca, snapshots, recetas y diagnóstico), scripts de ayuda y un modo pensado para asistentes de IA.

> Proyecto no oficial: no está afiliado a Sikarugir, CodeWeavers ni Valve. No incluye binarios, DLL, juegos ni herramientas de terceros.
>
> El equipo de Sikarugir avisa de que **`sikarugir.com` no es suyo** y puede distribuir malware. Instala solo desde el tap oficial de Homebrew.

## Índice

1. [Qué incluye](#qué-incluye)
2. [Requisitos](#requisitos)
3. [Instalación de Sikarugir](#instalación-de-sikarugir)
4. [Crear el wrapper](#crear-el-wrapper)
5. [.NET 8 y Steam](#net-8-y-steam)
6. [Gráficos: D3DMetal o DXMT](#gráficos-d3dmetal-o-dxmt)
7. [Migrar juegos desde CrossOver](#migrar-juegos-desde-crossover)
8. [La mini app](#la-mini-app)
9. [Biblioteca, snapshots, recetas y Doctor](#biblioteca-snapshots-recetas-y-doctor)
10. [Árbol de decisiones](#árbol-de-decisiones-si-pasa-x--haz-y)
11. [Usar con una IA](#usar-con-una-ia)
12. [Más documentación](#más-documentación)
13. [Qué está probado y qué no](#qué-está-probado-y-qué-no)
14. [English summary](#english-summary)

## Qué incluye

| Archivo | Para qué sirve |
|---|---|
| `app.py` | Mini app gráfica y diagnósticos `--status` y `--doctor` |
| `recipes/` | Recetas de ejemplo (JSON, solo ajustes) |
| `scripts/copy_game_from_crossover.sh` | Copia un juego desde CrossOver sin redescargarlo |
| `scripts/launch_exe.sh.template` | Plantilla `.command` para lanzar un `.exe` |
| `FAQ.md` | Errores reales, causas y soluciones |
| `CHANGELOG.md` | Cambios de cada versión |
| `AGENTS.md` / `AI_PROMPT.md` | Instrucciones para agentes y asistentes de IA |
| `LESSONS_LEARNED.md` | Qué se probó, qué falló y conclusiones |

## Requisitos

- Mac con **Apple Silicon** (M1 o posterior) y **macOS 14.6** o posterior (mínimo que declara Sikarugir).
- **Rosetta 2**.
- **[Homebrew](https://brew.sh/)**.
- **Python 3.9** o posterior (solo para la app, `--status` y `--doctor`).
- Para la **interfaz gráfica**: PyQt6 **o** Tkinter con Tk 8.6+. El Tk 8.5 de `/usr/bin/python3` no sirve (ventana en blanco); `--status` y `--doctor` sí funcionan con él.

Comprobar:

```bash
uname -m
```

```bash
/usr/bin/arch -x86_64 /usr/bin/true && echo "Rosetta OK"
```

```bash
brew --version
```

Instalar Rosetta 2 si falta:

```bash
softwareupdate --install-rosetta --agree-to-license
```

Descargar este proyecto:

```bash
git clone https://github.com/Bythron/sikarugir-steam-manager.git
```

```bash
cd sikarugir-steam-manager
```

### Dependencias de Python (según tu Python)

`--status`, `--doctor` y los scripts no necesitan nada. La interfaz no necesita instalar nada si tu `python3` ya trae Tk 8.6+ (como el instalador de python.org). El de Homebrew no lo trae: elige una opción.

**PyQt6**, en un entorno virtual (Homebrew no permite `pip3 install` global):

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python app.py
```

**Tkinter de Homebrew** (sustituye `3.13` por la versión de `python3 --version`):

```bash
brew install python-tk@3.13
```

## Instalación de Sikarugir

```bash
brew update
```

```bash
brew trust Sikarugir-App/sikarugir && brew install --cask Sikarugir-App/sikarugir/sikarugir
```

Esto instala **Sikarugir Creator** en Aplicaciones.

## Crear el wrapper

Un *wrapper* es un `.app` que contiene su propio Wine, su prefijo de Windows y sus ajustes.

1. Abre **Sikarugir Creator**.
2. Descarga o actualiza la **plantilla** (*template*) a la más reciente.
3. Añade el motor **WineSikarugir 11.0** (o el más reciente), por ejemplo `WS12WineSikarugir11.0_2`.
4. Crea el wrapper con el nombre `SteamSikarugir`.

Queda en tu carpeta personal, `~/Applications/SteamSikarugir.app`, **no** en `/Applications`:

```bash
open ~/Applications
```

Comprobar motor y plantilla descargados:

```bash
ls ~/Library/Application\ Support/Sikarugir/Engines ~/Library/Application\ Support/Sikarugir/Template
```

## .NET 8 y Steam

Cierra el wrapper antes de empezar. Define la variable una vez (vale para los pasos siguientes en la misma terminal):

```bash
W="$HOME/Applications/SteamSikarugir.app"
```

**.NET Desktop Runtime 8.0** (necesario para herramientas .NET/WPF; en un prefijo de 64 bits instala también x64):

```bash
"$W/Contents/MacOS/Sikarugir" winetricks dotnetdesktop8
```

También puedes hacerlo desde `Configure.app` → Winetricks, o descargar el instalador x64 oficial de [Microsoft](https://dotnet.microsoft.com/download/dotnet/8.0) y lanzarlo como el de Steam.

**Steam**: descarga `SteamSetup.exe` desde la [web oficial](https://store.steampowered.com/about/) y ejecútalo con el lanzador oficial:

```bash
"$W/Contents/MacOS/Sikarugir" "$HOME/Downloads/SteamSetup.exe"
```

Después, en `Configure.app`, comprueba que el programa principal del wrapper (*Windows app*) sea `C:\Program Files (x86)\Steam\Steam.exe`.

> No llames a `Contents/SharedSupport/wine/bin/wine` directamente. Mira la [FAQ](FAQ.md#1-exit1-silencioso-o-errsyncmsync_init).

## Gráficos: D3DMetal o DXMT

Abre `SteamSikarugir.app/Contents/Configure.app`:

```bash
open "$HOME/Applications/SteamSikarugir.app/Contents/Configure.app"
```

- **D3DMetal** (de Apple; Direct3D 11 y 12). En el wrapper probado venía activado. Prueba primero así.
- **DXMT** (DirectX 10 y 11 sobre Metal). Es el renderizador por defecto de Sikarugir: se usa al **desmarcar D3DMetal** (y DXVK).

Cambia una sola cosa cada vez y reinicia el wrapper.

## Migrar juegos desde CrossOver

No hace falta volver a descargarlos. **Cierra CrossOver (`Cmd+Q`) y el wrapper.**

### Con el script (recomendado)

```bash
./scripts/copy_game_from_crossover.sh
```

Pregunta qué juego copiar, comprueba que nada esté abierto, no sobrescribe, verifica la copia y deja el `appmanifest_<ID>.acf` para el final.

### A mano

Los dos archivos que importan, dentro de `drive_c/Program Files (x86)/Steam/steamapps/`:

- `common/<Juego>/`
- `appmanifest_<ID>.acf`

```bash
SRC="$HOME/Library/Application Support/CrossOver/Bottles/Steam/drive_c/Program Files (x86)/Steam/steamapps"
```

```bash
DST="$HOME/Applications/SteamSikarugir.app/Contents/SharedSupport/prefix/drive_c/Program Files (x86)/Steam/steamapps"
```

```bash
cp -R "$SRC/common/<Juego>" "$DST/common/"
```

```bash
cp "$SRC/appmanifest_<ID>.acf" "$DST/"
```

**Espera a que cada `cp` devuelva el prompt** antes de abrir Steam. Si Steam muestra **Instalar**, púlsalo eligiendo la misma ruta: validará los archivos ya copiados.

## La mini app

```bash
python3 app.py
```

Arriba se elige el wrapper (busca en `~/Applications`) y se ve `user.reg`, el usuario de Windows y si `wineserver` / Steam están activos. Debajo, nueve pestañas:

| Pestaña | Para qué |
|---|---|
| **Setup** | Checklist «desde cero hasta jugar»: Apple Silicon y Rosetta, Homebrew y Sikarugir Creator, wrapper, `user.reg`, renderizador y `wineserver`. Cada paso dice `OK`, `Falta` o `Aviso` y ofrece una acción |
| **Biblioteca** | Carpetas con wrappers y `.exe` internos, notas, iconos |
| **Registro** | `DisableHWAcceleration` y `DllOverrides` (`native,builtin`) |
| **Snapshots** | Puntos de control de `user.reg` |
| **Recetas** | Aplicar, importar y exportar configuraciones en JSON |
| **Acciones** | Abrir el wrapper, `Configure.app` o `steamapps/common`; cerrar su `wineserver`; lanzar un `.exe` o crear un `.command` |
| **Doctor** | Busca fallos conocidos y ofrece arreglos seguros |
| **Herramientas** | Páginas oficiales de Steam, .NET, Visual C++, DirectX y Sikarugir; ejecutar un instalador que ya hayas descargado |
| **Modo IA** | Copiar tu estado a ChatGPT, Claude u otra IA |

La app **se niega a escribir en `user.reg` con `wineserver` activo** y guarda `user.reg.bak` antes de cada cambio (las copias anteriores se conservan con fecha).

Usa PyQt6 si está instalado y, si no, Tkinter 8.6+. Si no tiene ninguno, te dice qué instalar.

Sin ventanas:

```bash
python3 app.py --status
```

```bash
python3 app.py --status --json
```

```bash
python3 app.py --doctor
```

```bash
python3 app.py --doctor --json
```

`--status` es de solo lectura. `--doctor` también: solo informa (los arreglos se hacen desde la pestaña). Sale con código `1` si encuentra algún error y `0` si solo hay avisos o nada.

## Biblioteca, snapshots, recetas y Doctor

Todo lo que la app guarda va a `~/.config/sikarugir-steam-manager/` (cámbialo con la variable `SSM_CONFIG_DIR`), nunca dentro del repositorio.

### Biblioteca e iconos

- Carpetas iniciales: `Juegos`, `Utilidades` y `Pruebas`; puedes crear, renombrar y quitar las que quieras.
- Añade wrappers `.app` o `.exe` que estén dentro de `drive_c`. **Quitar** solo olvida la entrada: no borra archivos.
- Cada entrada admite notas, el backend que mejor rinde (DXMT, D3DMetal o DXVK) y variables de entorno. Las variables se usan **al lanzar un `.exe`** desde la app y en los `.command` que crees; no al abrir el wrapper entero.
- **Cambiar icono**: elige un `.png` (o, con PyQt6, arrástralo sobre la fila). Se convierte con `sips` e `iconutil`, que vienen con macOS. El icono original se guarda y **Restaurar icono** lo recupera. Finder puede tardar en refrescarlo.

### Snapshots

**Guardar snapshot** copia `user.reg` entero con nombre y fecha. Al elegir uno se ven los cambios en `Avalon.Graphics` y `DllOverrides` desde entonces. **Restaurar** sustituye el archivo completo (no solo esas claves), exige `wineserver` cerrado y deja el anterior en `user.reg.bak`.

### Recetas

Un JSON con `name`, `description`, `backend`, `disable_hw_acceleration`, `dll_overrides` y `env`. Nunca binarios. Máximo: 80 caracteres de nombre, 500 de descripción y 64 overrides. Ejemplo en [recipes/dotnet-wpf-app.json](recipes/dotnet-wpf-app.json).

- Antes de aplicar se muestra lo que va a cambiar; si el registro cambia, se guarda un snapshot.
- Solo se admiten ciertas variables (`Logging__*`, `DXVK_*`, `DXMT_*`, `D3DM_*`, `WINEMSYNC`, `WINEESYNC`, `WINEDEBUG`, `MTL_HUD_ENABLED`, `ROSETTA_ADVERTISE_AVX`, `DOTNET_gcServer`, `DOTNET_TieredCompilation`): una receta de un tercero no puede cambiar `PATH` ni inyectar librerías. Se guardan en la biblioteca.
- El backend **no** se cambia solo: la app te avisa para que lo elijas en `Configure.app`.
- Exportar incluye los overrides `native,builtin` que no sean runtimes instalados por winetricks.

### Doctor

Comprueba Rosetta 2, el formato y los escapes de `user.reg`, wrappers fuera de `~/Applications`, permisos del lanzador, un `wineserver` que sigue vivo sin programas y que haya interfaz gráfica. Los arreglos (dar permiso, restaurar `user.reg.bak`, cerrar `wineserver`) piden confirmación si pueden hacer perder algo. **Enviar diagnóstico a Modo IA** copia el informe con el contexto para pegarlo en ChatGPT o Claude; revísalo antes, contiene tu usuario de Windows.

## Árbol de decisiones: «Si pasa X → haz Y»

**Instalación**

- Si **no está Rosetta 2** → `softwareupdate --install-rosetta --agree-to-license`.
- Si **`brew trust` no existe** → `brew update` y repite.
- Si **`Sikarugir Creator` no responde al elegir motor** → trae la ventana al frente y haz clic a mano; comprueba que motor y plantilla están descargados y crea/configura el wrapper con ellos.
- Si **el wrapper no sale en `/Applications`** → mira en `~/Applications/`.

**Arranque**

- Si **`wine/bin/wine` devuelve `EXIT=1` o `err:sync:msync_init`** → usa siempre `Contents/MacOS/Sikarugir`.
- Si **una app .NET/WPF se cierra por `EventLog`** → lánzala con `Logging__EventLog__LogLevel__Default=None`.
- Si **la ventana WPF sale gris, negra o congelada** → activa `DisableHWAcceleration=1` y espera unos segundos al primer renderizado.
- Si **hay conflictos tras migrar** → cierra CrossOver del todo (`Cmd+Q`).

**Registro**

- Si **`user.reg` aparece vacío, `grep` no encuentra nada o se pierden cambios** → cierra el wrapper, ejecuta `pkill -f wineserver` (cierra *todos* los wineserver, también los de CrossOver, y puede dejar [procesos sueltos](FAQ.md#18-quedan-procesos-exe-después-de-cerrar-wine)), copia a `.bak` y reescribe.

**Juegos**

- Si **el juego va mal con D3DMetal** → prueba DXMT en `Contents/Configure.app`.
- Si **Steam muestra «Instalar» en un juego copiado** → instala en la misma ruta para que valide.
- Si **la copia aún no ha terminado** → no abras Steam.

## Usar con una IA

- Agentes con terminal o Computer Use: [AGENTS.md](AGENTS.md).
- ChatGPT, Claude u otra IA de chat: copia el prompt de [AI_PROMPT.md](AI_PROMPT.md).
- Lo más rápido: en la app, **Doctor → Enviar diagnóstico a Modo IA**, o **Modo IA → Generar contexto → Copiar al portapapeles**. Incluye el estado real de tu wrapper (revísalo antes de pegarlo: contiene tu nombre de usuario de Windows).

Resumen del prompt:

> Tengo un Mac Apple Silicon y un wrapper de Sikarugir en `~/Applications`. Usa solo `Contents/MacOS/Sikarugir`, no edites `user.reg` con `wineserver` abierto, haz `.bak` antes y verifica cada paso.

## Más documentación

- [FAQ.md](FAQ.md): problemas reales y soluciones.
- [LESSONS_LEARNED.md](LESSONS_LEARNED.md): qué pasó, qué falló y conclusiones.
- [CHANGELOG.md](CHANGELOG.md): versiones.

## Desarrollo

```bash
python3 -m unittest discover -s tests
```

Las pruebas usan wrappers falsos en carpetas temporales; no tocan los tuyos. Las de cada interfaz se saltan si falta PyQt6 o Tk 8.6+.

## Qué está probado y qué no

Probado en macOS 27 (Apple Silicon) con la versión 2.0.0 y sus correcciones posteriores ([CHANGELOG](CHANGELOG.md)):

| Función | Wrapper falso (carpeta temporal) | Wrapper real |
|---|---|---|
| Snapshot, añadir un override y restaurar (`user.reg` idéntico byte a byte) | Sí | Sí |
| Lanzar un `.exe` (el `notepad.exe` de Wine) | Sí, sin Wine | Sí |
| Detectar `wineserver` activo, bloquear la escritura y cerrarlo sin dejar procesos | Sí, simulado | Sí (con la corrección posterior a 2.0.0) |
| `--status`, `--doctor`, formato de `user.reg` | Sí | Sí |
| Leer renderizador e icono declarado, exportar receta | Sí | Sí, solo lectura |
| Activar `DisableHWAcceleration`, quitar overrides, aplicar recetas | Sí | **Pendiente** |
| Cambiar y restaurar icono (`sips` + `iconutil` reales) | Sí | **Pendiente** (incluido cómo lo muestra Finder) |
| Instaladores descargados, variables de entorno, `.command` | Sí, sin Wine | **Pendiente** |
| Copiar un juego desde CrossOver | Sí | **Pendiente** |
| Interfaces PyQt6 y Tkinter | Sí, pruebas y revisión visual | Solo PyQt6: botones pulsados por código, sin pantalla |

Los pasos de instalación de .NET y Steam se basan en la ayuda del propio lanzador. Haz un snapshot antes de probar algo nuevo en tu wrapper.

## Licencia

[MIT](LICENSE). Sikarugir, D3DMetal, DXMT, Wine y Steam tienen sus propias licencias y marcas.

## English summary

**Sikarugir Steam Manager** helps you set up and debug Windows Steam wrappers on Apple Silicon Macs with Sikarugir, a free alternative to CrossOver. It ships a small dark-themed Python GUI (PyQt6 with a Tkinter fallback), a safe `user.reg` editor that refuses to write while `wineserver` is running and always backs up first, a script that copies installed games from CrossOver bottles without re-downloading, read-only `--status [--json]` and `--doctor [--json]` diagnostics, and instructions for AI agents. Version 2 adds a setup checklist, a library with folders and custom icons, `user.reg` snapshots, shareable JSON recipes and links to official downloads. Only part of it has been tested on a real wrapper; see the table above. Golden rules: launch through `Contents/MacOS/Sikarugir` (never `wine/bin/wine`), edit the registry only when Wine is stopped, and look for wrappers in `~/Applications`. Documentation is in Spanish. MIT licensed. Unofficial project; no third-party binaries included.
