# FAQ: errores reales y soluciones

[← Volver al README](README.md)

En los comandos, primero define:

```bash
W="$HOME/Applications/SteamSikarugir.app"
```

## Índice

1. [`EXIT=1` silencioso o `err:sync:msync_init`](#1-exit1-silencioso-o-errsyncmsync_init)
2. [Los cambios en `user.reg` desaparecen o `grep` sale vacío](#2-los-cambios-en-userreg-desaparecen-o-grep-sale-vacío)
3. [Apps .NET/WPF que se cierran por `EventLog`](#3-apps-netwpf-que-se-cierran-por-eventlog)
4. [Ventana WPF en negro, gris o congelada](#4-ventana-wpf-en-negro-gris-o-congelada)
5. [`SteamSikarugir.app` no aparece en Aplicaciones](#5-steamsikarugirapp-no-aparece-en-aplicaciones)
6. [Conflictos de puertos o procesos al migrar](#6-conflictos-de-puertos-o-procesos-al-migrar-desde-crossover)
7. [Un juego va mal con D3DMetal](#7-un-juego-va-mal-con-d3dmetal)
8. [Sikarugir Creator no responde al elegir motor o falla la creación](#8-sikarugir-creator-no-responde-al-elegir-motor-o-falla-la-creación)
9. [Comprobar archivos tras copiar un juego grande](#9-comprobar-archivos-tras-copiar-un-juego-grande)
10. [¿Y GameHub o Whisky?](#10-y-gamehub-o-whisky)
11. [La app no abre ventana](#11-la-app-no-abre-ventana)
12. [Cómo deshacer un cambio del registro](#12-cómo-deshacer-un-cambio-del-registro)
13. [Volver a un estado anterior con snapshots](#13-volver-a-un-estado-anterior-con-snapshots)
14. [Cambié el icono y Finder sigue mostrando el antiguo](#14-cambié-el-icono-y-finder-sigue-mostrando-el-antiguo)
15. [Las variables de la biblioteca o de una receta no se aplican](#15-las-variables-de-la-biblioteca-o-de-una-receta-no-se-aplican)
16. [El Doctor dice que `wineserver` sigue vivo sin programas](#16-el-doctor-dice-que-wineserver-sigue-vivo-sin-programas)
17. [La app dice que no puede leer `library.json`](#17-la-app-dice-que-no-puede-leer-libraryjson)
18. [Quedan procesos `.exe` después de cerrar Wine](#18-quedan-procesos-exe-después-de-cerrar-wine)

## 1. `EXIT=1` silencioso o `err:sync:msync_init`

**Causa:** el binario `Contents/SharedSupport/wine/bin/wine` falla o no hereda `WINEMSYNC=1` ni el resto de variables que prepara Sikarugir.

**Solución:** usa siempre el lanzador oficial, con la ruta absoluta del `.exe` (de Windows o de macOS):

```bash
"$W/Contents/MacOS/Sikarugir" "C:\Program Files (x86)\Steam\Steam.exe"
```

## 2. Los cambios en `user.reg` desaparecen o `grep` sale vacío

**Causa:** `wineserver` seguía abierto al editar y sobrescribió el archivo al cerrarse, o la sangría o las barras dobles `\\` quedaron mal.

**Solución:**

1. Cierra por completo el wrapper (`Cmd+Q`).
2. Detén Wine. Esto cierra todos los `wineserver`, incluido el de CrossOver:

```bash
pkill -f wineserver
```

3. Haz copia:

```bash
cp "$W/Contents/SharedSupport/prefix/user.reg" "$W/Contents/SharedSupport/prefix/user.reg.bak"
```

4. Edita (o usa la app) y comprueba:

```bash
grep -n -A3 'Avalon.Graphics' "$W/Contents/SharedSupport/prefix/user.reg"
```

En el archivo, las claves llevan **barras dobles** y las líneas de valores **no llevan sangría**:

```text
[Software\\Microsoft\\Avalon.Graphics]
"DisableHWAcceleration"=dword:00000001
```

## 3. Apps .NET/WPF que se cierran por `EventLog`

**Causa:** el proveedor de registro `EventLog` de .NET no funciona bien bajo Wine.

**Solución:**

```bash
Logging__EventLog__LogLevel__Default=None "$W/Contents/MacOS/Sikarugir" "/ruta/absoluta/App.exe"
```

La app y los `.command` que genera ya lo hacen.

## 4. Ventana WPF en negro, gris o congelada

**Causa:** la aceleración por hardware de WPF (`Avalon.Graphics`) falla en este entorno.

**Solución:** con Wine detenido, añade `"DisableHWAcceleration"=dword:00000001` en `[Software\\Microsoft\\Avalon.Graphics]` de `user.reg` (casilla de la pestaña **Registro**). Luego **espera unos segundos**: el primer renderizado puede tardar.

## 5. `SteamSikarugir.app` no aparece en Aplicaciones

**Causa:** Sikarugir guarda los wrappers en tu `~/Applications`, no en `/Applications` del sistema.

**Solución:**

```bash
open ~/Applications
```

O en Finder → `<tu_usuario>` → `Applications`.

## 6. Conflictos de puertos o procesos al migrar desde CrossOver

**Causa:** CrossOver y Sikarugir abiertos a la vez.

**Solución:** cierra CrossOver por completo (`Cmd+Q`) antes de abrir `SteamSikarugir.app` o cualquier herramienta auxiliar. Para ver qué sigue vivo:

```bash
pgrep -fl wineserver
```

## 7. Un juego va mal con D3DMetal

**Solución:** abre `Contents/Configure.app`, desmarca **D3DMetal** para usar **DXMT** y reinicia el wrapper. DXMT solo cubre DirectX 10 y 11: un juego que exija DirectX 12 necesita D3DMetal.

## 8. Sikarugir Creator no responde al elegir motor o falla la creación

- Trae la ventana al frente y haz clic a mano. En nuestra experiencia, los clics enviados en segundo plano (automatización o Computer Use) no seleccionaban el motor.
- Comprueba que instalaste el tap oficial:

```bash
brew list --cask --full-name | grep -i sikarugir
```

Debe mostrar `sikarugir-app/sikarugir/sikarugir`.

- Comprueba qué motor y plantilla tienes descargados:

```bash
ls ~/Library/Application\ Support/Sikarugir/Engines ~/Library/Application\ Support/Sikarugir/Template
```

- Si ya están, crea y configura el wrapper con ellos sin volver a descargar.

## 9. Comprobar archivos tras copiar un juego grande

No abras Steam hasta que `cp -R` devuelva el prompt. Luego verifica:

```bash
ls "$W/Contents/SharedSupport/prefix/drive_c/Program Files (x86)/Steam/steamapps/"appmanifest_*.acf
```

```bash
du -sh "$W/Contents/SharedSupport/prefix/drive_c/Program Files (x86)/Steam/steamapps/common/<Juego>"
```

El tamaño debe coincidir con el del origen. El script de copia compara número de archivos y bytes por ti.

## 10. ¿Y GameHub o Whisky?

- **Whisky** está archivado desde 2025: no recibe correcciones.
- **GameHub** es útil para juegos estándar que no necesitan overrides.
- **Sikarugir** da control directo del prefijo y del registro, que es lo que hace falta para ajustes finos.

## 11. La app no abre ventana

**Causa:** el Python de Homebrew viene sin Tkinter, y el `/usr/bin/python3` de Apple usa Tk 8.5.9, que en macOS recientes muestra la ventana casi en blanco.

**Solución:** instala PyQt6 en un entorno virtual o `python-tk` de Homebrew (ver [README](README.md#dependencias-de-python-según-tu-python)). Sin interfaz: `python3 app.py --status`.

## 12. Cómo deshacer un cambio del registro

Con Wine detenido, restaura la copia previa al último cambio:

```bash
cp "$W/Contents/SharedSupport/prefix/user.reg.bak" "$W/Contents/SharedSupport/prefix/user.reg"
```

Las copias más antiguas se llaman `user.reg.<fecha>-<hora>.bak`.

## 13. Volver a un estado anterior con snapshots

En la pestaña **Snapshots**, elige el punto, revisa los cambios y pulsa **Restaurar** con el wrapper cerrado. Sustituye `user.reg` **entero**: también se pierde lo que Steam o winetricks escribieran después. El archivo anterior queda en `user.reg.bak`.

Los snapshots están en `~/.config/sikarugir-steam-manager/snapshots/` y van ligados a la ruta del wrapper: si lo renombras o lo mueves, dejan de aparecer (los archivos siguen ahí).

## 14. Cambié el icono y Finder sigue mostrando el antiguo

Finder y el Dock guardan los iconos en caché. Cierra la ventana y ábrela de nuevo, o cierra sesión. Para volver atrás, usa **Restaurar icono**; la copia original está en `~/.config/sikarugir-steam-manager/icons/`.

Cambiar el icono modifica un archivo dentro del `.app`. No se ha probado todavía en un wrapper real.

## 15. Las variables de la biblioteca o de una receta no se aplican

Solo se usan al **lanzar un `.exe`** desde la app (o desde un `.command` creado **después** de guardarlas). Al abrir el wrapper entero con **Abrir** no se aplican. Si cambias las variables, vuelve a crear el `.command`.

## 16. El Doctor dice que `wineserver` sigue vivo sin programas

Wine tarda unos segundos en cerrarse. Espera y pulsa **Diagnosticar** otra vez. Si sigue igual, usa **Cerrar wineserver**: cierra solo el de ese wrapper.

## 17. La app dice que no puede leer `library.json`

El archivo está dañado. La app no lo sobrescribe para que no pierdas las notas: corrígelo a mano o muévelo a otro sitio y se creará uno nuevo.

```bash
mv ~/.config/sikarugir-steam-manager/library.json ~/.config/sikarugir-steam-manager/library.roto.json
```

## 18. Quedan procesos `.exe` después de cerrar Wine

**Causa:** si `wineserver` se cierra a la fuerza (`pkill`, SIGTERM), sus programas (`winedevice.exe`, `services.exe`…) pueden quedar sueltos. El `wineserver` del wrapper tampoco arranca suelto para un `-k` ordenado: falla con `Library not loaded: @rpath/libinotify.0.dylib`.

**Solución:** usa **Cerrar wineserver** en la app, o dale la ruta de librerías del wrapper:

```bash
DYLD_FALLBACK_LIBRARY_PATH="$W/Contents/Frameworks:$W/Contents/SharedSupport/wine/lib" WINEPREFIX="$W/Contents/SharedSupport/prefix" "$W/Contents/SharedSupport/wine/bin/wineserver" -k
```

Los que ya estén sueltos se cierran desde **Monitor de Actividad** (o reiniciando el Mac).
