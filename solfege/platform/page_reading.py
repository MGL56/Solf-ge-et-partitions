"""Lecture des photos sur l'appareil (voir ``core.page_reader``) : ce qui dépend du système.

Sur Android, il faut un APK qui contient numpy, OpenCV et ``OnnxSession`` : avec un APK plus
ancien et le code récent du mode test, ``available`` est faux et le serveur reste utilisé.
"""
from __future__ import annotations

import os
from importlib.util import find_spec
from typing import Optional

from kivy.logger import Logger
from kivy.utils import platform

from ..core.i18n import tr
from ..core.page_reader import MAX_PAGES, Models, PageReader, ReaderError

IS_ANDROID = platform == "android"
PDF_WIDTH = 2000  # pixels : 240 points par pouce pour une page A4
_FLAG_KEEP_SCREEN_ON = 0x80

_available: Optional[bool] = None
_reader: Optional[PageReader] = None
_pdf_pages = None  # classe Java


def available() -> bool:
    """Vrai si cet appareil peut lire des photos. À appeler sur le fil principal."""
    global _available
    if _available is None:
        _available = _prepare()
    return _available


def _prepare() -> bool:
    global _pdf_pages
    try:
        if not (find_spec("numpy") and find_spec("cv2")):
            return False
        if not IS_ANDROID:
            return find_spec("onnxruntime") is not None
        from jnius import autoclass  # type: ignore

        from . import onnx_android

        onnx_android.prepare()
        onnx_android.install()
        _pdf_pages = autoclass("org.solfege.pianonotes.PdfPages")
        return True
    except Exception as exc:  # JavaException comprise : APK sans le lecteur
        Logger.info(f"Lecteur: indisponible ({exc})")
        return False


def reader(data_dir: str) -> PageReader:
    global _reader
    if _reader is None:
        _reader = PageReader(Models(os.path.join(data_dir, "reader")))
    return _reader


def pdf_pages(pdf: str, folder: str) -> list[str]:
    """Pages du PDF en images, dans ``folder``."""
    if _pdf_pages is None:
        raise ReaderError(tr("Les PDF ne se lisent sans serveur que sur Android."))
    try:
        count = _pdf_pages.render(pdf, folder, PDF_WIDTH, MAX_PAGES)
    except Exception as exc:  # PDF abîmé ou protégé par un mot de passe
        raise ReaderError(tr("Ce PDF ne s'ouvre pas : il est abîmé ou protégé.")) from exc
    if count > MAX_PAGES:
        raise ReaderError(tr("Ce PDF a {count} pages : {max} au plus par partition.", count=count, max=MAX_PAGES))
    return [os.path.join(folder, name) for name in sorted(os.listdir(folder))]


def release_thread():
    """À la fin d'un fil qui a lu une page : Java exige qu'il se détache."""
    if IS_ANDROID:
        import jnius  # type: ignore

        jnius.detach()


def keep_screen_on(on: bool):
    """Écran allumé pendant une lecture : en veille, Android la ralentit ou l'arrête."""
    if not IS_ANDROID:
        return
    try:
        from android.runnable import run_on_ui_thread  # type: ignore
        from jnius import autoclass  # type: ignore

        window = autoclass("org.kivy.android.PythonActivity").mActivity.getWindow()

        @run_on_ui_thread
        def apply():
            if on:
                window.addFlags(_FLAG_KEEP_SCREEN_ON)
            else:
                window.clearFlags(_FLAG_KEEP_SCREEN_ON)

        apply()
    except Exception as exc:  # pragma: no cover - dépend de l'appareil
        Logger.warning(f"Lecteur: écran non maintenu allumé ({exc})")
