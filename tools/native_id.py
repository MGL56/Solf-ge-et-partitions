"""Écrit assets/native.txt : l'appli y voit quand un code téléchargé demande un nouvel APK.
Écrit aussi assets/build.json (date, branche et commit), affiché dans ses Réglages.

Avec ``--spec``, affiche seulement ce qui compte dans buildozer.spec (clé de l'image de
compilation, voir .github/workflows/apk.yml)."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from solfege.core.dev_code import BUILD_FILE, NATIVE_FILE, native_id_of_tree, spec_core  # noqa: E402


def git(*args):
    out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    return out.stdout.strip()


if "--spec" in sys.argv:
    print(spec_core((ROOT / "buildozer.spec").read_bytes()).decode())
else:
    (ROOT / NATIVE_FILE).write_text(native_id_of_tree(str(ROOT)) + "\n", encoding="utf-8")
    (ROOT / BUILD_FILE).write_text(json.dumps({
        "time": int(time.time()),
        "branch": os.environ.get("GITHUB_REF_NAME") or git("rev-parse", "--abbrev-ref", "HEAD"),
        "sha": os.environ.get("GITHUB_SHA") or git("rev-parse", "HEAD")}), encoding="utf-8")
