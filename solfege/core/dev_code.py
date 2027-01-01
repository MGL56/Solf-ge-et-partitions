"""Mode test : télécharge le code Python d'une branche GitHub (voir ``launcher.py``).

Seuls le Python et les ressources se remplacent ainsi. Le code Java, les permissions et les
bibliothèques sont figés dans l'APK : ``native_id`` résume ces fichiers, pour savoir quand
il faut recompiler.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import time
import zipfile
from typing import NamedTuple, Optional
from urllib import error, parse, request

from .i18n import tr
from .omr_client import _ssl_context

REPO = "MGL56/Solf-ge-et-partitions"
MAIN = "main"
APK_PAGE = f"https://github.com/{REPO}/actions/workflows/apk.yml"
KEY_PAGE = "https://github.com/settings/personal-access-tokens/new"
API = f"https://api.github.com/repos/{REPO}"
CODE = ("main.py", "solfege/", "assets/")
NATIVE = ("buildozer.spec", "p4a_hook.py", "android_src/", "recipes/")
# Réglages de buildozer.spec sans effet sur ce que le code téléchargé peut utiliser.
SPEC_COSMETIC = (b"title", b"version", b"source.", b"icon.", b"presplash.", b"android.presplash",
                 b"log_level", b"warn_on_root")
# APK du 24/12/2026, compilés avec l'ancienne empreinte (tout buildozer.spec) : même contenu.
OLD_IDS = dict.fromkeys(("c82c4fed0ee6ce27", "026e9dec417932e8", "bb6c00c4df5998e5"),
                        "b3dcfffd26622773")
NATIVE_FILE = os.path.join("assets", "native.txt")  # écrit à la compilation de l'APK
BUILD_FILE = os.path.join("assets", "build.json")  # idem : date, branche et commit de l'APK
KEY_FILE = "github.key"


class DevCodeError(Exception):
    """Message lisible par l'utilisateur."""


# -------------------------------------------------------------------- GitHub
def _get(url: str, timeout: float = 60.0, key: str = "") -> bytes:
    """``key`` : clé d'accès GitHub, nécessaire quand le dépôt est privé."""
    req = request.Request(url, headers={"User-Agent": "lecture-de-notes"})
    if key:  # pas transmise au serveur vers lequel GitHub renvoie pour une archive
        req.add_unredirected_header("Authorization", f"Bearer {key}")
    try:
        with request.urlopen(req, timeout=timeout, context=_ssl_context()) as resp:
            return resp.read()
    except error.HTTPError as exc:
        if exc.code == 401:
            raise DevCodeError(tr("GitHub refuse la clé d'accès : elle est fausse ou a expiré.")) from exc
        if exc.code == 404:
            raise DevCodeError(tr("Branche introuvable, ou clé d'accès GitHub absente ou sans accès à ce "
                                  "dépôt.")) from exc
        if exc.code in (403, 429):
            raise DevCodeError(tr("GitHub limite les demandes : réessayez dans une heure.")) from exc
        raise DevCodeError(tr("Erreur de GitHub ({code}).", code=exc.code)) from exc
    except OSError as exc:
        raise DevCodeError(tr("GitHub injoignable ({reason}).", reason=getattr(exc, "reason", exc))) from exc


class Branch(NamedTuple):
    name: str   # nom sur GitHub, pour le téléchargement
    label: str  # « n° 50 · Trois couleurs », lisible


def branches(key: str = "") -> list[Branch]:
    """Branches du dépôt : ``main``, celles sans pull request, puis les numéros décroissants.

    Le numéro et le titre sont ceux de la dernière pull request de la branche."""
    try:
        names = [b["name"] for b in json.loads(_get(f"{API}/branches?per_page=100", 20, key))]
        pulls = {}
        for pull in json.loads(_get(f"{API}/pulls?state=all&per_page=100", 20, key)):
            head = pull["head"]
            if (head["repo"] or {}).get("full_name") != REPO:  # branche d'une copie du dépôt
                continue
            if pull["number"] > pulls.get(head["ref"], {"number": 0})["number"]:
                pulls[head["ref"]] = pull
        found = [(n, pulls.get(n) if n != MAIN else None) for n in names]
        found.sort(key=lambda f: (f[0] != MAIN, -f[1]["number"] if f[1] else float("-inf"), f[0]))
        return [Branch(n, _pull_label(p) if p else n) for n, p in found]
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise DevCodeError(tr("Réponse de GitHub illisible.")) from exc


def _pull_label(pull: dict) -> str:
    # Le numéro de ticket en fin de titre se confondrait avec celui de la branche.
    title = re.sub(r"\s*\(tickets? [^)]*\)$", "", pull["title"])
    state = "" if pull["state"] == "open" else f" ({tr('fusionnée')})" if pull["merged_at"] else f" ({tr('fermée')})"
    return f"n° {pull['number']} · {title}{state}"


def download(branch: str, key: str = "") -> bytes:
    if key:
        return _get(f"{API}/zipball/refs/heads/{parse.quote(branch)}", key=key)
    return _get(f"https://codeload.github.com/{REPO}/zip/refs/heads/{parse.quote(branch)}")


# ------------------------------------------------------------------- contenu
def spec_core(spec: bytes) -> bytes:
    """``buildozer.spec`` sans commentaires, version, icônes ni listes de fichiers."""
    lines = (line.strip() for line in spec.splitlines())
    return b"\n".join(line for line in lines
                      if line and not line.startswith((b"#",) + SPEC_COSMETIC))


def native_id(files: dict[str, bytes]) -> str:
    """Empreinte de ce qui demande un nouvel APK : Java, permissions, bibliothèques, recettes."""
    digest = hashlib.sha256()
    for name in sorted(files):
        if not name.startswith(NATIVE) or "__pycache__" in name:
            continue
        data = spec_core(files[name]) if name == "buildozer.spec" else files[name]
        digest.update(f"{name}\0{len(data)}\0".encode())
        digest.update(data)
    return digest.hexdigest()[:16]


def native_id_of_tree(root: str) -> str:
    files = {}
    for entry in NATIVE:
        path = os.path.join(root, entry)
        if os.path.isfile(path):
            paths = [path]
        else:
            paths = [os.path.join(d, n) for d, _dirs, names in os.walk(path) for n in names]
        for p in paths:
            with open(p, "rb") as f:
                files[os.path.relpath(p, root).replace(os.sep, "/")] = f.read()
    return native_id(files)


def unpack(archive: bytes) -> tuple[str, dict[str, bytes]]:
    """Commit et fichiers utiles d'une archive GitHub, chemins relatifs au dépôt."""
    try:
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            sha = z.comment.decode("ascii", "replace")
            files = {}
            for info in z.infolist():
                name = info.filename.partition("/")[2]  # sans le dossier « dépôt-branche »
                if info.is_dir() or not name.startswith(CODE + NATIVE):
                    continue
                if ".." in name.split("/"):
                    raise DevCodeError(tr("Archive de GitHub invalide."))
                files[name] = z.read(info)
    except zipfile.BadZipFile as exc:
        raise DevCodeError(tr("Téléchargement incomplet : réessayez.")) from exc
    if "main.py" not in files or not sha.isalnum():
        raise DevCodeError(tr("Archive de GitHub invalide."))
    return sha, files


# -------------------------------------------------------------- installation
def _read(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


class DevCode:
    """Code téléchargé, dans ``<dossier privé>/dev_code``."""

    def __init__(self, private_dir: str, app_dir: str):
        self.root = os.path.join(private_dir, "dev_code")
        self.app_dir = app_dir

    @property
    def state(self) -> dict:
        try:
            with open(os.path.join(self.root, "state.json"), encoding="utf-8") as f:
                state = json.load(f)
            return state if isinstance(state, dict) else {}
        except (OSError, ValueError):
            return {}

    def _write(self, state: dict):
        os.makedirs(self.root, exist_ok=True)
        tmp = os.path.join(self.root, "state.json.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f)
        os.replace(tmp, os.path.join(self.root, "state.json"))

    def _read_app(self, name: str) -> str:
        return _read(os.path.join(self.app_dir, name))

    @property
    def key(self) -> str:
        """Clé d'accès GitHub. Dans son propre fichier, et non dans les réglages : elle ne part
        ainsi dans aucune sauvegarde."""
        return _read(os.path.join(self.root, KEY_FILE))

    def set_key(self, key: str):
        key = "".join(key.split())  # un collage peut ajouter des espaces ou un retour à la ligne
        if not re.fullmatch(r"[A-Za-z0-9_]+", key):
            raise DevCodeError(tr("Ce n'est pas une clé d'accès GitHub."))
        os.makedirs(self.root, exist_ok=True)
        path = os.path.join(self.root, KEY_FILE)
        with open(path, "w", encoding="utf-8") as f:
            f.write(key)
        os.chmod(path, 0o600)

    def apk_build(self) -> dict:
        """``time``, ``branch`` et ``sha`` de l'APK installé, ``{}`` s'il est plus ancien."""
        try:
            build = json.loads(self._read_app(BUILD_FILE))
            return {"time": float(build["time"]), "branch": str(build["branch"]),
                    "sha": str(build["sha"])}
        except (ValueError, KeyError, TypeError):
            return {}

    def needs_apk(self, files: dict[str, bytes]) -> bool:
        """Vrai si ces fichiers demandent un autre APK que celui installé."""
        installed = self._read_app(NATIVE_FILE)
        installed = OLD_IDS.get(installed, installed)
        return bool(installed) and installed != native_id(files)

    def install(self, branch: str, sha: str, files: dict[str, bytes], label: str = ""):
        """Prépare ce code pour le prochain lancement ; celui qui tourne n'est pas touché."""
        if "solfege/core/dev_code.py" not in files:  # on ne pourrait plus en revenir
            raise DevCodeError(tr("Cette branche est trop ancienne pour le mode test."))
        for name, data in files.items():
            if name.endswith(".py") and name.startswith(CODE):
                try:
                    compile(data, name, "exec")
                except (SyntaxError, ValueError) as exc:
                    raise DevCodeError(tr("Ce code contient une erreur ({name} : {exc}).", name=name, exc=exc)) from exc
        folder = f"{sha[:12]}-{time.time_ns()}"
        tmp = os.path.join(self.root, folder + ".tmp")
        try:
            for name, data in files.items():
                if name.startswith(CODE):
                    path = os.path.join(tmp, *name.split("/"))
                    os.makedirs(os.path.dirname(path), exist_ok=True)
                    with open(path, "wb") as f:
                        f.write(data)
            os.replace(tmp, os.path.join(self.root, folder))
        except OSError as exc:
            shutil.rmtree(tmp, ignore_errors=True)
            raise DevCodeError(tr("Enregistrement impossible ({exc}).", exc=exc)) from exc
        self._write({"dir": folder, "sha": sha, "branch": branch, "label": label or branch,
                     "time": time.time(), "apk": self._read_app("private.version")})

    def confirm(self):
        """L'appli s'est affichée : ce code est bon à garder."""
        state = self.state
        if state.get("started") and not state.get("ok"):
            state["ok"] = True
            state.pop("error", None)
            self._write(state)

    def remove(self):
        """Revient au code de l'APK au prochain lancement."""
        self._write({})


def current() -> Optional[DevCode]:
    """Mode test de l'appli installée, ``None`` sur ordinateur."""
    private, app_dir = os.environ.get("ANDROID_PRIVATE"), os.environ.get("ANDROID_ARGUMENT")
    return DevCode(private, app_dir) if private and app_dir else None
