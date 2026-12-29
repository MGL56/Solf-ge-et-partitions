"""Choisir un fichier à importer et enregistrer un fichier exporté.

Android : sélecteur de documents du système (Storage Access Framework),
aucune permission de stockage n'est nécessaire. Les copies sont faites par
``FileHelper`` (Java, voir ``android_src/``). Les photos de partitions
viennent du scanner de documents de Google (``ScanHelper``, ML Kit) ou du sélecteur
(plusieurs à la fois).
Ordinateur : sélecteur Kivy pour importer, dossier Téléchargements pour exporter.

Les rappels sont toujours exécutés dans le fil principal de Kivy.
"""
from __future__ import annotations

import os
import shutil
from typing import Callable, Optional

from kivy.clock import Clock
from kivy.logger import Logger
from kivy.utils import platform

from ..core.i18n import tr

IS_ANDROID = platform == "android"
HELPER = "org.solfege.pianonotes.FileHelper"
SCANNER = "org.solfege.pianonotes.ScanHelper"
REQUEST_OPEN = 0x5301
REQUEST_SAVE = 0x5302
REQUEST_IMPORT = 0x5303
REQUEST_SCAN = 0x5304
RESULT_OK = -1
SCAN_PAGE_LIMIT = 20

IMPORT = "import"
BACKUP = "backup"
PATTERNS = {BACKUP: ["*.zip", "*.ZIP"],
            IMPORT: [pattern for ext in ("pdf", "jpg", "jpeg", "png", "mxl", "musicxml", "xml")
                     for pattern in (f"*.{ext}", f"*.{ext.upper()}")]}

_pending: dict = {}
_bound = False


def _later(callback, *args):
    Clock.schedule_once(lambda *_: callback(*args), 0)


# ---------------------------------------------------------------- Android
def _android():
    from jnius import autoclass  # type: ignore

    activity = autoclass("org.kivy.android.PythonActivity").mActivity
    return activity, autoclass("android.content.Intent"), autoclass(HELPER)


def _bind():
    global _bound
    if _bound:
        return
    from android import activity as android_activity  # type: ignore

    android_activity.bind(on_activity_result=_on_activity_result)
    _bound = True


def _on_activity_result(request_code, result_code, intent):
    entry = _pending.pop(request_code, None)
    if entry is None:
        return
    kind, args, callback = entry
    if kind in ("import", "scan"):
        _pages_result(kind, result_code, intent, args, callback)
        return
    if result_code != RESULT_OK or intent is None or intent.getData() is None:
        if kind == "open":
            _later(callback, None, None)
        else:
            _later(callback, False, None)
        return
    activity, _Intent, helper = _android()
    uri = intent.getData()
    try:
        if kind == "open":
            dest = args
            name = helper.displayName(activity, uri)
            helper.copyUriToFile(activity, uri, dest)
            _later(callback, dest, name)
        else:
            helper.copyFileToUri(activity, args, uri)
            _later(callback, True, tr("Fichier enregistré"))
    except Exception as exc:
        Logger.warning(f"Fichiers: copie impossible ({exc})")
        if kind == "open":
            _later(callback, None, None)
        else:
            _later(callback, False, tr("Enregistrement impossible ({exc})", exc=exc))


def _android_open(dest: str, callback):
    _bind()
    activity, Intent, _helper = _android()
    intent = Intent(Intent.ACTION_OPEN_DOCUMENT)
    intent.addCategory(Intent.CATEGORY_OPENABLE)
    intent.setType("*/*")  # le contenu est vérifié à l'import
    _pending[REQUEST_OPEN] = ("open", dest, callback)
    activity.startActivityForResult(intent, REQUEST_OPEN)


def _copy_uris(uris, dest_dir: str) -> list[str]:
    activity, _Intent, helper = _android()
    shutil.rmtree(dest_dir, ignore_errors=True)
    os.makedirs(dest_dir)
    paths = []
    for number, uri in enumerate(uris, start=1):
        dest = os.path.join(dest_dir, f"page{number:02d}")
        helper.copyUriToFile(activity, uri, dest)
        paths.append(dest)
    return paths


def _pages_result(kind, result_code, intent, dest_dir, callback):
    def done(paths, name, message):
        _later(callback, *((paths, message) if kind == "scan" else (paths, name, message)))

    if result_code != RESULT_OK or intent is None:
        done(None, None, None)
        return
    try:
        from jnius import autoclass  # type: ignore
        name = None
        if kind == "scan":
            uri_class = autoclass("android.net.Uri")
            uris = [uri_class.parse(u) for u in autoclass(SCANNER).pageUris(intent)]
        else:
            clip = intent.getClipData()
            if clip is not None:
                uris = [clip.getItemAt(i).getUri() for i in range(clip.getItemCount())]
            else:
                uris = [intent.getData()] if intent.getData() is not None else []
            if uris:
                activity, _Intent, helper = _android()
                name = helper.displayName(activity, uris[0])
        paths = _copy_uris(uris, dest_dir)
        done(paths or None, name, None if paths else tr("Aucune page"))
    except Exception as exc:
        Logger.warning(f"Fichiers: import illisible ({exc})")
        done(None, None, tr("Photos illisibles ({exc})", exc=exc) if kind == "scan"
             else tr("Fichiers illisibles ({exc})", exc=exc))


def _android_import(dest_dir: str, callback):
    _bind()
    activity, Intent, _helper = _android()
    intent = Intent(Intent.ACTION_OPEN_DOCUMENT)
    intent.addCategory(Intent.CATEGORY_OPENABLE)
    # Les .mxl n'ont pas de type MIME reconnu par Android : on accepte tout
    # et on vérifie le contenu à l'import.
    intent.setType("*/*")
    intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, True)
    _pending[REQUEST_IMPORT] = ("import", dest_dir, callback)
    activity.startActivityForResult(intent, REQUEST_IMPORT)


def _android_scan(dest_dir: str, callback):
    from android.runnable import run_on_ui_thread  # type: ignore
    from jnius import autoclass  # type: ignore

    _bind()
    activity, _Intent, _helper = _android()
    scanner = autoclass(SCANNER)
    _pending[REQUEST_SCAN] = ("scan", dest_dir, callback)
    run_on_ui_thread(lambda: scanner.start(activity, REQUEST_SCAN, SCAN_PAGE_LIMIT))()
    # Le démarrage est asynchrone : on guette un échec (pas de services Google Play…).
    state = {"waited": 0.0}

    def watch(dt):
        state["waited"] += dt
        error = scanner.lastError()
        if error:
            _pending.pop(REQUEST_SCAN, None)
            callback(None, tr("Scanner indisponible sur ce téléphone ({error})", error=error))
            return False
        return not scanner.started() and state["waited"] < 15

    Clock.schedule_interval(watch, 0.3)


def _android_save(src: str, name: str, mime: str, callback):
    _bind()
    activity, Intent, _helper = _android()
    intent = Intent(Intent.ACTION_CREATE_DOCUMENT)
    intent.addCategory(Intent.CATEGORY_OPENABLE)
    intent.setType(mime)
    intent.putExtra(Intent.EXTRA_TITLE, name)
    _pending[REQUEST_SAVE] = ("save", src, callback)
    activity.startActivityForResult(intent, REQUEST_SAVE)


# ---------------------------------------------------------------- bureau
def _desktop_open(kind: str, dest: str, callback):
    """Sélecteur Kivy. ``IMPORT`` : plusieurs fichiers, ``dest`` est un dossier."""
    from kivy.metrics import dp
    from kivy.uix.boxlayout import BoxLayout
    from kivy.uix.filechooser import FileChooserListView
    from kivy.uix.modalview import ModalView

    from ..ui import theme
    from ..ui.widgets import primary, secondary

    multiple = kind == IMPORT
    view = ModalView(size_hint=(0.95, 0.9), auto_dismiss=False)
    box = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(8))
    chooser = FileChooserListView(path=os.path.expanduser("~"), filters=PATTERNS[kind],
                                  multiselect=multiple)
    box.add_widget(chooser)
    row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))

    cancelled = (None, None, None) if multiple else (None, None)

    def done(selection):
        view.dismiss()
        if not selection:
            callback(*cancelled)
            return
        try:
            if multiple:  # pages dans l'ordre alphabétique des fichiers
                shutil.rmtree(dest, ignore_errors=True)
                os.makedirs(dest)
                paths = []
                selection = sorted(selection)
                for number, path in enumerate(selection, start=1):
                    paths.append(os.path.join(dest, f"page{number:02d}"))
                    shutil.copyfile(path, paths[-1])
                callback(paths, os.path.basename(selection[0]), None)
            else:
                shutil.copyfile(selection[0], dest)
                callback(dest, os.path.basename(selection[0]))
        except OSError as exc:
            Logger.warning(f"Fichiers: copie impossible ({exc})")
            callback(*cancelled)

    row.add_widget(secondary(tr("Annuler"), lambda: done(None)))
    row.add_widget(primary(tr("Ouvrir"), lambda: done(list(chooser.selection))))
    box.add_widget(row)
    view.background_color = theme.PAPER
    view.add_widget(box)
    view.open()


def _desktop_save(src: str, name: str, callback):
    folder = next((p for p in (os.path.expanduser("~/Téléchargements"),
                               os.path.expanduser("~/Downloads")) if os.path.isdir(p)),
                  os.path.expanduser("~"))
    dest = os.path.join(folder, name)
    try:
        shutil.copyfile(src, dest)
        _later(callback, True, tr("Enregistré dans {dest}", dest=dest))
    except OSError as exc:
        _later(callback, False, tr("Enregistrement impossible ({exc})", exc=exc))


# ---------------------------------------------------------------- API
def pick(kind: str, dest: str, callback: Callable[[Optional[str], Optional[str]], None]):
    """Choisit un fichier et le copie vers ``dest``.

    ``callback(chemin, nom_affiché)`` ; ``(None, None)`` si annulé ou en échec.
    """
    try:
        if IS_ANDROID:
            _android_open(dest, callback)
        else:
            _desktop_open(kind, dest, callback)
    except Exception as exc:  # pragma: no cover - dépend de l'appareil
        Logger.warning(f"Fichiers: sélecteur indisponible ({exc})")
        _later(callback, None, None)


def can_scan() -> bool:
    """Scanner de documents disponible (Android ; échec possible sans services Google)."""
    return IS_ANDROID


def scan(dest_dir: str, callback: Callable[[Optional[list], Optional[str]], None]):
    """Photographie les pages avec le scanner de documents.

    ``callback(chemins, message)`` ; ``(None, None)`` si annulé, ``(None, message)``
    si le scanner n'a pas pu démarrer.
    """
    try:
        _android_scan(dest_dir, callback)
    except Exception as exc:  # pragma: no cover - dépend de l'appareil
        Logger.warning(f"Fichiers: scanner indisponible ({exc})")
        _later(callback, None, tr("Scanner indisponible sur ce téléphone ({exc})", exc=exc))


def pick_import(dest_dir: str, callback: Callable[
        [Optional[list], Optional[str], Optional[str]], None]):
    """Choisit une partition à importer (PDF, MusicXML, ou photos : une par page), copiée
    dans ``dest_dir``. Le type des fichiers est à vérifier (``core.library.import_kind``).

    ``callback(chemins, nom_affiché_du_premier, message)`` ; ``(None, None, None)`` si annulé.
    """
    try:
        if IS_ANDROID:
            _android_import(dest_dir, callback)
        else:
            _desktop_open(IMPORT, dest_dir, callback)
    except Exception as exc:  # pragma: no cover - dépend de l'appareil
        Logger.warning(f"Fichiers: sélecteur indisponible ({exc})")
        _later(callback, None, None, None)


def save(src: str, name: str, mime: str, callback: Callable[[bool, Optional[str]], None]):
    """Enregistre une copie de ``src`` là où l'utilisateur le choisit."""
    try:
        if IS_ANDROID:
            _android_save(src, name, mime, callback)
        else:
            _desktop_save(src, name, callback)
    except Exception as exc:  # pragma: no cover - dépend de l'appareil
        Logger.warning(f"Fichiers: enregistrement indisponible ({exc})")
        _later(callback, False, tr("Enregistrement impossible ({exc})", exc=exc))
