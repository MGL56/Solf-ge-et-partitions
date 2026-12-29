"""Imprimer un document HTML.

Android : la fenêtre d'impression du système (imprimantes Wi-Fi, ou « Enregistrer en PDF »),
alimentée par une ``WebView`` jamais affichée. Tout passe par des classes d'Android : pas de
Java à compiler, donc pas de nouvel APK.
Ordinateur : le document s'ouvre dans le navigateur, qui propose de l'imprimer.
"""
from __future__ import annotations

import os
import tempfile
import threading
from typing import Callable, Optional

from kivy.clock import Clock
from kivy.logger import Logger
from kivy.utils import platform

from ..core.i18n import tr

IS_ANDROID = platform == "android"
LOAD_CHECK = 0.2  # s entre deux vérifications du chargement
LOAD_CHECKS = 150

_web_view = None  # doit survivre jusqu'à la fin de l'impression


def print_html(build: Callable[[], str], name: str, ready_title: str,
               callback: Callable[[Optional[str]], None]):
    """Imprime le document rendu par ``build``, appelé hors du fil principal.

    ``ready_title`` est le titre du document. ``callback(erreur)`` est appelé dans le fil
    principal quand la fenêtre d'impression s'ouvre (``None``) ou en cas d'échec.
    """
    def done(error=None):
        Clock.schedule_once(lambda *_: callback(error), 0)

    def work():
        try:
            html = build()
            if IS_ANDROID:
                Clock.schedule_once(lambda *_: _android_print(html, name, ready_title, done), 0)
            else:
                _desktop_print(html)
                done()
        except Exception as exc:
            Logger.exception("Impression: préparation impossible")
            done(tr("La partition n'a pas pu être préparée ({exc}).", exc=exc))

    threading.Thread(target=work, daemon=True).start()


def _android_print(html, name, ready_title, done):
    try:
        _open_print_window(html, name, ready_title, done)
    except Exception as exc:
        Logger.warning(f"Impression: indisponible ({exc})")
        done(tr("L'impression n'a pas pu démarrer sur cet appareil ({exc}).", exc=exc))


def _open_print_window(html, name, ready_title, done):
    from android.runnable import run_on_ui_thread  # type: ignore
    from jnius import autoclass, cast  # type: ignore

    # Classes chargées ici : le fil de l'interface d'Android ne ferait que les réutiliser.
    activity = autoclass("org.kivy.android.PythonActivity").mActivity
    WebView = autoclass("android.webkit.WebView")
    Builder = autoclass("android.print.PrintAttributes$Builder")
    MediaSize = autoclass("android.print.PrintAttributes$MediaSize")
    checks = {"left": LOAD_CHECKS, "over": False}

    def fail(exc):
        global _web_view
        _web_view = None
        checks["over"] = True
        Logger.warning(f"Impression: impossible ({exc})")
        done(tr("L'impression n'a pas pu démarrer sur cet appareil ({exc}).", exc=exc))

    @run_on_ui_thread
    def load():
        global _web_view
        try:
            _web_view = WebView(activity)
            _web_view.loadDataWithBaseURL(None, html, "text/html", "utf-8", None)
        except Exception as exc:
            fail(exc)

    @run_on_ui_thread
    def check():
        """Ouvre la fenêtre d'impression dès que la page est chargée."""
        if checks["over"] or _web_view is None:
            return
        try:
            if _web_view.getTitle() != ready_title or _web_view.getProgress() < 100:
                checks["left"] -= 1
                if checks["left"] <= 0:
                    fail(tr("la page ne se charge pas"))
                return
            checks["over"] = True
            service = activity.getSystemService("print")
            if service is None:
                fail(tr("aucun service d'impression"))
                return
            paper = Builder().setMediaSize(MediaSize.ISO_A4).build()
            cast("android.print.PrintManager", service).print(
                name, _web_view.createPrintDocumentAdapter(name), paper)
            done()
        except Exception as exc:
            fail(exc)

    def poll(_dt):
        if checks["over"]:
            return False
        check()
        return True

    load()
    Clock.schedule_interval(poll, LOAD_CHECK)


def _desktop_print(html):
    import webbrowser

    path = os.path.join(tempfile.gettempdir(), "partition-a-imprimer.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(html.replace("</body>", "<script>window.print()</script></body>"))
    if not webbrowser.open("file://" + path):
        raise OSError(tr("ouvrez {path} dans un navigateur", path=path))
