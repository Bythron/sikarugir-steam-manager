# Cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/); versiones según [SemVer](https://semver.org/lang/es/).

## [Sin publicar]

### Añadido

- Receta `rockstar-launcher.json` para Rockstar Games Launcher (modo historia; sin soporte para BattlEye/online).

## [2.0.1] - 2026-12-25

### Corregido

- **Cerrar wineserver** terminaba a la fuerza y dejaba procesos de Windows sueltos: el `wineserver -k` del wrapper no arrancaba sin la ruta a sus librerías en `Contents/Frameworks` (`libinotify.0.dylib`).
- El **Doctor** decía que `wineserver` seguía vivo sin programas cuando había un `.exe` lanzado por su ruta de macOS.

### Probado en un wrapper real

Snapshot, override y restauración; lanzamiento de `notepad.exe`; detección, bloqueo y cierre de `wineserver`.

## [2.0.0] - 2026-12-25

### Añadido

- **Biblioteca** con carpetas para wrappers y `.exe` internos, notas, backend preferido y variables de entorno.
- Cambio y restauración del icono de un wrapper desde un PNG (`sips` + `iconutil`).
- **Setup**: checklist en vivo «desde cero hasta jugar».
- **Snapshots** de `user.reg` con diff de `Avalon.Graphics` y `DllOverrides`.
- **Recetas** JSON exportables e importables, con tres ejemplos y lista de variables permitidas.
- **Doctor** en la app y en `--doctor [--json]`, con arreglos seguros y envío al Modo IA.
- **Herramientas**: accesos a páginas oficiales y ejecución de instaladores locales.

### Cambiado

- La ventana es más ancha para nueve pestañas.
- Los `.command` incluyen las variables guardadas en la biblioteca.

### Sin probar en un wrapper real

Escritura del registro, restauración de snapshots, recetas, iconos, lanzamiento de `.exe` y cierre de `wineserver`. Ver la tabla del [README](README.md#qué-está-probado-y-qué-no).

## [1.0.0] - 2026-12-25

### Añadido

- Mini app (PyQt6 o Tkinter) para `DisableHWAcceleration` y `DllOverrides`, con copia previa y bloqueo si `wineserver` está activo.
- `--status [--json]` y Modo IA.
- Script para copiar juegos desde CrossOver y plantilla `.command`.
- README, FAQ, AGENTS.md, AI_PROMPT.md y LESSONS_LEARNED.md.
