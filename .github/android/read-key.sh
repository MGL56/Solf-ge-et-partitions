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
if ! keytool -list -keystore "$1" -storepass android -alias androiddebugkey > /tmp/key.txt 2>&1; then
    got=$(stat -c %s "$1")
    # L'en-tête (30 82 xx xx) donne la taille du reste du fichier.
    read -r tag len hi lo < <(od -An -tu1 -N4 "$1")
    if [ "$tag $len" = "48 130" ] && [ $((hi * 256 + lo + 4)) -ne "$got" ]; then
        want=$((hi * 256 + lo + 4))
        fail "copie incomplète ou abîmée : ${#text} caractères lus sur $(((want + 2) / 3 * 4)) attendus. La recopier en entier."
    fi
    fail "taille correcte ($got octets), mais clé refusée : $(head -1 /tmp/key.txt)"
fi
echo "Clé valide. $(grep -i 'SHA-256' /tmp/key.txt)"
