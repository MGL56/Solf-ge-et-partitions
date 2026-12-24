"""Écrit assets/native.txt : l'appli y voit quand un code téléchargé demande un nouvel APK.

Avec ``--spec``, affiche seulement ce qui compte dans buildozer.spec (clé de l'image de
compilation, voir .github/workflows/apk.yml)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from solfege.core.dev_code import NATIVE_FILE, native_id_of_tree, spec_core  # noqa: E402

if "--spec" in sys.argv:
    print(spec_core((ROOT / "buildozer.spec").read_bytes()).decode())
else:
    (ROOT / NATIVE_FILE).write_text(native_id_of_tree(str(ROOT)) + "\n", encoding="utf-8")
