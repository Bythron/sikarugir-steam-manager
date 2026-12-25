# Instrucciones para agentes de IA y Computer Use

Objetivo: configurar o depurar un wrapper de Steam (Sikarugir) en macOS Apple Silicon. Sigue la lista en orden. Si una salida no coincide, **para e informa**.

## Reglas estrictas

- **NO** ejecutes `Contents/SharedSupport/wine/bin/wine`. Usa `Contents/MacOS/Sikarugir <ruta absoluta al .exe>`.
- **NO** edites `user.reg` con `wineserver` abierto. Cierra el wrapper y crea `user.reg.bak` antes.
- En apps .NET/WPF define `Logging__EventLog__LogLevel__Default=None`.
- **NO** abras Steam hasta que termine cualquier copia de juegos (`cp -R`).
- Los wrappers están en `~/Applications/`, no en `/Applications/`.
- **NO** escribas contraseñas, códigos de Steam Guard ni datos de pago: los introduce la persona.
- Antes de cambiar el registro de un wrapper que funciona, guarda un snapshot (pestaña **Snapshots**).
- **NO** importes una receta sin mostrar a la persona lo que va a cambiar.
- Pide confirmación antes de cerrar procesos (se pierde el progreso sin guardar), borrar o sobrescribir.
- `pkill -f wineserver` cierra también CrossOver y otros wrappers y puede dejar procesos `.exe` sueltos (FAQ 18): avísalo antes. Para un solo wrapper usa **Cerrar wineserver** en la app.

## Comprobaciones previas

| # | Comando | Salida esperada | Si falla |
|---|---|---|---|
| 1 | `uname -m` | `arm64` | Este proyecto es solo para Apple Silicon |
| 2 | `/usr/bin/arch -x86_64 /usr/bin/true; echo $?` | `0` | `softwareupdate --install-rosetta --agree-to-license` |
| 3 | `brew --version` | `Homebrew …` | Instalar desde https://brew.sh |
| 4 | `ls -d ~/Applications/*.app` | incluye el wrapper | Crearlo (README) |
| 5 | `python3 app.py --status --json` | JSON, código 0 | Código 2: ruta errónea, usa `--wrapper` |

| 6 | `python3 app.py --doctor --json` | `summary.error` = `0` | Lee `findings`; cada uno trae `level`, `detail` y `fix` |

Los pasos 5 y 6 son de solo lectura. En el JSON de `--status` las rutas son absolutas. `--doctor` sale con código `1` si hay errores y funciona aunque no haya wrapper.

## Si usas Computer Use

- Prefiere `python3 app.py --status --json` para leer el estado: es más fiable que mirar la ventana.
- La interfaz **PyQt6** expone pestañas, botones y listas a accesibilidad. En las tarjetas, cada botón se llama acción + elemento (p. ej. `Abrir página oficial Steam`). En las listas, comprueba que la fila quede resaltada antes de pulsar: los botones solo actúan sobre la fila seleccionada.
- La de **Tkinter** no expone nada: habría que pulsar por coordenadas con la ventana en primer plano (los clics en segundo plano no cambian de pestaña). Arrastrar un PNG para cambiar un icono solo funciona en PyQt6.
- Verifica cada clic releyendo `--status` o `--doctor`.

## Pasos y verificación

1. **Instalar Sikarugir**
   - `brew trust Sikarugir-App/sikarugir && brew install --cask Sikarugir-App/sikarugir/sikarugir`
   - Verifica: `brew list --cask --full-name | grep -i sikarugir` → `sikarugir-app/sikarugir/sikarugir`
2. **Crear el wrapper** `SteamSikarugir` en Sikarugir Creator (motor WineSikarugir 11.0 o superior)
   - Verifica: `test -f ~/Applications/SteamSikarugir.app/Contents/SharedSupport/prefix/user.reg; echo $?` → `0`
3. **Instalar .NET 8 y Steam**
   - `~/Applications/SteamSikarugir.app/Contents/MacOS/Sikarugir winetricks dotnetdesktop8`
   - `~/Applications/SteamSikarugir.app/Contents/MacOS/Sikarugir "$HOME/Downloads/SteamSetup.exe"`
   - Verifica: `ls ~/Applications/SteamSikarugir.app/Contents/drive_c/Program\ Files\ \(x86\)/Steam/Steam.exe` → la ruta
4. **Cerrar Wine antes de tocar el registro**
   - Verifica: `python3 app.py --status --json` → `"wineserver_running": false`
5. **Cambiar el registro** (preferible con la app, que hace la copia)
   - Verifica: `ls ~/Applications/SteamSikarugir.app/Contents/SharedSupport/prefix/user.reg.bak` → existe
   - Verifica con `grep` en `user.reg` que está el valor nuevo
6. **Copiar juegos desde CrossOver**: `./scripts/copy_game_from_crossover.sh`
   - Verifica: la salida termina en `Listo.`
7. **Lanzar y comprobar**
   - `open ~/Applications/SteamSikarugir.app`
   - Verifica: `python3 app.py --status --json` → `"steam_running": true` y ventana visible

## Árbol de decisiones

- SI no sabes qué falla → `python3 app.py --doctor --json`.
- SI no está Rosetta 2 → `softwareupdate --install-rosetta --agree-to-license`.
- SI Sikarugir Creator no responde al elegir motor → trae la ventana al frente (o pide un clic manual) y usa la plantilla y motor ya descargados (`~/Library/Application Support/Sikarugir/`).
- SI `wine/bin/wine` da `EXIT=1` o `err:sync:msync_init` → usa `Contents/MacOS/Sikarugir`.
- SI `user.reg` está vacío o pierde cambios → cierra el wrapper, `pkill -f wineserver`, copia `.bak`, reescribe.
- SI una app .NET/WPF falla por `EventLog` → `Logging__EventLog__LogLevel__Default=None`.
- SI la ventana WPF sale gris o congelada → `DisableHWAcceleration=1` y espera unos segundos.
- SI el juego va mal con D3DMetal → DXMT en `Contents/Configure.app` (desmarca D3DMetal).
- SI el wrapper no sale en `/Applications` → mira `~/Applications/`.
- SI hay otro `wineserver` activo (`other_wineserver_pids` no vacío) → pide cerrar CrossOver (`Cmd+Q`).

## Al terminar

Informa de qué cambiaste, dónde está la copia de seguridad (`user.reg.bak` o el snapshot) y cómo deshacerlo. Más detalles en [FAQ.md](FAQ.md).
