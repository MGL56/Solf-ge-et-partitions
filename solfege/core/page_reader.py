"""Lecture des notes d'une photo sur l'appareil, sans serveur, avec homr.

homr (https://github.com/liebharc/homr, AGPL-3.0 avec une permission pour les applis) est
copié sans changement dans ``solfege/vendor/homr``. Ses modèles (CC BY-SA 4.0), environ
175 Mo, sont téléchargés une fois, au premier scan. Sur Android, numpy et OpenCV sont dans
l'APK, et ``platform.onnx_android`` tient lieu d'``onnxruntime``.
"""
from __future__ import annotations

import hashlib
import logging
import os
import shutil
import sys
import threading
import types
import xml.etree.ElementTree as ET
import zipfile
from typing import Callable, NamedTuple, Optional
from urllib import error, request

from . import hairpins
from .i18n import tr
from .omr_client import _ssl_context

log = logging.getLogger(__name__)
VENDOR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "vendor")
URL = "https://github.com/liebharc/homr/releases/download/onnx_checkpoints/"
READ_SIZE = 256 * 1024
MAX_PAGES = 20  # comme le serveur


class ReaderError(Exception):
    """Message lisible par l'utilisateur."""


class Stopped(Exception):
    """Lecture abandonnée (partition supprimée, appli fermée)."""


class Model(NamedTuple):
    name: str
    size: int  # du .zip publié par homr, pour l'avancement
    sha256: str  # du fichier .onnx qu'il contient

    @property
    def file(self) -> str:
        return self.name + ".onnx"

    @property
    def archive(self) -> str:
        return self.name + ".zip"


MODELS = (
    Model("segnet_308-3296ccd40960f90ca6ab9c035cca945675d30a0f",
          53214519,
          "6ed36640db4ef5d223098b6d5efe4eda97c66b24a2c72faab8a018c749003a8d"),
    Model("encoder_pytorch_model_617-b37c78a93962ecd3b4d64c17c1e4e9452e695497",
          48274504,
          "5d3e126bf82659119f043d02e175049fb6caee258d10722655baa2e5dbbc0101"),
    Model("decoder_pytorch_model_617-b37c78a93962ecd3b4d64c17c1e4e9452e695497",
          38458614,
          "a9ec701ded132e720807b1d0910bc6ee0677cba1c2807a4d4c82cdf5ba48c691"),
    Model("numbers_v1",
          13227995,
          "9631b7de3c1300f1388d1580d1ed455a9bf19bf4c65be68c16da93ee5b4f8f48"),
    Model("staff_relations_pdmx2-cc40992a36690003f7ed2bebe197016f19242fa6",
          1454422,
          "893336b40287303b335b3c9ff9c678316e6f00d95e87973fe12cd0e4d0b2a582"),
    Model("staff_pieces_h1-165e413e0edb2d8d2486e2bface8f345e6641ec9",
          1272760,
          "24c77f647cb0f8f01480089c2f43648c7aead76e75d0ab26667445f3e2fd3f65"),
)
DOWNLOAD_MB = round(sum(m.size for m in MODELS) / 1e6)


# ----------------------------------------------------------------- modèles
class Models:
    """Modèles de homr, dans ``folder``."""

    def __init__(self, folder: str):
        self.folder = folder

    def path(self, model: Model) -> str:
        return os.path.join(self.folder, model.file)

    def missing(self) -> list[Model]:
        return [m for m in MODELS if not os.path.exists(self.path(m))]

    def ready(self) -> bool:
        return not self.missing()

    def download(self, on_progress: Callable[[float], None] = lambda _f: None,
                 should_stop: Callable[[], bool] = lambda: False):
        """Télécharge ce qui manque. Interrompu, il reprend où il en était."""
        os.makedirs(self.folder, exist_ok=True)
        total = sum(m.size for m in MODELS)
        missing = self.missing()
        done = total - sum(m.size for m in missing)
        for model in missing:
            archive = os.path.join(self.folder, model.archive + ".part")
            self._fetch(model, archive, lambda n: on_progress((done + n) / total), should_stop)
            self._unpack(model, archive)
            done += model.size
        on_progress(1.0)

    def _fetch(self, model: Model, archive: str, on_bytes, should_stop):
        have = os.path.getsize(archive) if os.path.exists(archive) else 0
        if have >= model.size:
            return
        req = request.Request(URL + model.archive, headers={"User-Agent": "lecture-de-notes"})
        if have:
            req.add_header("Range", f"bytes={have}-")
        try:
            with request.urlopen(req, timeout=30, context=_ssl_context()) as resp:
                if have and resp.status != 206:  # reprise refusée : on repart de zéro
                    have = 0
                with open(archive, "ab" if have else "wb") as out:
                    while chunk := resp.read(READ_SIZE):
                        if should_stop():
                            raise Stopped
                        out.write(chunk)
                        have += len(chunk)
                        on_bytes(have)
            if have < model.size:
                raise OSError(tr("connexion coupée"))
        except error.HTTPError as exc:
            if exc.code == 416:
                os.remove(archive)
            raise ReaderError(tr("Téléchargement du lecteur refusé ({code}). Réessayez plus "
                                 "tard.", code=exc.code)) from exc
        except OSError as exc:
            reason = getattr(exc, "reason", exc)
            raise ReaderError(tr("Téléchargement du lecteur interrompu : vérifiez la connexion et la "
                                 "place libre, puis réessayez, il reprendra ({reason}).", reason=reason)) from exc

    def _unpack(self, model: Model, archive: str):
        target = self.path(model)
        tmp = target + ".tmp"
        digest = hashlib.sha256()
        try:
            with zipfile.ZipFile(archive) as z, z.open(model.file) as src, open(tmp, "wb") as out:
                while chunk := src.read(READ_SIZE):
                    digest.update(chunk)
                    out.write(chunk)
        except (zipfile.BadZipFile, KeyError) as exc:
            os.remove(archive)
            raise ReaderError(tr("Téléchargement du lecteur abîmé : réessayez.")) from exc
        except OSError as exc:
            raise ReaderError(tr("Place insuffisante sur le téléphone ({exc}).", exc=exc)) from exc
        if digest.hexdigest() != model.sha256:
            os.remove(archive)
            os.remove(tmp)
            raise ReaderError(tr("Téléchargement du lecteur abîmé : réessayez."))
        os.replace(tmp, target)
        os.remove(archive)


# ------------------------------------------------------------------- homr
def _pillow():
    """Le peu de Pillow dont homr se sert : agrandir ou réduire une page."""
    import cv2

    class Image:
        def __init__(self, array):
            self.array = array
            self.size = array.shape[1], array.shape[0]

        def resize(self, size):
            smaller = size[0] < self.size[0]
            return cv2.resize(self.array, size,
                              interpolation=cv2.INTER_AREA if smaller else cv2.INTER_CUBIC)

    module = types.ModuleType("PIL.Image")
    module.Image = Image
    module.fromarray = Image
    package = types.ModuleType("PIL")
    package.Image = module
    return {"PIL": package, "PIL.Image": module}


def _runtime(folder: str, check: Callable[[], None]):
    """``onnxruntime`` tel que homr le voit : modèles pris dans ``folder``, et arrêt possible
    avant chaque calcul (``check`` lève alors une exception)."""
    import onnxruntime as ort

    class Session(ort.InferenceSession):
        def __init__(self, path, *args, **kwargs):
            kwargs.setdefault("providers", ["CPUExecutionProvider"])
            super().__init__(os.path.join(folder, os.path.basename(path)), *args, **kwargs)

        def run(self, *args, **kwargs):
            check()
            return super().run(*args, **kwargs)

        def run_with_iobinding(self, *args, **kwargs):
            check()
            return super().run_with_iobinding(*args, **kwargs)

    module = types.ModuleType("onnxruntime")
    module.InferenceSession = Session
    module.OrtValue = ort.OrtValue
    module.get_available_providers = lambda: ["CPUExecutionProvider"]
    return module


class PageReader:
    """homr, prêt à lire. Un seul par appli : ses modules gardent leur état."""

    def __init__(self, models: Models):
        self.models = models
        self._should_stop: Callable[[], bool] = lambda: False
        self._homr = None
        self._lock = threading.Lock()

    def _check(self):
        if self._should_stop():
            raise Stopped

    def _load(self):
        """Importe homr. Ses fonctions inutiles ici (titre, PDF, téléchargement) demandent
        des modules absents de l'APK : des coquilles vides suffisent à l'importer."""
        if self._homr is not None:
            return self._homr
        import functools
        import typing

        fakes = _pillow()
        fakes["onnxruntime"] = _runtime(self.models.folder, self._check)
        for name, content in {
            "rapidocr": {"RapidOCR": object}, "rapidocr.utils": {},
            "rapidocr.utils.output": {"RapidOCROutput": object},
            "pypdfium2": {}, "requests": {}, "typing_extensions": {"Self": typing.Self},
            # Types cités dans les annotations : l'OpenCV de l'APK n'a que le module cv2.
            "cv2.typing": dict.fromkeys(("MatLike", "Rect", "RotatedRect"), typing.Any),
            # Cache de homr, jamais activé ici : l'APK est compilé sans lzma.
            "lzma": {"LZMAError": OSError},
        }.items():
            fakes[name] = types.ModuleType(name)
            fakes[name].__dict__.update(content)
        before = {name: sys.modules.get(name) for name in fakes}
        sys.modules.update(fakes)
        sys.path.insert(0, VENDOR)
        try:
            import homr.simple_logging
            homr.simple_logging.eprint = lambda *_args, **_kw: None  # très bavard
            import homr.main
            from homr import number_recognition, staff_relations  # noqa: F401
        finally:
            sys.path.remove(VENDOR)
            for name, module in before.items():
                if module is None:
                    del sys.modules[name]
                else:
                    sys.modules[name] = module
        # Une zone à la fois : huit demandent plus d'1 Go de mémoire.
        homr.main.extract = functools.partial(homr.main.extract, batch_size=1)
        number_recognition.model_path = os.path.join(
            self.models.folder, os.path.basename(number_recognition.model_path))
        # number_recognition et staff_relations importent onnxruntime au premier usage.
        self._runtime = fakes["onnxruntime"]
        self._homr = homr.main
        return self._homr

    def _free(self, everything: bool):
        """Libère la mémoire des modèles qui ne servent plus."""
        import gc

        from homr import number_recognition, staff_parsing_tromr, staff_relations
        from homr.segmentation import inference_segnet

        inference_segnet._segnet_inference = None
        staff_relations._models.clear()
        if everything:
            staff_parsing_tromr.inference = None
            number_recognition._reader = None
        gc.collect()

    def read(self, pages: list[str], target: str,
             on_step: Callable[[str, Optional[float]], None] = lambda _t, _f: None,
             should_stop: Callable[[], bool] = lambda: False):
        """Lit les photos ``pages`` (une par page, dans l'ordre) et écrit la partition dans
        ``target`` (MusicXML). Les fichiers intermédiaires vont dans le dossier de ``target``.

        ``on_step(texte, avancement)`` : l'avancement (0 → 1) est None s'il n'est pas connu.
        La première fois, les modèles sont d'abord téléchargés. Lève ``Stopped`` si
        ``should_stop`` devient vrai."""
        if self._lock.locked():
            on_step(tr("En attente de la lecture précédente…"), None)
        with self._lock:
            if not self.models.ready():
                self.models.download(
                    lambda part: on_step(tr("Téléchargement du lecteur de notes…"), part), should_stop)
            self._should_stop = should_stop
            homr = self._load()
            previous = sys.modules.get("onnxruntime")
            sys.modules["onnxruntime"] = self._runtime
            try:
                self._read(homr, pages, target, on_step)
            finally:
                if previous is None:
                    del sys.modules["onnxruntime"]
                else:
                    sys.modules["onnxruntime"] = previous
                self._should_stop = lambda: False
                self._free(everything=True)

    def _read(self, homr, pages, target, on_step):
        from homr import staff_parsing
        from homr.main import NoStaffDetectedError
        from homr.music_xml_generator import XmlGeneratorArguments, last_time_signatures
        from homr.relieur import process_concat

        config = homr.ProcessingConfig(False, False, False, False, -1, False, False, False, False)
        parse_staffs, parse_staff = staff_parsing.parse_staffs, staff_parsing.parse_staff_image
        written, times = [], None

        for number, page in enumerate(pages):
            name = tr("page {page} sur {pages}", page=number + 1, pages=len(pages)) if len(pages) > 1 else ""
            on_step(tr("Analyse de la {page}…", page=name) if name else tr("Analyse de la page…"),
                    number / len(pages) if len(pages) > 1 else None)
            staffs = {"done": 0, "total": 1}
            marks = []  # soufflets de la page, que homr ne lit pas

            def counting_staffs(debug, multi_staffs, image, *args, **kwargs):
                self._free(everything=False)
                staffs["total"] = sum(len(m.staffs) for m in multi_staffs)
                try:
                    marks.append(hairpins.Page(image, multi_staffs, kwargs["page_to_input_image"]))
                except Exception:  # un soufflet mal lu ne doit pas faire perdre les notes
                    log.exception("Soufflets de la page %d", number + 1)
                return parse_staffs(debug, multi_staffs, image, *args, **kwargs)

            def counting_staff(*args, **kwargs):
                part = staffs["done"] / max(1, staffs["total"])
                on_step(tr("Lecture des notes, {page}…", page=name) if name else tr("Lecture des notes…"),
                        (number + 0.3 + 0.7 * part) / len(pages))
                staffs["done"] += 1
                return parse_staff(*args, **kwargs)

            work = os.path.join(os.path.dirname(target), f"page{number + 1:02d}")
            source = work + os.path.splitext(page)[1]
            shutil.copyfile(page, source)
            homr.parse_staffs, staff_parsing.parse_staff_image = counting_staffs, counting_staff
            try:
                written.append(homr.process_image(source, config,
                                                  XmlGeneratorArguments(None, None, None), times))
                times = last_time_signatures(ET.parse(written[-1]).getroot())
                try:
                    for page_marks in marks:
                        page_marks.write(written[-1])
                except Exception:
                    log.exception("Soufflets de la page %d", number + 1)
            except NoStaffDetectedError:
                continue  # page de texte ou page blanche
            finally:
                homr.parse_staffs, staff_parsing.parse_staff_image = parse_staffs, parse_staff
                for path in (source, work + "_teaser.png"):
                    if os.path.exists(path):
                        os.remove(path)
        if not written:
            raise ReaderError(tr("Aucune partition reconnue. Cadrez toute la page, bien à plat et "
                                 "bien éclairée ; les partitions manuscrites ne sont pas lues."))
        if len(written) == 1:
            os.replace(written[0], target)
            return
        merged, _, _ = process_concat(written)
        ET.ElementTree(merged).write(target, encoding="UTF-8", xml_declaration=True)
        for path in written:
            os.remove(path)
