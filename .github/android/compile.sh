#!/usr/bin/env bash
# Dans l'image de compilation : empaquette le code de /src et dépose l'APK dans /out,
# ou le fichier du Play Store (.aab) avec BUILD_MODE=release.
# /keystore : clé de signature (debug.keystore, ou celle de play-key.sh).
set -euo pipefail

rsync -a --delete --exclude /.git --exclude /.buildozer --exclude /bin /src/ /app/
cd /app
rm -rf bin

if [ "${BUILD_MODE:-debug}" = release ]; then
    # Pas de mode test : Google Play interdit de télécharger du code (voir core/edition.py).
    rm launcher.py solfege/core/dev_code.py solfege/ui/dev_card.py
    rm -f assets/native.txt assets/build.json
    export PLAY_APP_ID=org.solfege.pianauta
    # Google refuse un numéro déjà utilisé : les minutes depuis 1970 montent toujours.
    sed -i "/^version = /a android.numeric_version = $(($(date +%s) / 60))" buildozer.spec
    export P4A_RELEASE_KEYSTORE=/keystore P4A_RELEASE_KEYALIAS=pianauta \
        P4A_RELEASE_KEYSTORE_PASSWD=android P4A_RELEASE_KEYALIAS_PASSWD=android
else
    mkdir -p /root/.android
    cp /keystore /root/.android/debug.keystore
fi

if ! ./build_apk.sh > /tmp/build.log 2>&1; then
    grep -v " = '" /tmp/build.log | tail -n 150  # sans les variables d'environnement
    exit 1
fi
cp bin/*.a[pa][kb] /out/
