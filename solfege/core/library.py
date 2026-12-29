"""Bibliothèque de partitions : import (PDF ou MusicXML) et conversion.

Chaque partition a son dossier ``<racine>/<id>/`` :
``source.pdf`` (si importée depuis un PDF), ``score.mxl`` ou
``score.musicxml`` (partition lue par l'appli), ``score.mscz`` (fichier
MuseScore produit par le serveur) et ``audio/<tempo>.ogg`` + ``.mpos``
(audio rendu par MuseScore à ce tempo et instants de début des mesures ; une
version par tempo demandé). Une partition écrite dans l'appli garde en plus
``composition.json``, pour continuer à l'écrire. Une partition corrigée dans l'appli garde sa version
d'origine, avec son audio, dans ``original/``. Les métadonnées sont dans SQLite.

Les méthodes ``convert`` (serveur) et ``read_here`` (sur l'appareil) sont
bloquantes : l'interface les appelle dans un fil d'exécution séparé.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sqlite3
import threading
import time
from datetime import date, datetime
from typing import Callable, Optional

from . import composer, difficulty, musicxml
from . import i18n
from .i18n import Table, ordinal, tr
from .omr_client import OmrClient, OmrError
from .page_reader import PageReader, ReaderError, Stopped

UPLOADING, QUEUED, CONVERTING, READY, FAILED = (
    "uploading", "queued", "converting", "ready", "failed")
AUDIO_PENDING = "pending"
MAX_AUDIO_VERSIONS = 6  # tempos gardés par partition (environ 1 Mo par minute de musique)
RENDERS = ("score.mscz", "score.ogg", "score.mpos", "audio")  # tirés de la partition
# Colonne ``origin`` : d'où vient une partition fournie avec l'appli (vide : à l'utilisateur).
EXAMPLE, PIECE = "example:", "catalogue:"
UNKNOWN_TEMPO = 0  # audio d'un ancien serveur, tempo non communiqué
MAX_PHOTOS = 20  # comme le serveur
PDF, PHOTOS, SCORE = "pdf", "photos", "score"  # fichiers à importer (``import_kind``)
PHOTO_TYPES = ((b"\xff\xd8\xff", ".jpg"), (b"\x89PNG\r\n\x1a\n", ".png"))
POLL_SECONDS = 1.0
ON_PHONE = "telephone"  # à la place du numéro de travail : lecture sur l'appareil


MONTHS = Table(enumerate(("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
          "octobre", "novembre", "décembre"), start=1))
# Nom donné autrefois aux photos, avec la date ; la fin est celle d'une copie ou d'une suite.
DATED_TITLE = re.compile(r"Partition photographiée le \d\d/\d\d à \d\d:\d\d((?: \([^()]*\))*)")


def with_title(row) -> dict:
    """Ligne de la base ; les titres des partitions fournies avec l'appli suivent la langue."""
    row = dict(row)
    if row.get("origin"):
        row["title"] = tr(row["title"])
    return row


def added_on(row: dict, today: Optional[date] = None) -> str:
    """Jour d'ajout d'une partition : « 25 décembre », avec l'année si elle est passée."""
    day = datetime.fromisoformat(row["created_at"]).date()
    first = day.day == 1 and i18n.language == i18n.FRENCH
    text = tr("{day} {month}", day="1er" if first else day.day, month=MONTHS[day.month])
    if day.year == (today or date.today()).year:
        return text
    return tr("{date} {year}", date=text, year=day.year)


def step_text(status: dict) -> Optional[str]:
    """Étape en cours annoncée par le serveur (None : ancien serveur)."""
    step = status.get("step")
    if step == "prepare":
        return tr("Préparation des pages…")
    if step == "recognize":
        page, pages = status.get("page"), status.get("pages")
        if page and pages and pages > 1:
            return tr("Lecture des notes, page {page} sur {pages}…", page=page, pages=pages)
        return tr("Lecture des notes…")
    if step == "render":
        return tr("Création du son…")
    return None


def _facts(score: musicxml.Score) -> dict:
    """Ce que la liste affiche d'une partition, à recalculer quand ses notes changent."""
    return {"measures": score.measure_count, "level": difficulty.level(score)}


class Library:
    def __init__(self, storage, root: str):
        self.storage = storage
        self.root = root
        self._local = threading.local()
        self.fractions: dict[int, float] = {}  # avancement (0 → 1) de l'étape en cours, si connu
        os.makedirs(root, exist_ok=True)

    @property
    def db(self) -> sqlite3.Connection:
        """Connexion du fil courant : SQLite interdit de partager la connexion
        principale avec les fils de conversion."""
        if threading.current_thread() is threading.main_thread() or self.storage.path == ":memory:":
            return self.storage.db
        conn = getattr(self._local, "db", None)
        if conn is None:
            conn = sqlite3.connect(self.storage.path, timeout=15)
            conn.row_factory = sqlite3.Row
            self._local.db = conn
        return conn

    def close_thread_connection(self):
        conn = getattr(self._local, "db", None)
        if conn is not None:
            conn.close()
            self._local.db = None

    # ----------------------------------------------------------- lecture
    def scores(self) -> list[dict]:
        rows = self.db.execute("SELECT * FROM scores ORDER BY created_at DESC, id DESC")
        return [with_title(r) for r in rows]

    def split_scores(self) -> tuple[list[dict], list[dict]]:
        """(partitions de l'utilisateur, partitions fournies avec l'appli)."""
        rows = self.scores()
        return [r for r in rows if not r["origin"]], [r for r in rows if r["origin"]]

    def next_title(self) -> str:
        """Nom proposé pour des photos : « Partition 3 » si la 2 est la dernière."""
        numbered = re.escape(tr("Partition {n}", n="@")).replace("@", r"(\d+)\b")
        found = (re.match(numbered, r["title"]) for r in self.scores())
        return tr("Partition {n}", n=max((int(m.group(1)) for m in found if m), default=0) + 1)

    def shorten_dated_titles(self):
        """Remplace les anciens noms automatiques, avec la date, par des noms numérotés."""
        for row in reversed(self.scores()):  # les plus anciennes d'abord
            old = DATED_TITLE.fullmatch(row["title"])
            if old:
                self.rename(row["id"], self.next_title() + old.group(1))

    def get(self, score_id: int) -> Optional[dict]:
        row = self.db.execute("SELECT * FROM scores WHERE id = ?", (score_id,)).fetchone()
        return with_title(row) if row else None

    def folder(self, score_id: int) -> str:
        return os.path.join(self.root, str(score_id))

    def score_path(self, row: dict) -> Optional[str]:
        if not row.get("score_file"):
            return None
        return os.path.join(self.folder(row["id"]), row["score_file"])

    def mscz_path(self, row: dict) -> Optional[str]:
        path = os.path.join(self.folder(row["id"]), "score.mscz")
        return path if row.get("has_mscz") and os.path.exists(path) else None

    def audio_versions(self, row: dict) -> dict[int, tuple[str, str]]:
        """{tempo: (audio .ogg, positions .mpos)} rendus par MuseScore."""
        out = {}
        folder = self.folder(row["id"])
        legacy = os.path.join(folder, "score.ogg"), os.path.join(folder, "score.mpos")
        if all(os.path.exists(p) for p in legacy):
            out[UNKNOWN_TEMPO] = legacy
        audio = os.path.join(folder, "audio")
        if os.path.isdir(audio):
            for name in os.listdir(audio):
                stem, ext = os.path.splitext(name)
                if ext == ".ogg" and stem.isdigit():
                    mpos = os.path.join(audio, stem + ".mpos")
                    if os.path.exists(mpos):
                        out[int(stem)] = (os.path.join(audio, name), mpos)
        return out

    def _audio_target(self, score_id: int, tempo: Optional[float]) -> tuple[str, str]:
        folder = os.path.join(self.folder(score_id), "audio")
        os.makedirs(folder, exist_ok=True)
        key = round(tempo) if tempo else UNKNOWN_TEMPO
        return os.path.join(folder, f"{key}.ogg"), os.path.join(folder, f"{key}.mpos")

    def _prune_audio(self, score_id: int, keep: str):
        versions = sorted(self.audio_versions({"id": score_id}).values(),
                          key=lambda paths: os.path.getmtime(paths[0]), reverse=True)
        for ogg, mpos in versions[MAX_AUDIO_VERSIONS:]:
            if ogg != keep:
                for path in (ogg, mpos):
                    try:
                        os.remove(path)
                    except OSError:
                        pass

    def load(self, row: dict) -> musicxml.Score:
        path = self.score_path(row)
        if not path:
            raise musicxml.ScoreError(tr("Partition pas encore disponible"))
        score = musicxml.load(path)
        if row.get("origin"):
            score.title = tr(score.title)
        return score

    # ----------------------------------------------------------- écriture
    def _insert(self, title: str, status: str, **fields) -> int:
        with self.db:
            cur = self.db.execute(
                "INSERT INTO scores(title, created_at, status) VALUES (?,?,?)",
                (title, datetime.now().isoformat(timespec="seconds"), status))
        score_id = cur.lastrowid
        os.makedirs(self.folder(score_id), exist_ok=True)
        if fields:
            self.update(score_id, **fields)
        return score_id

    def update(self, score_id: int, **fields):
        allowed = {"title", "status", "job_id", "error", "score_file", "has_mscz", "tempo",
                   "measures", "progress", "has_audio", "audio_status", "audio_job",
                   "audio_error", "audio_tempo", "origin", "level", "per_line"}
        keys = [k for k in fields if k in allowed]
        if not keys:
            return
        with self.db:
            self.db.execute(
                f"UPDATE scores SET {', '.join(k + ' = ?' for k in keys)} WHERE id = ?",
                [fields[k] for k in keys] + [score_id])

    def fill_levels(self, should_stop: Callable[[], bool] = lambda: False) -> bool:
        """Calcule le niveau des partitions importées avant qu'il existe. Long : à lancer dans
        un fil séparé. Vrai si au moins un niveau a été ajouté."""
        rows = [r for r in self.split_scores()[0] if r["status"] == READY and r["level"] is None]
        for row in rows:
            if should_stop():
                break
            try:
                level = difficulty.level(self.load(row))
            except (musicxml.ScoreError, OSError):
                level = difficulty.UNKNOWN
            self.update(row["id"], level=level)
        return bool(rows)

    def rename(self, score_id: int, title: str):
        title = title.strip()
        if title:
            self.update(score_id, title=title[:200])

    def delete(self, score_id: int):
        with self.db:
            self.db.execute("DELETE FROM scores WHERE id = ?", (score_id,))
        shutil.rmtree(self.folder(score_id), ignore_errors=True)

    # -------------------------------------------------------- corrections
    def _original(self, score_id: int) -> str:
        return os.path.join(self.folder(score_id), "original")

    def is_edited(self, score_id: int) -> bool:
        return os.path.isdir(self._original(score_id))

    def _drop_renders(self, score_id: int):
        """Retire le son et le .mscz, qui ne correspondent plus à la partition."""
        folder = self.folder(score_id)
        for name in RENDERS:
            path = os.path.join(folder, name)
            if os.path.isdir(path):
                shutil.rmtree(path, ignore_errors=True)
            elif os.path.exists(path):
                os.remove(path)

    def save_edit(self, score_id: int, data: bytes):
        """Enregistre une partition corrigée (``.mxl``). La première fois, la version
        d'origine et ses rendus sont mis de côté pour ``restore_original``."""
        score = musicxml.parse(data)  # valide avant d'enregistrer
        row = self.get(score_id)
        folder, original = self.folder(score_id), self._original(score_id)
        tmp = os.path.join(folder, "score.tmp")
        with open(tmp, "wb") as f:
            f.write(data)
        if not self.is_edited(score_id):
            draft = original + ".tmp"  # renommé une fois complet
            shutil.rmtree(draft, ignore_errors=True)
            os.makedirs(draft)
            for name in (row["score_file"], *RENDERS):
                path = os.path.join(folder, name)
                if os.path.isdir(path):
                    shutil.copytree(path, os.path.join(draft, name))
                elif os.path.exists(path):
                    shutil.copy2(path, os.path.join(draft, name))
            os.replace(draft, original)
        os.replace(tmp, os.path.join(folder, "score.mxl"))
        self._drop_renders(score_id)
        self.update(score_id, score_file="score.mxl", **_facts(score), has_mscz=0, has_audio=0,
                    audio_status=None, audio_job=None, audio_error=None)

    # ------------------------------------------------ partitions écrites ici
    def _composition_path(self, score_id: int) -> str:
        return os.path.join(self.folder(score_id), "composition.json")

    def is_composed(self, score_id: int) -> bool:
        return os.path.isfile(self._composition_path(score_id))

    def composition(self, score_id: int) -> composer.Composition:
        """Partition écrite dans l'appli ; lève ``ValueError`` ou ``OSError`` si illisible."""
        with open(self._composition_path(score_id), encoding="utf-8") as f:
            comp = composer.Composition.from_json(f.read())
        comp.title = self.get(score_id)["title"]  # renommée depuis, peut-être
        return comp

    def save_composition(self, comp: composer.Composition, score_id: Optional[int] = None) -> int:
        """Enregistre une partition écrite dans l'appli, nouvelle si ``score_id`` est vide."""
        rendered = composer.render(comp)
        data = musicxml.write_mxl(rendered.root)
        new = score_id is None
        if new:
            score_id = self._insert(comp.title, CONVERTING, job_id=ON_PHONE)
        folder = self.folder(score_id)
        try:
            for path, content in ((os.path.join(folder, "score.mxl"), data),
                                  (self._composition_path(score_id), comp.to_json().encode())):
                with open(path + ".tmp", "wb") as f:
                    f.write(content)
                os.replace(path + ".tmp", path)
        except OSError:
            if new:
                self.delete(score_id)
            raise
        self._drop_renders(score_id)
        self.update(score_id, title=comp.title, status=READY, job_id=None,
                    score_file="score.mxl", **_facts(rendered.score), tempo=None, has_mscz=0,
                    has_audio=0, audio_status=None, audio_job=None, audio_error=None)
        return score_id

    def restore_original(self, score_id: int):
        """Annule toutes les corrections enregistrées."""
        folder, original = self.folder(score_id), self._original(score_id)
        names = os.listdir(original)
        score_file = next(n for n in names if n in ("score.mxl", "score.musicxml"))
        self._drop_renders(score_id)
        for name in names:
            path = os.path.join(original, name)
            if os.path.isdir(path):
                shutil.copytree(path, os.path.join(folder, name))
            else:
                shutil.copyfile(path, os.path.join(folder, name))  # date neuve : voir version
        shutil.rmtree(original)
        has_audio = bool(self.audio_versions({"id": score_id}))
        self.update(score_id, score_file=score_file,
                    **_facts(musicxml.load(os.path.join(folder, score_file))),
                    has_mscz=int("score.mscz" in names), has_audio=int(has_audio),
                    audio_status=READY if has_audio else None, audio_job=None, audio_error=None)

    def duplicate(self, score_id: int) -> int:
        """Copie indépendante d'une partition, avec son audio ; renvoie son identifiant."""
        row = self.get(score_id)
        copy_id = self._insert(f"{row['title'][:190]} ({tr('copie')})", READY)
        shutil.copytree(self.folder(score_id), self.folder(copy_id), dirs_exist_ok=True)
        has_audio = bool(self.audio_versions({"id": copy_id}))
        self.update(copy_id, score_file=row["score_file"], measures=row["measures"],
                    level=row["level"], per_line=row["per_line"],
                    tempo=row["tempo"], has_mscz=row["has_mscz"], has_audio=int(has_audio),
                    audio_status=READY if has_audio else None)
        return copy_id

    def version(self, score_id: int):
        """Change dès que la partition est corrigée ou restaurée."""
        path = self.score_path(self.get(score_id) or {})
        try:
            return path, os.stat(path).st_mtime_ns
        except (OSError, TypeError):
            return None

    def import_musicxml(self, path: str, title: Optional[str] = None,
                        filename: Optional[str] = None) -> int:
        """Importe un .mxl/.musicxml ; lève ``ScoreError`` s'il est illisible.
        ``filename`` donne le titre si la partition n'en contient pas."""
        with open(path, "rb") as f:
            data = f.read()
        score = musicxml.parse(data)  # valide avant d'enregistrer
        ext = ".mxl" if data[:2] == b"PK" else ".musicxml"
        name = title or score.title or _stem(filename or path)
        score_id = self._insert(name, READY)
        dest = os.path.join(self.folder(score_id), "score" + ext)
        with open(dest, "wb") as f:
            f.write(data)
        self.update(score_id, score_file="score" + ext, **_facts(score))
        return score_id

    def install_examples(self, examples_dir: str) -> list[int]:
        """Copie dans la bibliothèque les partitions d'exemple livrées avec
        l'appli (un dossier par exemple, décrit par ``example.json``). Chaque
        exemple n'est installé qu'une fois : supprimé, il ne revient pas."""
        if not os.path.isdir(examples_dir):
            return []
        done = set(self.storage.get("examples_installed") or [])
        added = []
        for name in sorted(os.listdir(examples_dir)):
            src = os.path.join(examples_dir, name)
            meta_path = os.path.join(src, "example.json")
            if name in done or not os.path.isfile(meta_path):
                continue
            try:
                with open(meta_path, encoding="utf-8") as f:
                    meta = json.load(f)
                score_file = meta["score_file"]
                if not os.path.isfile(os.path.join(src, score_file)):
                    continue
            except (OSError, ValueError, KeyError):
                continue
            score_id = self._insert(meta.get("title") or name, READY)
            dest = self.folder(score_id)
            for item in os.listdir(src):
                if item != "example.json" and os.path.isfile(os.path.join(src, item)):
                    shutil.copyfile(os.path.join(src, item), os.path.join(dest, item))
            has_audio = bool(self.audio_versions({"id": score_id}))
            self.update(score_id, score_file=score_file,
                        has_mscz=int(os.path.exists(os.path.join(dest, "score.mscz"))),
                        measures=meta.get("measures"), tempo=meta.get("tempo"),
                        has_audio=int(has_audio),
                        audio_status=READY if has_audio else None, origin=EXAMPLE + name)
            done.add(name)
            added.append(score_id)
        if added:
            self.storage.set("examples_installed", sorted(done))
        return added

    def add_pdf(self, path: str, title: Optional[str] = None) -> int:
        with open(path, "rb") as f:
            if f.read(5) != b"%PDF-":
                raise OmrError(tr("Ce fichier n'est pas un PDF"))
        score_id = self._insert(title or _stem(path), UPLOADING)
        shutil.copyfile(path, os.path.join(self.folder(score_id), "source.pdf"))
        return score_id

    def add_photos(self, paths: list[str], title: Optional[str] = None) -> int:
        """Photos d'une partition (une par page, dans l'ordre), à convertir."""
        if not paths:
            raise OmrError(tr("Aucune photo"))
        if len(paths) > MAX_PHOTOS:
            raise OmrError(tr("{n} photos au plus par partition", n=MAX_PHOTOS))
        exts = []
        for path in paths:
            with open(path, "rb") as f:
                head = f.read(8)
            ext = next((e for magic, e in PHOTO_TYPES if head.startswith(magic)), None)
            if ext is None:
                raise OmrError(tr("{name} : format non pris en charge "
                                  "(JPEG ou PNG seulement)", name=os.path.basename(path)))
            exts.append(ext)
        score_id = self._insert(title or self.next_title(), UPLOADING)
        folder = os.path.join(self.folder(score_id), "photos")
        os.makedirs(folder, exist_ok=True)
        for number, (path, ext) in enumerate(zip(paths, exts), start=1):
            shutil.copyfile(path, os.path.join(folder, f"{number:02d}{ext}"))
        return score_id

    def photos(self, score_id: int) -> list[str]:
        folder = os.path.join(self.folder(score_id), "photos")
        if not os.path.isdir(folder):
            return []
        return [os.path.join(folder, n) for n in sorted(os.listdir(folder))
                if n.endswith((".jpg", ".png"))]

    def pending(self) -> list[dict]:
        """Conversions à (re)suivre, par exemple après un redémarrage de l'appli."""
        rows = self.db.execute(
            "SELECT * FROM scores WHERE status IN (?, ?, ?)", (UPLOADING, QUEUED, CONVERTING))
        return [dict(r) for r in rows]

    def pending_audio(self) -> list[dict]:
        rows = self.db.execute("SELECT * FROM scores WHERE audio_status = ?", (AUDIO_PENDING,))
        return [dict(r) for r in rows]

    # ------------------------------------------------------------ attente
    def _wait(self, client: OmrClient, job_id: str, on_status, sleep, should_stop) -> Optional[dict]:
        """Interroge le serveur jusqu'à la fin du travail (None si interrompu)."""
        while not should_stop():
            status = client.status(job_id)
            state = status.get("status")
            if state == "done":
                return status
            if state == "failed":
                raise OmrError(status.get("error") or tr("Échec de la conversion"))
            on_status(status)
            sleep(POLL_SECONDS)
        return None

    # --------------------------------------------------------- conversion
    def convert(self, score_id: int, client: OmrClient,
                on_change: Callable[[], None] = lambda: None,
                sleep: Callable[[float], None] = time.sleep,
                should_stop: Callable[[], bool] = lambda: False):
        """Envoie le PDF (si besoin), attend la fin et récupère le résultat."""
        row = self.get(score_id)
        if row is None:
            return
        try:
            job_id = row.get("job_id")
            if not job_id or job_id == ON_PHONE:
                self.update(score_id, status=UPLOADING, job_id=None, error=None, progress=None)
                on_change()
                shown = -1

                def on_progress(part):
                    nonlocal shown
                    percent = int(part * 20) * 5  # de 5 en 5 : chaque pas redessine la liste
                    if percent != shown:
                        shown = percent
                        self.fractions[score_id] = part
                        self.update(score_id, progress=f"{percent} %")
                        on_change()

                photos = self.photos(score_id)
                if photos:
                    job_id = client.submit_files([
                        (p, os.path.basename(p), "image/png" if p.endswith(".png") else "image/jpeg")
                        for p in photos], on_progress=on_progress)
                else:
                    pdf = os.path.join(self.folder(score_id), "source.pdf")
                    job_id = client.submit(pdf, filename=f"{row['title']}.pdf",
                                           on_progress=on_progress)
                self.fractions.pop(score_id, None)
                self.update(score_id, job_id=job_id, status=QUEUED, progress=None)
                on_change()
            state = {"row": row}

            def on_status(status):
                new = CONVERTING if status.get("status") == "running" else QUEUED
                progress = (tr("{nth} dans la file", nth=ordinal(status["position"], feminine=True)) if status.get("position")
                            else step_text(status))
                page, pages = status.get("page"), status.get("pages")
                if status.get("step") == "recognize" and page and pages and pages > 1:
                    self.fractions[score_id] = (page - 1) / pages
                else:
                    self.fractions.pop(score_id, None)
                current = state["row"]
                if new != current["status"] or progress != current.get("progress"):
                    self.update(score_id, status=new, progress=progress)
                    state["row"] = self.get(score_id) or current
                    on_change()

            status = self._wait(client, job_id, on_status, sleep, should_stop)
            if status is not None:
                self._fetch(score_id, row["title"], job_id, status, client)
                on_change()
        except OmrError as exc:
            if self.get(score_id) is not None:
                self.update(score_id, status=FAILED, error=str(exc), progress=None)
                if "introuvable" in str(exc):
                    self.update(score_id, job_id=None)  # renvoyer le PDF au prochain essai
            on_change()
        except musicxml.ScoreError as exc:
            self.update(score_id, status=FAILED, error=tr("Résultat illisible : {exc}", exc=exc),
                        progress=None)
            on_change()
        finally:
            self.fractions.pop(score_id, None)

    def read_here(self, score_id: int, reader: PageReader,
                  pdf_pages: Callable[[str, str], list[str]],
                  on_change: Callable[[], None] = lambda: None,
                  should_stop: Callable[[], bool] = lambda: False):
        """Lit les photos ou le PDF sur l'appareil, sans serveur."""
        folder = self.folder(score_id)
        work = os.path.join(folder, "lecture")
        self.update(score_id, status=CONVERTING, job_id=ON_PHONE, error=None, progress=None)
        on_change()
        shown = None

        def on_step(text, part):
            nonlocal shown
            step = text, None if part is None else int(part * 50)
            if step == shown:  # chaque changement redessine la liste
                return
            shown = step
            if part is None:
                self.fractions.pop(score_id, None)
            else:
                self.fractions[score_id] = part
            self.update(score_id, progress=text)
            on_change()

        def failed(message):
            self.update(score_id, status=FAILED, job_id=None, error=message, progress=None)

        try:
            shutil.rmtree(work, ignore_errors=True)
            os.makedirs(work)
            pages = self.photos(score_id)
            if not pages:
                images = os.path.join(work, "pages")
                os.makedirs(images)
                pages = pdf_pages(os.path.join(folder, "source.pdf"), images)
            result = os.path.join(work, "score.musicxml")
            reader.read(pages, result, on_step,
                        lambda: should_stop() or not os.path.isdir(folder))
            score = musicxml.load(result)
            os.replace(result, os.path.join(folder, "score.musicxml"))
            self.update(score_id, status=READY, job_id=None, score_file="score.musicxml",
                        **_facts(score), error=None, progress=None)
        except Stopped:
            pass  # supprimée, ou appli fermée : voir fail_interrupted
        except ReaderError as exc:
            failed(str(exc))
        except musicxml.ScoreError as exc:
            failed(tr("Résultat illisible : {exc}", exc=exc))
        finally:
            self.fractions.pop(score_id, None)
            shutil.rmtree(work, ignore_errors=True)
            on_change()

    def fail_interrupted(self):
        """Lectures sur l'appareil coupées par la fermeture de l'appli. Elles ne reprennent
        pas seules : si le téléphone a manqué de mémoire, l'appli se refermerait sans fin."""
        with self.db:
            self.db.execute(
                "UPDATE scores SET status = ?, job_id = NULL, progress = NULL, error = ? "
                "WHERE job_id = ? AND status = ?",
                (FAILED, tr("Lecture interrompue par la fermeture de l'appli. Réessayez en "
                            "gardant l'appli ouverte."), ON_PHONE, CONVERTING))

    def forget_server(self):
        """Le téléphone lit seul : abandonne ce qui attendait le serveur, et ses erreurs."""
        with self.db:
            self.db.execute(
                "UPDATE scores SET status = ?, job_id = NULL, progress = NULL, error = ? "
                "WHERE status IN (?, ?, ?) OR (status = ? AND (error LIKE '%serveur%' "
                "OR error LIKE '%server%' OR error LIKE '%servidor%'))",
                (FAILED, tr("Pas encore lue. Touchez-la, puis « Réessayer », pour la lire sur le "
                            "téléphone."), UPLOADING, QUEUED, CONVERTING, FAILED))
            self.db.execute(
                "UPDATE scores SET audio_status = NULL, audio_job = NULL, audio_error = NULL, "
                "audio_tempo = NULL WHERE audio_status IN (?, ?)", (AUDIO_PENDING, FAILED))

    def _fetch(self, score_id: int, title: str, job_id: str, status: dict, client: OmrClient):
        movements = status.get("movements") or []
        if not movements:
            raise OmrError(tr("Aucune partition reconnue dans ce PDF"))
        targets = [score_id]
        title = (self.get(score_id) or {}).get("title") or title  # renommée entre-temps ?
        for k in range(2, len(movements) + 1):  # mouvements suivants : partitions séparées
            targets.append(self._insert(f"{title} ({k})", CONVERTING))
        for target, movement in zip(targets, movements):
            folder = self.folder(target)
            dest = os.path.join(folder, "score.mxl")
            client.download(job_id, movement["mxl"], dest)
            score = musicxml.load(dest)
            extras = self._fetch_extras(client, job_id, movement, target)
            self.update(target, status=READY, score_file="score.mxl",
                        **_facts(score), error=None, progress=None, **extras)
        client.delete(job_id)

    def _fetch_extras(self, client: OmrClient, job_id: str, movement: dict, score_id: int) -> dict:
        """Fichier MuseScore et audio, facultatifs : un échec n'annule pas la partition."""
        out = {}
        if movement.get("mscz"):
            try:
                client.download(job_id, movement["mscz"],
                                os.path.join(self.folder(score_id), "score.mscz"))
                out["has_mscz"] = 1
            except OmrError:
                pass
        if movement.get("ogg") and movement.get("mpos"):
            ogg, mpos = self._audio_target(score_id, movement.get("tempo"))
            try:
                client.download(job_id, movement["mpos"], mpos)
                client.download(job_id, movement["ogg"], ogg)
                out.update(has_audio=1, audio_status=READY, audio_error=None, audio_tempo=None)
                self._prune_audio(score_id, keep=ogg)
            except OmrError:
                pass
        return out

    def render_audio(self, score_id: int, client: OmrClient,
                     on_change: Callable[[], None] = lambda: None,
                     sleep: Callable[[float], None] = time.sleep,
                     should_stop: Callable[[], bool] = lambda: False,
                     tempo: Optional[int] = None):
        """Fait rendre l'audio MuseScore d'une partition, au ``tempo`` voulu
        (noires/minute au début ; None : celui de la partition)."""
        row = self.get(score_id)
        if row is None:
            return
        version = self.version(score_id)
        try:
            job_id = row.get("audio_job")
            if not job_id:
                tempo = tempo or row.get("audio_tempo")
                self.update(score_id, audio_status=AUDIO_PENDING, audio_error=None,
                            audio_tempo=tempo)
                on_change()
                path = self.score_path(row)
                mime = ("application/vnd.recordare.musicxml" if path.endswith(".mxl")
                        else "application/vnd.recordare.musicxml+xml")
                job_id = client.submit(path, filename=os.path.basename(path), content_type=mime,
                                       fields={"tempo": tempo} if tempo else None)
                self.update(score_id, audio_job=job_id)
            status = self._wait(client, job_id, lambda _s: None, sleep, should_stop)
            if status is None:
                return
            movement = dict((status.get("movements") or [{}])[0])
            movement.setdefault("tempo", self.get(score_id).get("audio_tempo"))
            extras = self._fetch_extras(client, job_id, movement, score_id)
            if self.get(score_id) is not None and self.version(score_id) != version:
                # Corrigée pendant le rendu : ce son est périmé, on recommence.
                self._drop_renders(score_id)
                self.update(score_id, audio_job=None, has_audio=0, has_mscz=0)
                client.delete(job_id)
                self.render_audio(score_id, client, on_change, sleep, should_stop, tempo)
                return
            if "has_audio" not in extras:
                raise OmrError(tr("Le serveur n'a pas pu produire l'audio"))
            self.update(score_id, audio_job=None, **extras)
            client.delete(job_id)
        except (OmrError, OSError) as exc:
            if self.get(score_id) is not None:
                self.update(score_id, audio_status=FAILED, audio_error=str(exc), audio_job=None,
                            audio_tempo=None)
        on_change()


def import_kind(paths: list[str]) -> str:
    """Nature des fichiers choisis, d'après leur contenu : ``PDF``, ``PHOTOS`` ou ``SCORE``
    (MusicXML, vérifié à l'import). Lève ``OmrError`` s'ils ne vont pas ensemble."""
    kinds = set()
    for path in paths:
        with open(path, "rb") as f:
            head = f.read(12)
        if head.startswith(b"%PDF-"):
            kinds.add(PDF)
        elif any(head.startswith(magic) for magic, _ext in PHOTO_TYPES):
            kinds.add(PHOTOS)
        elif head[4:8] == b"ftyp" or head[8:12] == b"WEBP" or head.startswith((b"GIF8", b"BM")):
            raise OmrError(tr("Format de photo non pris en charge (JPEG ou PNG seulement)"))
        else:
            kinds.add(SCORE)
    if len(paths) > 1 and kinds != {PHOTOS}:
        raise OmrError(tr("Choisissez un seul PDF ou MusicXML à la fois. "
                          "Seules les photos s'importent à plusieurs, une par page."))
    return kinds.pop()


def _stem(path: str) -> str:
    return os.path.splitext(os.path.basename(path))[0] or tr("Partition")
