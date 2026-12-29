"""Sauvegarde des données : statistiques, réglages et partitions dans un seul fichier .zip.

Sert à deux choses :

- le fichier que l'utilisateur enregistre et restaure depuis les Réglages ;
- ``backup/auto.zip``, refait quand l'appli passe en arrière-plan. C'est le seul fichier que
  Google sauvegarde (voir ``p4a_hook.py``) : le reste du dossier privé, Python compris,
  dépasserait la limite de 25 Mo et rien ne serait gardé.

Le son des partitions n'y est pas : le téléphone le refabrique. Les PDF et photos d'origine
non plus, ni l'adresse et le jeton du serveur, qui n'ont rien à faire dans un fichier partagé.

Une restauration est d'abord préparée et vérifiée dans ``restore/``, puis mise en place au
démarrage suivant, avant l'ouverture de la base (``apply_pending``).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sqlite3
import zipfile
from contextlib import closing
from datetime import datetime

from .i18n import tr
from .storage import Storage

FORMAT = 1
DB = "solfege.db"
MANIFEST = "sauvegarde.json"
READY_MARK = "pret"
SECRETS = ("setting_omr_url", "setting_omr_token")
MAX_BYTES = 500_000_000  # une fois décompressé
_SCORE = re.compile(r"scores/[0-9]+/(original/)?score\.(mxl|musicxml|mscz)")
_COMPOSITION = re.compile(r"scores/[0-9]+/composition\.json")  # partition écrite dans l'appli


class BackupError(Exception):
    """Message lisible par l'utilisateur."""


def auto_path(data_dir: str) -> str:
    return os.path.join(data_dir, "backup", "auto.zip")


def _pending(data_dir: str) -> str:
    return os.path.join(data_dir, "restore")


# --------------------------------------------------------------- écriture
def create(data_dir: str, dest: str):
    """Écrit la sauvegarde dans ``dest``. Utilisable depuis n'importe quel fil."""
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    db_path, tmp = os.path.join(data_dir, DB), dest + ".tmp"
    snapshot = dest + ".db"
    try:
        _remove(snapshot)
        with closing(sqlite3.connect(db_path, timeout=15)) as src, \
                closing(sqlite3.connect(snapshot)) as copy:
            src.backup(copy)
            copy.execute("PRAGMA foreign_keys = ON")
            with copy:
                copy.executemany("DELETE FROM kv WHERE key = ?", [(k,) for k in SECRETS])
                # Conversions en cours ou ratées : leur PDF n'est pas dans la sauvegarde.
                copy.execute("DELETE FROM scores WHERE status != 'ready'")
                copy.execute("UPDATE scores SET has_audio = 0, audio_status = NULL, "
                             "audio_job = NULL, audio_error = NULL")
            copy.execute("VACUUM")  # efface vraiment le jeton du fichier
            ids = [r[0] for r in copy.execute("SELECT id FROM scores")]
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(MANIFEST, json.dumps(
                {"format": FORMAT, "date": datetime.now().isoformat(timespec="seconds")}))
            z.write(snapshot, DB)
            for score_id in ids:
                names = [f"{sub}score.{ext}" for sub in ("", "original/")
                         for ext in ("mxl", "musicxml", "mscz")]
                for name in (*names, "composition.json"):
                    name = f"scores/{score_id}/{name}"
                    path = os.path.join(data_dir, *name.split("/"))
                    if os.path.isfile(path):
                        z.write(path, name)
        os.replace(tmp, dest)
    except (OSError, sqlite3.Error, zipfile.BadZipFile) as exc:
        raise BackupError(tr("Sauvegarde impossible ({exc}).", exc=exc)) from exc
    finally:
        _remove(snapshot)
        _remove(tmp)


def refresh_auto(data_dir: str) -> bool:
    """Refait la sauvegarde automatique si la base a changé depuis la précédente."""
    dest = auto_path(data_dir)
    changed = os.stat(os.path.join(data_dir, DB)).st_mtime_ns
    try:
        if os.stat(dest).st_mtime_ns == changed:
            return False
    except OSError:
        pass
    create(data_dir, dest)
    os.utime(dest, ns=(changed, changed))
    return True


# ----------------------------------------------------------- restauration
def prepare_restore(data_dir: str, archive: str) -> dict:
    """Vérifie ``archive`` et la prépare. ``confirm_restore`` la valide ensuite pour le
    prochain démarrage.

    Rien n'est modifié dans les données actuelles. Renvoie la date de la sauvegarde et ce
    qu'elle contient ; lève ``BackupError`` si le fichier n'est pas utilisable.
    """
    pending = _pending(data_dir)
    shutil.rmtree(pending, ignore_errors=True)
    try:
        os.makedirs(os.path.join(pending, "scores"))
        with zipfile.ZipFile(archive) as z:
            names = z.namelist()
            if MANIFEST not in names or DB not in names:
                raise BackupError(tr("Ce fichier n'est pas une sauvegarde de l'appli."))
            manifest = json.loads(z.read(MANIFEST))
            if manifest["format"] > FORMAT:
                raise BackupError(tr("Cette sauvegarde vient d'une version plus récente : "
                                     "mettez d'abord l'appli à jour."))
            wanted = [DB] + [n for n in names if _SCORE.fullmatch(n) or _COMPOSITION.fullmatch(n)]
            if sum(z.getinfo(n).file_size for n in wanted) > MAX_BYTES:
                raise BackupError(tr("Cette sauvegarde est trop grosse."))
            for name in wanted:
                z.extract(name, pending)
        info = _check(data_dir, pending)
        info["date"] = str(manifest.get("date", ""))
        return info
    except BackupError:
        cancel_restore(data_dir)
        raise
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, NotImplementedError,
            EOFError, zipfile.BadZipFile, zipfile.zlib.error, sqlite3.Error) as exc:
        cancel_restore(data_dir)
        raise BackupError(tr("Ce fichier est abîmé ou n'est pas une sauvegarde de l'appli.")) from exc


def _check(data_dir: str, pending: str) -> dict:
    """Ouvre la base restaurée comme le fera l'appli, et y remet le serveur de ce téléphone."""
    path = os.path.join(pending, DB)
    with closing(sqlite3.connect(path)) as db:
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise BackupError(tr("Cette sauvegarde est abîmée."))
    current = os.path.join(data_dir, DB)
    secrets = []
    if os.path.exists(current):
        with closing(sqlite3.connect(current, timeout=15)) as db:
            secrets = db.execute("SELECT key, value FROM kv WHERE key IN (?, ?)", SECRETS).fetchall()
    storage = Storage(path)  # met à niveau une base plus ancienne
    try:
        with storage.db:
            storage.db.executemany("INSERT OR REPLACE INTO kv(key, value) VALUES (?, ?)", secrets)
        scores = 0
        for row in storage.db.execute("SELECT id, score_file FROM scores").fetchall():
            name = f"scores/{row['id']}/{row['score_file']}"
            if _SCORE.fullmatch(name) and os.path.isfile(os.path.join(pending, *name.split("/"))):
                scores += 1
            else:  # sans son fichier, elle ne s'ouvrirait pas : le reste compte plus
                with storage.db:
                    storage.db.execute("DELETE FROM scores WHERE id = ?", (row["id"],))
        sessions = storage.db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
    finally:
        storage.close()
    return {"sessions": sessions, "scores": scores}


def confirm_restore(data_dir: str):
    with open(os.path.join(_pending(data_dir), READY_MARK), "w"):
        pass


def cancel_restore(data_dir: str):
    shutil.rmtree(_pending(data_dir), ignore_errors=True)


def apply_pending(data_dir: str) -> bool:
    """Met en place une restauration préparée. À appeler avant d'ouvrir la base.

    Interrompue à n'importe quelle étape, elle reprend au démarrage suivant.
    """
    pending = _pending(data_dir)
    if not os.path.exists(os.path.join(pending, READY_MARK)):
        cancel_restore(data_dir)
        return False
    scores, old = os.path.join(data_dir, "scores"), os.path.join(data_dir, "scores.old")
    new_scores, new_db = os.path.join(pending, "scores"), os.path.join(pending, DB)
    if os.path.isdir(new_scores):
        shutil.rmtree(old, ignore_errors=True)
        if os.path.isdir(scores):
            os.replace(scores, old)
        os.replace(new_scores, scores)
    if os.path.exists(new_db):
        for suffix in ("-journal", "-wal", "-shm"):  # d'une autre base : la corromprait
            _remove(os.path.join(data_dir, DB + suffix))
        os.replace(new_db, os.path.join(data_dir, DB))
    # Le repère part en premier : sans lui, le reste du dossier est ignoré.
    _remove(os.path.join(pending, READY_MARK))
    shutil.rmtree(pending, ignore_errors=True)
    shutil.rmtree(old, ignore_errors=True)
    return True


def restore_at_startup(data_dir: str) -> bool:
    """Restauration demandée, ou nouvelle installation où Google a remis ``auto.zip``."""
    if apply_pending(data_dir):
        return True
    if os.path.exists(os.path.join(data_dir, DB)) or not os.path.exists(auto_path(data_dir)):
        return False
    prepare_restore(data_dir, auto_path(data_dir))
    confirm_restore(data_dir)
    return apply_pending(data_dir)


def _remove(path: str):
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
