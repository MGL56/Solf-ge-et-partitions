#!/usr/bin/env bash
# Écrit dans $1 la clé debug.keystore lue (en base64) dans $KEYSTORE, et la vérifie.
# Tolère les retours à la ligne et l'invite du terminal copiée juste après la clé.
set -uo pipefail

fail() { echo "::error::Secret ANDROID_DEBUG_KEYSTORE_B64 : $1"; exit 1; }

text=$(tr -d '[:space:]' <<< "$KEYSTORE" | grep -oE '^[A-Za-z0-9+/]+={0,2}')
text=${text:0:$((${#text} / 4 * 4))}
case $text in
    MII* | /u3+*) ;;  # PKCS12 ou JKS
    *) fail "ce n'est pas le contenu d'une clé (il doit commencer par MII). Coller le résultat de la commande base64, pas la commande ni le chemin du fichier." ;;
esac
base64 -d <<< "$text" > "$1" 2> /dev/null || fail "texte illisible, à recopier."
keytool -list -keystore "$1" -storepass android -alias androiddebugkey > /tmp/key.txt 2>&1 ||
    fail "clé incomplète (${#text} caractères reçus, environ 3500 attendus) ou autre que debug.keystore : la recopier en entier."
echo "Clé valide. $(grep -i 'SHA-256' /tmp/key.txt)"
