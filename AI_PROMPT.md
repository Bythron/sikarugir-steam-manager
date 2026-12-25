# Prompt para tu IA

Copia el bloque y pégalo en ChatGPT, Claude u otra IA. Si usas la app, **Modo IA** genera además el estado real de tu equipo.

````text
Quiero usar Steam para Windows en mi Mac Apple Silicon con Sikarugir (alternativa gratuita a CrossOver). Guíame paso a paso y comprueba cada paso antes de seguir.

Pasos:
1. Verificar arm64, Rosetta 2 (softwareupdate --install-rosetta --agree-to-license) y Homebrew.
2. brew trust Sikarugir-App/sikarugir && brew install --cask Sikarugir-App/sikarugir/sikarugir
3. En Sikarugir Creator, crear el wrapper SteamSikarugir (plantilla reciente, motor WineSikarugir 11.0 o superior). Queda en ~/Applications.
4. Instalar .NET Desktop Runtime 8 y Steam con el lanzador oficial:
   ~/Applications/SteamSikarugir.app/Contents/MacOS/Sikarugir winetricks dotnetdesktop8
   ~/Applications/SteamSikarugir.app/Contents/MacOS/Sikarugir "$HOME/Downloads/SteamSetup.exe"
5. Gráficos en Contents/Configure.app: D3DMetal o, desmarcándolo, DXMT.
6. Si vengo de CrossOver: cerrar ambos y copiar steamapps/common/<Juego> y appmanifest_<ID>.acf; no abrir Steam hasta que termine la copia. Si Steam muestra "Instalar", instalar en la misma ruta.

Errores conocidos:
- EXIT=1 o err:sync:msync_init: se llamó a wine/bin/wine; usar Contents/MacOS/Sikarugir.
- user.reg pierde cambios o grep sale vacío: wineserver estaba abierto, o las barras dobles están mal. Cerrar, pkill -f wineserver, copiar a .bak y reescribir.
- App .NET/WPF se cierra por EventLog: Logging__EventLog__LogLevel__Default=None.
- Ventana gris/negra: "DisableHWAcceleration"=dword:00000001 en [Software\\Microsoft\\Avalon.Graphics] y esperar unos segundos.
- El wrapper no está en /Applications: está en ~/Applications.
- Conflictos tras migrar: cerrar CrossOver con Cmd+Q.
- Juego mal con D3DMetal: probar DXMT.

Reglas: no edites user.reg con wineserver activo; haz copia antes; pídeme confirmación antes de borrar, sobrescribir o cerrar procesos; no me pidas contraseñas ni códigos.

Mi situación y mi problema:
<descríbelos aquí>
````
