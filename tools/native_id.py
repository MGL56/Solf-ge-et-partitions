"""Écrit assets/native.txt : l'appli y voit quand un code téléchargé demande un nouvel APK."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from solfege.core.dev_code import NATIVE_FILE, native_id_of_tree  # noqa: E402

(ROOT / NATIVE_FILE).write_text(native_id_of_tree(str(ROOT)) + "\n", encoding="utf-8")
