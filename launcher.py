"""Mode test : lance le code téléchargé depuis GitHub à la place de celui de l'APK.

Ce fichier vient toujours de l'APK : il ne dépend de rien d'autre et doit rester simple.
Le téléchargement est dans ``solfege/core/dev_code.py`` ; les deux ne partagent que le
dossier ``dev_code/`` et son ``state.json`` :

- ``dir``     sous-dossier du code à lancer (absent : code de l'APK)
- ``apk``     empreinte de l'APK au moment du téléchargement
- ``started`` un lancement a été tenté
- ``ok``      l'appli s'est affichée avec ce code
- ``error``   pourquoi le dernier code téléchargé a été écarté

Un code qui ne s'affiche pas est écarté : l'ouverture suivante reprend celui de l'APK.
"""
import json
import os
import runpy
import shutil
import sys
import traceback


def read_state(root):
    try:
        with open(os.path.join(root, "state.json"), encoding="utf-8") as f:
            state = json.load(f)
        return state if isinstance(state, dict) else {}
    except (OSError, ValueError):
        return {}


def write_state(root, state):
    tmp = os.path.join(root, "state.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f)
    os.replace(tmp, os.path.join(root, "state.json"))


def apk_id(app_dir):
    """Change à chaque APK installé (écrit par python-for-android)."""
    try:
        with open(os.path.join(app_dir, "private.version"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def select(root, app_dir):
    """Dossier du code téléchargé à lancer, ou ``None`` pour celui de l'APK."""
    state = read_state(root)
    code = None
    if state.get("dir"):
        path = os.path.join(root, state["dir"])
        if state.get("apk") != apk_id(app_dir):
            state = {}  # un APK plus récent a été installé : il l'emporte
        elif not os.path.isfile(os.path.join(path, "main.py")):
            state = {}
        elif state.get("started") and not state.get("ok"):
            state = {"error": state.get("error") or "L'appli ne s'est pas affichée."}
        else:
            state["started"] = True
            code = path
        write_state(root, state)
    if os.path.isdir(root):
        for name in os.listdir(root):  # anciens codes et téléchargements interrompus
            path = os.path.join(root, name)
            if path != code and os.path.isdir(path):
                shutil.rmtree(path, ignore_errors=True)
    return code


def run():
    """Lance le code téléchargé et ne revient pas, ou revient aussitôt s'il n'y en a pas."""
    root = os.path.join(os.environ["ANDROID_PRIVATE"], "dev_code")
    try:
        code = select(root, os.environ["ANDROID_ARGUMENT"])
    except Exception:  # le mode test ne doit jamais empêcher l'appli de l'APK de s'ouvrir
        traceback.print_exc()
        return
    if code is None:
        return
    os.environ["SOLFEGE_CODE_DIR"] = code
    sys.path.insert(0, code)
    try:
        runpy.run_path(os.path.join(code, "main.py"), run_name="__main__")
    except Exception:
        state = read_state(root)
        state["error"] = traceback.format_exc()[-1500:]
        write_state(root, state)
        raise
    sys.exit(0)
