#!/bin/bash
# Serveur de lecture des partitions sur un Mac (Apple Silicon), sans Docker.
#
#   Installer ou mettre à jour (clé d'accès GitHub, en lecture : le dépôt est privé) :
#     export CLE=github_pat_…
#     curl -fsSL -H "Authorization: Bearer $CLE" -H "Accept: application/vnd.github.raw" https://api.github.com/repos/MGL56/Solf-ge-et-partitions/contents/omr_server/mac.sh | bash
#   Tout retirer : la même commande, terminée par « | bash -s -- retirer ».
#
# Tout est dans ~/.pianauta-serveur, sauf le fichier qui lance le serveur à l'ouverture de session
# (~/Library/LaunchAgents). Aucun mot de passe administrateur, rien d'autre n'est modifié.
set -euo pipefail

DIR="$HOME/.pianauta-serveur"
LABEL=fr.pianauta.serveur
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
PORT=${PORT:-8000}
SOURCE=${PIANAUTA_SOURCE:-https://api.github.com/repos/MGL56/Solf-ge-et-partitions/tarball/main}
CLE=${CLE:-}  # jamais enregistrée
# uv installe Python et les paquets dans $DIR. Version fixée, vérifiée par son empreinte.
UV_URL=https://files.pythonhosted.org/packages/4f/b6/53273f03693939d28b735d44d37dadd578187efefab8f91e1b3fdfb5dbfe/uv-0.14.0-py3-none-macosx_11_0_arm64.whl
UV_SHA=facb765f1064d5831935155ff350e181a691aeb57671edac3df03e4fc19c43ee

stop() { echo "$1" >&2; exit 1; }

unload() {
    launchctl bootout "gui/$(id -u)/$LABEL" >/dev/null 2>&1 || true
}

remove() {
    unload
    rm -rf "$PLIST" "$DIR"
    echo "Le serveur est retiré de ce Mac."
}

new_token() {  # 24 lettres et chiffres sans ambiguïté, par groupes de 4
    (LC_ALL=C tr -dc 'abcdefghjkmnpqrstuvwxyz23456789' </dev/urandom || true) | head -c 24 |
        sed 's/..../&-/g; s/-$//'
}

addresses() {  # réseau privé (Tailscale : 100.64 à 100.127) d'abord, puis Wi-Fi
    ifconfig | awk '$1 == "inet" && $2 !~ /^(127|169\.254)\./ {
        split($2, n, "."); private = n[1] == 100 && n[2] >= 64 && n[2] <= 127
        print (private ? "0 " : "1 ") $2 (private ? "   (Tailscale : marche partout)" : "   (seulement sur le même Wi-Fi)")
    }' | sort -u | cut -c3-
}

install() {
    [ "$(uname -s)-$(uname -m)" = Darwin-arm64 ] || stop "Il faut un Mac M1 ou plus récent."
    [ "$(sw_vers -productVersion | cut -d. -f1)" -ge 14 ] || stop "Il faut macOS 14 ou plus récent."
    mkdir -p "$DIR" "$(dirname "$PLIST")"
    chmod 700 "$DIR"
    tmp=$(mktemp -d)
    trap 'rm -rf "$tmp"' EXIT

    echo "1/4  Téléchargement du serveur…"
    # La clé passe par l'entrée de curl : elle n'apparaît pas dans la liste des programmes.
    { [ -z "$CLE" ] || echo "header = \"Authorization: Bearer $CLE\""; } |
        curl -fsSL -K - "$SOURCE" -o "$tmp/code.tar.gz" ||
        stop "Code introuvable : vérifiez la clé d'accès GitHub (CLE)."
    tar -xzf "$tmp/code.tar.gz" -C "$tmp"
    code=$(dirname "$(dirname "$(ls "$tmp"/*/omr_server/app.py)")")
    curl -fsSL "$UV_URL" -o "$tmp/uv.zip"
    [ "$(shasum -a 256 "$tmp/uv.zip" | cut -d' ' -f1)" = "$UV_SHA" ] || stop "Téléchargement abîmé : relancez."
    unzip -q "$tmp/uv.zip" -d "$tmp/uv"
    uv=$(ls "$tmp"/uv/uv-*.data/scripts/uv)
    chmod +x "$uv"

    echo "2/4  Installation de Python et des paquets…"
    export UV_PYTHON_INSTALL_DIR="$DIR/python" UV_CACHE_DIR="$tmp/cache" UV_LINK_MODE=copy
    export UV_NO_CONFIG=1 UV_PYTHON_PREFERENCE="${UV_PYTHON_PREFERENCE:-only-managed}"
    unload  # l'ancienne version ne lit pas pendant qu'on la remplace
    "$uv" venv -q --clear --python 3.12 "$DIR/venv"
    "$uv" pip install -q --python "$DIR/venv/bin/python" -r "$code/omr_server/requirements.txt"
    rm -rf "$DIR/app"
    mkdir -p "$DIR/app/solfege"
    cp "$code/omr_server/app.py" "$code/omr_server/read_pages.py" "$DIR/app/"
    cp -R "$code/solfege/__init__.py" "$code/solfege/core" "$code/solfege/vendor" "$DIR/app/solfege/"

    echo "3/4  Téléchargement du lecteur de notes (156 Mo, la première fois)…"
    [ ! -f /etc/ssl/cert.pem ] || export SSL_CERT_FILE="${SSL_CERT_FILE:-/etc/ssl/cert.pem}"
    (cd "$DIR/app" && "$DIR/venv/bin/python" -c \
        "import sys; from solfege.core.page_reader import Models; Models(sys.argv[1]).download()" "$DIR/models")

    echo "4/4  Démarrage…"
    [ -s "$DIR/jeton" ] || new_token > "$DIR/jeton"
    chmod 600 "$DIR/jeton"
    : > "$PLIST"
    chmod 600 "$PLIST"  # contient le jeton
    cat > "$PLIST" <<FIN
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array>
    <string>$DIR/venv/bin/python</string><string>-m</string><string>uvicorn</string>
    <string>app:app</string><string>--host</string><string>0.0.0.0</string>
    <string>--port</string><string>$PORT</string><string>--no-access-log</string>
  </array>
  <key>WorkingDirectory</key><string>$DIR/app</string>
  <key>EnvironmentVariables</key><dict>
    <key>OMR_TOKEN</key><string>$(cat "$DIR/jeton")</string>
    <key>OMR_DATA</key><string>$DIR/data</string>
    <key>OMR_MODELS</key><string>$DIR/models</string>
  </dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>$DIR/serveur.log</string>
  <key>StandardErrorPath</key><string>$DIR/serveur.log</string>
</dict></plist>
FIN
    : > "$DIR/serveur.log"
    for _ in 1 2 3 4 5; do  # l'ancienne version met un instant à s'arrêter
        curl -s -o /dev/null "http://127.0.0.1:$PORT/" || break
        sleep 1
    done
    if curl -s -o /dev/null "http://127.0.0.1:$PORT/"; then
        stop "Un autre programme utilise déjà le port $PORT. Arrêtez-le, ou relancez avec un autre port : « | PORT=8010 bash »."
    fi
    for _ in 1 2 3 4 5; do
        launchctl bootstrap "gui/$(id -u)" "$PLIST" 2>/dev/null && break
        sleep 1
    done
    for _ in $(seq 30); do
        if curl -fsS -H "Authorization: Bearer $(cat "$DIR/jeton")" "http://127.0.0.1:$PORT/v1/ping" >/dev/null 2>&1; then
            echo
            echo "C'est prêt. À saisir dans l'appli, avec « Mon Mac » :"
            echo
            echo "  Adresse :"
            addresses | sed "s#^\([0-9.]*\)#    http://\1:$PORT#"
            echo "  Jeton :"
            echo "    $(cat "$DIR/jeton")"
            echo
            echo "Si macOS demande d'autoriser les connexions entrantes pour Python, acceptez."
            return
        fi
        sleep 1
    done
    tail -20 "$DIR/serveur.log" >&2
    stop "Le serveur n'a pas démarré. Envoyez les lignes ci-dessus."
}

# Dans une fonction : « curl | bash » lit tout le fichier avant de commencer.
main() {
    case "${1:-}" in
        "") install ;;
        retirer) remove ;;
        *) stop "Commande inconnue : $1 (seule « retirer » existe)" ;;
    esac
}

main "$@"
