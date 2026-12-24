#!/usr/bin/env bash
# Dans l'image de compilation : empaquette le code de /src et dépose l'APK dans /out.
# /keystore : clé de signature (debug.keystore).
set -euo pipefail

rsync -a --delete --exclude /.git --exclude /.buildozer --exclude /bin /src/ /app/
mkdir -p /root/.android
cp /keystore /root/.android/debug.keystore

cd /app
rm -rf bin
if ! ./build_apk.sh > /tmp/build.log 2>&1; then
    grep -v " = '" /tmp/build.log | tail -n 150  # sans les variables d'environnement
    exit 1
fi
cp bin/*.apk /out/
