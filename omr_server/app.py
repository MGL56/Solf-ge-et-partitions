"""Serveur de reconnaissance de partitions (OMR) : PDF ou photos → MusicXML + MuseScore.

Une file de travaux traitée par Audiveris (reconnaissance) puis MuseScore 3
(``.mscz``, audio ``.ogg`` et instants de début des mesures ``.mpos``). Des
photos (JPEG/PNG, une par page) sont d'abord redressées et assemblées en PDF
(voir ``photo.py``). Un MusicXML peut aussi être envoyé directement : seule
l'étape MuseScore a lieu. Les travaux sont gardés sur disque (``OMR_DATA``)
et survivent à un redémarrage ; ils sont effacés après ``OMR_KEEP_HOURS``.

Toutes les routes ``/v1`` exigent l'en-tête ``Authorization: Bearer <OMR_TOKEN>``.
"""
from __future__ import annotations

import hmac
import json
import logging
import os
import queue
import re
import shutil
import subprocess
import threading
import time
import uuid
import xml.etree.ElementTree as ET
import zipfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Callable, Optional

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse

log = logging.getLogger("omr")

DATA = Path(os.environ.get("OMR_DATA", "/data"))
TOKEN = os.environ.get("OMR_TOKEN", "")
MAX_UPLOAD = int(os.environ.get("OMR_MAX_UPLOAD_MB", "100")) * 1024 * 1024
TIMEOUT = int(os.environ.get("OMR_TIMEOUT_S", "1200"))
KEEP_HOURS = float(os.environ.get("OMR_KEEP_HOURS", "48"))
AUDIVERIS = os.environ.get("AUDIVERIS_BIN", "/opt/audiveris/bin/Audiveris")
MSCORE = os.environ.get("MSCORE_BIN", "mscore3")
JOB_ID = re.compile(r"^[0-9a-f]{32}$")
FILE_NAME = re.compile(r"^(\d{1,3})\.(mxl|musicxml|mscz|ogg|mpos)$")
MEDIA_TYPES = {
    "mxl": "application/vnd.recordare.musicxml",
    "musicxml": "application/vnd.recordare.musicxml+xml",
    "mscz": "application/x-musescore",
    "ogg": "audio/ogg",
    "mpos": "application/xml",
}
LOADED_PAGE = re.compile(r"Loaded image #(\d+)")
MIN_TOKEN_LENGTH = 24
# Tempo (noires/minute) des partitions qui n'en indiquent pas. MuseScore prendrait
# 120 ; l'application utilise 90 : on aligne les deux.
DEFAULT_TEMPO = float(os.environ.get("OMR_DEFAULT_TEMPO", "90"))
MAX_PHOTOS = 20
PHOTO_TYPES = ((b"\xff\xd8\xff", ".jpg"), (b"\x89PNG\r\n\x1a\n", ".png"))
TEMPO_RANGE = (20.0, 300.0)


class ConversionError(Exception):
    """Message destiné à l'utilisateur de l'application."""


# --------------------------------------------------------------- travaux
def _job_dir(job_id: str) -> Path:
    return DATA / "jobs" / job_id


def _read_status(job_id: str) -> Optional[dict]:
    try:
        return json.loads((_job_dir(job_id) / "status.json").read_text())
    except (OSError, ValueError):
        return None


def _write_status(job_id: str, **fields) -> dict:
    status = _read_status(job_id) or {}
    status.update(fields, updated_at=time.time())
    path = _job_dir(job_id) / "status.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(status))
    tmp.replace(path)
    return status


def _run(cmd: list[str], log_path: Path, timeout: int, env: Optional[dict] = None):
    with open(log_path, "ab") as log_file:
        log_file.write(("$ " + " ".join(cmd) + "\n").encode())
        log_file.flush()
        try:
            return subprocess.run(cmd, stdout=log_file, stderr=subprocess.STDOUT,
                                  timeout=timeout, env={**os.environ, **(env or {})},
                                  check=False).returncode
        except subprocess.TimeoutExpired as exc:
            raise ConversionError("La reconnaissance a pris trop de temps") from exc


def _movement_number(path: Path) -> int:
    match = re.search(r"\.mvt(\d+)\.mxl$", path.name)
    return int(match.group(1)) if match else 0


def _photos(job: Path) -> list[Path]:
    return sorted(p for p in job.glob("photo*.*") if p.suffix in (".jpg", ".png"))


def _set_step(job: Path, step: str):
    """Étape en cours, affichée par l'application : prepare, recognize ou render."""
    _write_status(job.name, step=step)


def _current_page(job: Path) -> Optional[int]:
    """Page qu'Audiveris est en train de lire, d'après son journal."""
    try:
        found = LOADED_PAGE.findall((job / "log.txt").read_text(errors="replace"))
    except OSError:
        return None
    return int(found[-1]) if found else None


def _shrink_pdf(job: Path) -> Path:
    """PDF à donner à Audiveris : réduit si ses portées sont grandes (plus rapide).
    En cas de problème, le PDF d'origine est utilisé tel quel."""
    source, target, work = job / "input.pdf", job / "reduced.pdf", job / "pages"
    work.mkdir(exist_ok=True)
    try:
        import photo
        return target if photo.shrink_pdf(source, target, work) else source
    except Exception:  # PDF protégé, inhabituel… : Audiveris saura peut-être le lire
        log.exception("Réduction du PDF de %s impossible", job.name)
        return source
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _page_count(pdf: Path) -> Optional[int]:
    try:
        import pypdfium2
        with pypdfium2.PdfDocument(pdf) as document:
            return len(document)
    except Exception:
        return None


def convert(job: Path) -> list[dict]:
    """Photos (préparées puis comme un PDF), PDF (Audiveris puis MuseScore) ou
    MusicXML (MuseScore seulement)."""
    photos = _photos(job)
    if photos:
        _set_step(job, "prepare")
        import photo  # OpenCV : chargé seulement quand il sert
        work = job / "pages"
        work.mkdir(exist_ok=True)
        try:
            photo.photos_to_pdf(photos, job / "input.pdf", work)
        except photo.PhotoError as exc:
            raise ConversionError(str(exc)) from exc
        except Exception as exc:  # image corrompue, format inattendu…
            log.exception("Préparation des photos de %s", job.name)
            raise ConversionError("Photos illisibles") from exc
        finally:
            shutil.rmtree(work, ignore_errors=True)
        return audiveris_convert(job, "ces photos")
    if (job / "input.pdf").exists():
        _set_step(job, "prepare")
        return audiveris_convert(job, pdf=_shrink_pdf(job))
    source = next((p for p in (job / "input.mxl", job / "input.musicxml") if p.exists()), None)
    if source is None:
        raise ConversionError("Fichier à convertir introuvable")
    target = job / f"1{source.suffix}"
    shutil.copyfile(source, target)
    _set_step(job, "render")
    return [musescore_outputs(job, 1, target, _job_tempo(job))]


# ----------------------------------------------------------------- tempo
def _read_musicxml(path: Path) -> ET.Element:
    data = path.read_bytes()
    if data[:2] == b"PK":
        with zipfile.ZipFile(path) as zf:
            name = None
            if "META-INF/container.xml" in zf.namelist():
                container = ET.fromstring(zf.read("META-INF/container.xml"))
                rootfile = container.find(".//{*}rootfile")
                if rootfile is None:
                    rootfile = container.find(".//rootfile")
                name = rootfile.get("full-path") if rootfile is not None else None
            if name is None:
                name = next(n for n in zf.namelist()
                            if n.endswith((".xml", ".musicxml")) and not n.startswith("META-INF"))
            data = zf.read(name)
    return ET.fromstring(data)


def _tempo_marks(root: ET.Element):
    """Indications de tempo dans l'ordre : (élément, attribut ou None, valeur)."""
    for measure in root.iter("measure"):
        for el in measure.iter():
            if el.tag == "sound" and el.get("tempo"):
                try:
                    yield el, "tempo", float(el.get("tempo"))
                except ValueError:
                    pass
            elif el.tag == "per-minute" and el.text:
                try:
                    yield el, None, float(el.text)
                except ValueError:
                    pass


def first_tempo(root: ET.Element) -> Optional[float]:
    part = root.find("part")
    if part is None:
        return None
    for el in part.iter():
        if el.tag == "sound" and el.get("tempo"):
            try:
                return float(el.get("tempo"))
            except ValueError:
                continue
    return None


def set_tempo(root: ET.Element, tempo: float) -> float:
    """Règle le tempo de départ ; les changements de tempo suivent en proportion."""
    first = first_tempo(root)
    if first:
        factor = tempo / first
        for el, attr, value in list(_tempo_marks(root)):
            new = round(value * factor, 2)
            if attr:
                el.set(attr, f"{new:g}")
            else:
                el.text = f"{round(new):d}"
        return tempo
    part = root.find("part")
    measure = part.find("measure") if part is not None else None
    if measure is None:
        return tempo
    direction = ET.Element("direction", placement="above")
    dtype = ET.SubElement(direction, "direction-type")
    metronome = ET.SubElement(dtype, "metronome")
    ET.SubElement(metronome, "beat-unit").text = "quarter"
    ET.SubElement(metronome, "per-minute").text = f"{round(tempo):d}"
    ET.SubElement(direction, "sound", tempo=f"{tempo:g}")
    index = next((i for i, child in enumerate(measure)
                  if child.tag in ("note", "backup", "forward", "direction")), len(measure))
    measure.insert(index, direction)
    return tempo


def musescore_outputs(job: Path, number: int, score: Path, tempo: Optional[float] = None) -> dict:
    """Fichier MuseScore, audio et positions des mesures d'un mouvement.

    ``tempo`` : tempo de départ voulu ; sinon celui de la partition, ou
    ``DEFAULT_TEMPO`` si elle n'en indique pas.
    """
    movement = {"index": number, "mxl": score.name, "mscz": None, "ogg": None, "mpos": None,
                "tempo": None}
    source = score
    try:
        root = _read_musicxml(score)
        if tempo is None:
            tempo = first_tempo(root) or DEFAULT_TEMPO
        movement["tempo"] = set_tempo(root, tempo)
        source = job / f"{number}.render.musicxml"
        ET.ElementTree(root).write(source, encoding="UTF-8", xml_declaration=True)
    except (ET.ParseError, OSError, zipfile.BadZipFile, StopIteration):
        source = score  # partition rendue telle quelle (tempo de MuseScore)
    for ext, timeout in (("mscz", 180), ("ogg", 600), ("mpos", 180)):
        out = job / f"{number}.{ext}"
        try:
            _run([MSCORE, "-o", str(out), str(source)], job / "log.txt", timeout,
                 env={"QT_QPA_PLATFORM": "offscreen"})
        except ConversionError:
            continue
        if out.exists() and out.stat().st_size > 0:
            movement[ext] = out.name
    if source != score:
        source.unlink(missing_ok=True)
    return movement


def _job_tempo(job: Path) -> Optional[float]:
    status = _read_status(job.name) or {}
    return status.get("tempo")


def audiveris_convert(job: Path, source: str = "ce PDF", pdf: Optional[Path] = None) -> list[dict]:
    """Reconnaît ``pdf`` (``job/input.pdf`` par défaut) ; renvoie les mouvements produits."""
    pdf = pdf or job / "input.pdf"
    _write_status(job.name, step="recognize", pages=_page_count(pdf))
    out = job / "audiveris"
    out.mkdir(exist_ok=True)
    code = _run([AUDIVERIS, "-batch", "-transcribe", "-export", "-output", str(out),
                 "--", str(pdf)], job / "log.txt", TIMEOUT)
    produced = sorted(out.rglob("*.mxl"), key=_movement_number)
    if not produced:
        if code != 0:
            raise ConversionError(f"Audiveris n'a pas pu lire {source}")
        raise ConversionError(f"Aucune partition reconnue dans {source}")
    _set_step(job, "render")
    movements = []
    for number, mxl in enumerate(produced, start=1):
        target = job / f"{number}.mxl"
        shutil.copyfile(mxl, target)
        movements.append(musescore_outputs(job, number, target, _job_tempo(job)))
    shutil.rmtree(out, ignore_errors=True)
    return movements


class Worker:
    """File de travaux traitée un par un (Audiveris consomme beaucoup de mémoire)."""

    def __init__(self, convert: Callable[[Path], list[dict]]):
        self.convert = convert
        self.queue: "queue.Queue[str]" = queue.Queue()
        self._thread: Optional[threading.Thread] = None

    def start(self):
        (DATA / "jobs").mkdir(parents=True, exist_ok=True)
        for job in sorted((DATA / "jobs").iterdir(), key=lambda p: p.stat().st_mtime):
            status = _read_status(job.name)
            if status and status.get("status") in ("queued", "running"):
                _write_status(job.name, status="queued")
                self.queue.put(job.name)
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        threading.Thread(target=self._cleanup_loop, daemon=True).start()

    def submit(self, job_id: str):
        self.queue.put(job_id)

    def position(self, job_id: str) -> int:
        with self.queue.mutex:
            items = list(self.queue.queue)
        return items.index(job_id) + 1 if job_id in items else 0

    def _loop(self):
        while True:
            job_id = self.queue.get()
            self.process(job_id)

    def process(self, job_id: str):
        job = _job_dir(job_id)
        if not job.exists():
            return
        _write_status(job_id, status="running", started_at=time.time(), step=None)
        try:
            movements = self.convert(job)
            _write_status(job_id, status="done", movements=movements)
        except ConversionError as exc:
            _write_status(job_id, status="failed", error=str(exc))
        except Exception:  # pragma: no cover - erreur inattendue
            log.exception("Travail %s en échec", job_id)
            _write_status(job_id, status="failed", error="Erreur interne du serveur")

    def _cleanup_loop(self):
        while True:
            cleanup()
            time.sleep(3600)


def cleanup(now: Optional[float] = None):
    now = now or time.time()
    jobs = DATA / "jobs"
    if not jobs.exists():
        return
    for job in jobs.iterdir():
        status = _read_status(job.name) or {}
        if status.get("status") in ("queued", "running"):
            continue
        if now - job.stat().st_mtime > KEEP_HOURS * 3600:
            shutil.rmtree(job, ignore_errors=True)


# ------------------------------------------------------------------- API
def create_app(convert: Callable[[Path], list[dict]] = convert,
               start_worker: bool = True) -> FastAPI:
    if len(TOKEN) < MIN_TOKEN_LENGTH:
        raise RuntimeError(f"OMR_TOKEN doit faire au moins {MIN_TOKEN_LENGTH} caractères")
    worker = Worker(convert)

    @asynccontextmanager
    async def lifespan(_app):
        if start_worker:
            worker.start()
        else:
            (DATA / "jobs").mkdir(parents=True, exist_ok=True)
        yield

    app = FastAPI(title="Lecture de notes — OMR", docs_url=None, redoc_url=None,
                  lifespan=lifespan)
    app.state.worker = worker

    def authorized(authorization: str = Header(default="")):
        scheme, _, given = authorization.partition(" ")
        if scheme.lower() != "bearer" or not hmac.compare_digest(given.encode(), TOKEN.encode()):
            raise HTTPException(401, "Jeton d'accès invalide")

    def job_status(job_id: str) -> dict:
        if not JOB_ID.match(job_id):
            raise HTTPException(404, "Travail inconnu")
        status = _read_status(job_id)
        if status is None:
            raise HTTPException(404, "Travail inconnu")
        return status

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.get("/v1/ping", dependencies=[Depends(authorized)])
    def ping():
        return {"ok": True, "queue": worker.queue.qsize()}

    @app.post("/v1/jobs", status_code=202, dependencies=[Depends(authorized)])
    async def create_job(file: list[UploadFile] = File(...),
                         tempo: Optional[float] = Form(None)):
        """Un PDF, un MusicXML, ou des photos (JPEG/PNG, une par page, dans l'ordre)."""
        if tempo is not None and not TEMPO_RANGE[0] <= tempo <= TEMPO_RANGE[1]:
            raise HTTPException(422, f"Tempo hors limites ({TEMPO_RANGE[0]:g}–{TEMPO_RANGE[1]:g})")
        if len(file) > MAX_PHOTOS:
            raise HTTPException(413, f"Trop de fichiers (max {MAX_PHOTOS} photos)")
        job_id = uuid.uuid4().hex
        job = _job_dir(job_id)
        job.mkdir(parents=True)
        size = 0
        try:
            kinds = []
            for number, upload_file in enumerate(file, start=1):
                upload = job / f"upload{number}"
                with open(upload, "wb") as out:
                    while chunk := await upload_file.read(1024 * 1024):
                        size += len(chunk)
                        if size > MAX_UPLOAD:
                            raise HTTPException(
                                413, f"Fichiers trop lourds (max {MAX_UPLOAD // 2**20} Mo)")
                        out.write(chunk)
                with open(upload, "rb") as f:
                    head = f.read(512)
                photo_ext = next((ext for magic, ext in PHOTO_TYPES if head.startswith(magic)), None)
                if photo_ext:
                    upload.rename(job / f"photo{number:02d}{photo_ext}")
                    kinds.append("photo")
                elif head.startswith(b"%PDF-"):
                    upload.rename(job / "input.pdf")
                    kinds.append("pdf")
                elif head.startswith(b"PK"):
                    upload.rename(job / "input.mxl")
                    kinds.append("musicxml")
                elif b"<score-partwise" in head or head.lstrip().startswith(b"<?xml"):
                    upload.rename(job / "input.musicxml")
                    kinds.append("musicxml")
                else:
                    raise HTTPException(415, "Ce fichier n'est ni un PDF, ni une photo (JPEG, "
                                             "PNG), ni une partition MusicXML")
            if len(kinds) > 1 and set(kinds) != {"photo"}:
                raise HTTPException(415, "Envoyez un seul PDF ou MusicXML, ou plusieurs photos")
        except HTTPException:
            shutil.rmtree(job, ignore_errors=True)
            raise
        default = "Photo de partition" if kinds[0] == "photo" else "partition"
        name = Path(file[0].filename or default).stem[:120] if kinds[0] != "photo" else default
        _write_status(job_id, id=job_id, status="queued", name=name, created_at=time.time(),
                      tempo=tempo, kind=kinds[0], pages=len(kinds))
        worker.submit(job_id)
        return {"id": job_id, "status": "queued"}

    @app.get("/v1/jobs/{job_id}", dependencies=[Depends(authorized)])
    def get_job(job_id: str):
        status = job_status(job_id)
        out = {k: status.get(k) for k in ("id", "status", "name", "error", "movements")}
        if status.get("status") == "queued":
            out["position"] = worker.position(job_id)
        elif status.get("status") == "running":
            out["step"] = status.get("step")
            if out["step"] == "recognize":
                out["pages"] = status.get("pages")
                out["page"] = _current_page(_job_dir(job_id))
        return out

    @app.get("/v1/jobs/{job_id}/files/{name}", dependencies=[Depends(authorized)])
    def get_file(job_id: str, name: str):
        job_status(job_id)
        if not FILE_NAME.match(name):
            raise HTTPException(404, "Fichier inconnu")
        path = _job_dir(job_id) / name
        if not path.is_file():
            raise HTTPException(404, "Fichier inconnu")
        return FileResponse(path, media_type=MEDIA_TYPES[name.rsplit(".", 1)[1]], filename=name)

    @app.delete("/v1/jobs/{job_id}", status_code=204, dependencies=[Depends(authorized)])
    def delete_job(job_id: str):
        status = job_status(job_id)
        if status.get("status") == "running":
            raise HTTPException(409, "Conversion en cours")
        shutil.rmtree(_job_dir(job_id), ignore_errors=True)

    return app


if not os.environ.get("OMR_TESTING"):
    app = create_app()  # uvicorn app:app
