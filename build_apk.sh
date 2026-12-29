#!/usr/bin/env bash
# Compile l'APK de debug (bin/*.apk) avec Buildozer, ou le fichier du Play Store
# (bin/*.aab) avec BUILD_MODE=release.
#
# Contourne deux problèmes connus de python-for-android / buildozer :
#  - le venv hôte de p4a (build/venv) est réutilisé d'une compilation à l'autre
#    et `python -m venv` relancé dessus rend pip incohérent : on le supprime ;
#  - en cas d'échec, buildozer écrit tout l'environnement dans son journal :
#    on retire les variables secrètes avant de le lancer.
set -euo pipefail
cd "$(dirname "$0")"

rm -rf .buildozer/android/platform/build-*/build/venv

# Buildozer installé avec `uv tool` : pip doit s'installer dans son venv, pas en --user.
BUILDOZER_VENV="$(dirname "$(dirname "$(readlink -f "$(command -v buildozer)")")")"

exec env -u JIRA_API_TOKEN -u UV_INDEX_URL -u GITHUB_TOKEN -u GH_TOKEN \
    VIRTUAL_ENV="$BUILDOZER_VENV" \
    buildozer android "${BUILD_MODE:-debug}" "$@"
