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
