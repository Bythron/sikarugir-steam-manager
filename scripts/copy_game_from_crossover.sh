#!/bin/bash
# Copia un juego de Steam y su appmanifest_<ID>.acf desde una botella de CrossOver
# a un wrapper de Sikarugir, sin volver a descargarlo.
#
# No borra ni sobrescribe nada del origen ni del destino.
# Variables opcionales:
#   CROSSOVER_BOTTLES  carpeta de botellas de CrossOver
#   WRAPPERS_DIR       carpeta de wrappers de Sikarugir
# Compatible con el /bin/bash 3.2 de macOS.
set -euo pipefail
# Se usan las herramientas de macOS aunque haya versiones GNU antes en el PATH.
PATH="/usr/bin:/bin:/usr/sbin:$PATH"

CROSSOVER_BOTTLES="${CROSSOVER_BOTTLES:-$HOME/Library/Application Support/CrossOver/Bottles}"
WRAPPERS_DIR="${WRAPPERS_DIR:-$HOME/Applications}"
STEAMAPPS_REL="drive_c/Program Files (x86)/Steam/steamapps"

die() { echo "Error: $1" >&2; exit 1; }

ask() { # ask VARIABLE "pregunta"  (sin respuesta posible = cancelar)
    printf '%s' "$2"
    IFS= read -r "$1" || { echo; echo "Cancelado."; exit 1; }
}

pick() { # pick "título" opción...  -> deja el índice en CHOICE
    local title="$1" i=1 option answer
    shift
    echo
    echo "$title"
    for option in "$@"; do
        echo "  $i) $option"
        i=$((i + 1))
    done
    ask answer "Número (q para salir): "
    case "$answer" in
        q|Q) echo "Cancelado."; exit 0 ;;
        ''|*[!0-9]*) die "respuesta no válida." ;;
    esac
    [ "$answer" -ge 1 ] && [ "$answer" -le "$#" ] || die "número fuera de rango."
    CHOICE=$((answer - 1))
}

pick_location() { # como pick, pero no pregunta si solo hay una opción
    if [ $# -eq 2 ]; then
        echo
        echo "$1 $2"
        CHOICE=0
    else
        pick "$@"
    fi
}

acf_value() { # acf_value archivo clave
    awk -F'"' -v key="$2" '$2 == key { print $4; exit }' "$1" | tr -d '\r'
}

prefix_busy() { # prefix_busy PREFIJO RAÍZ -> 0 si hay un wineserver usándolo
    local prefix="$1" root="$2" server_dir pid command
    server_dir=$(printf 'server-%x-%x' $(stat -f '%d %i' "$prefix"))
    while read -r pid command; do
        case "$command" in *wineserver*) ;; *) continue ;; esac
        case "$command" in *"$root/"*) return 0 ;; esac
        if lsof -a -p "$pid" -d cwd -Fn 2>/dev/null | grep -q "/$server_dir\$"; then
            return 0
        fi
    done < <(ps axww -o pid=,command=)
    return 1
}

fingerprint() { # número de archivos y bytes totales
    find "$1" -type f -exec stat -f '%z' {} + | awk '{ n++; s += $1 } END { printf "%d %.0f", n, s }'
}

# --- 1. Origen -------------------------------------------------------------
[ -d "$CROSSOVER_BOTTLES" ] || die "no existe la carpeta de botellas: $CROSSOVER_BOTTLES"
bottles=()
for dir in "$CROSSOVER_BOTTLES"/*; do
    [ -d "$dir/$STEAMAPPS_REL" ] && bottles[${#bottles[@]}]="$dir"
done
[ ${#bottles[@]} -gt 0 ] || die "ninguna botella de CrossOver tiene Steam."
names=()
for dir in "${bottles[@]}"; do names[${#names[@]}]="$(basename "$dir")"; done
pick_location "Botella de CrossOver (origen):" "${names[@]}"
bottle="${bottles[$CHOICE]}"
source_apps="$bottle/$STEAMAPPS_REL"

# --- 2. Destino ------------------------------------------------------------
wrappers=()
for dir in "$WRAPPERS_DIR"/*.app; do
    [ -f "$dir/Contents/SharedSupport/prefix/user.reg" ] &&
        [ -d "$dir/Contents/SharedSupport/prefix/$STEAMAPPS_REL" ] &&
        wrappers[${#wrappers[@]}]="$dir"
done
[ ${#wrappers[@]} -gt 0 ] || die "no hay wrappers con Steam instalado en $WRAPPERS_DIR."
names=()
for dir in "${wrappers[@]}"; do names[${#names[@]}]="$(basename "$dir")"; done
pick_location "Wrapper de Sikarugir (destino):" "${names[@]}"
wrapper="${wrappers[$CHOICE]}"
dest_apps="$wrapper/Contents/SharedSupport/prefix/$STEAMAPPS_REL"

# --- 3. Juego --------------------------------------------------------------
manifests=()
titles=()
for file in "$source_apps"/appmanifest_*.acf; do
    [ -f "$file" ] || continue
    manifests[${#manifests[@]}]="$file"
    titles[${#titles[@]}]="$(acf_value "$file" name) (AppID $(acf_value "$file" appid))"
done
[ ${#manifests[@]} -gt 0 ] || die "no hay juegos (appmanifest_*.acf) en esa botella."
pick "Juego que quieres copiar:" "${titles[@]}"
manifest="${manifests[$CHOICE]}"
manifest_name="$(basename "$manifest")"
installdir="$(acf_value "$manifest" installdir)"

# installdir viene de un archivo: nunca debe salir de steamapps/common.
case "$installdir" in
    ''|.|..|*/*) die "el manifiesto tiene un installdir no válido: '$installdir'" ;;
esac
source_game="$source_apps/common/$installdir"
dest_game="$dest_apps/common/$installdir"
[ -d "$source_game" ] || die "no existe la carpeta del juego: $source_game"
[ ! -e "$dest_game" ] || die "ya existe en el destino, no se sobrescribe: $dest_game"
[ ! -e "$dest_apps/$manifest_name" ] || die "el destino ya tiene $manifest_name, no se sobrescribe."

# --- 4. Comprobaciones -----------------------------------------------------
if prefix_busy "$bottle" "$bottle" || ps axww -o command= | grep -q 'CrossOver[^/]*\.app/Contents/MacOS/CrossOver'; then
    die "CrossOver o Steam siguen abiertos. Ciérralos del todo (Cmd+Q) y repite."
fi
if prefix_busy "$wrapper/Contents/SharedSupport/prefix" "$wrapper"; then
    die "el wrapper de destino está abierto. Ciérralo (Cmd+Q) y repite."
fi
if [ "$(acf_value "$manifest" StateFlags)" != "4" ]; then
    echo "Aviso: CrossOver no marca este juego como instalado del todo; Steam puede tener que completarlo."
fi

mkdir -p "$dest_apps/common"
size_kb=$(du -sk "$source_game" | awk '{ print $1 }')
free_kb=$(df -Pk "$dest_apps/common" | awk 'NR == 2 { print $4 }')
echo
echo "Juego:   $installdir ($((size_kb / 1048576)) GB aprox.)"
echo "Origen:  $source_game"
echo "Destino: $dest_game"
if [ "$size_kb" -gt "$free_kb" ]; then
    if [ "$(stat -f '%d' "$source_game")" != "$(stat -f '%d' "$dest_apps/common")" ]; then
        die "no hay espacio libre suficiente en el disco de destino."
    fi
    echo "Aviso: queda menos espacio libre que el tamaño del juego. En APFS la copia suele ser un clon y no lo duplica."
fi
ask confirm "¿Copiar? [s/N] "
case "$confirm" in s|S) ;; *) echo "Cancelado."; exit 0 ;; esac

# --- 5. Copia --------------------------------------------------------------
# Se copia a una carpeta temporal y el manifiesto va al final: Steam nunca ve
# un juego a medias.
staging="$dest_apps/common/.ssm-copiando-$$"
cleanup() { [ -e "$staging" ] && rm -rf "$staging"; return 0; }
trap cleanup EXIT
trap 'echo; echo "Copia interrumpida."; exit 130' INT TERM

echo "Copiando... no cierres esta ventana ni abras Steam hasta que termine."
if ! cp -R -c "$source_game" "$staging" 2>/dev/null; then
    rm -rf "$staging"
    cp -R "$source_game" "$staging" || die "la copia ha fallado; no se ha cambiado nada."
fi
[ "$(fingerprint "$source_game")" = "$(fingerprint "$staging")" ] ||
    die "la copia no coincide con el origen; no se ha cambiado nada."
[ ! -e "$dest_game" ] || die "apareció $dest_game durante la copia; no se sobrescribe."
mv "$staging" "$dest_game"
cp "$manifest" "$dest_apps/$manifest_name"

echo
echo "Listo. Comprobado: mismos archivos y mismo tamaño, y $manifest_name copiado."
echo "Abre el wrapper. Si Steam muestra «Instalar», púlsalo eligiendo la misma biblioteca:"
echo "validará los archivos copiados en lugar de descargarlos de nuevo."
