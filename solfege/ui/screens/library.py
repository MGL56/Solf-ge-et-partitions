"""Partitions de l'utilisateur (celles fournies avec l'appli sont dans catalogue.py) :
import par un seul bouton (photo prise sur place, ou fichier PDF, photo ou MusicXML ; photos
et PDF sont convertis sur le téléphone ou par un serveur), suivi des conversions, ouverture d'une partition."""
from __future__ import annotations

import os
import shutil

from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView

from ...core import library as lib
from ...core.musicxml import ScoreError
from ...core.omr_client import OmrError
from ...core.page_reader import DOWNLOAD_MB
from ...platform import files
from .. import theme
from ..server_dialog import open_server_settings
from ..widgets import (
    BusyBar, Card, GearButton, IconTile, LevelBar, ModeIcon, PencilButton, app, ask_text, confirm,
    secondary,
)
from .base import ScrollScreen, label
from .catalogue import LevelTag, LinkCard

STATUS_TEXT = {
    lib.UPLOADING: "Envoi au serveur…",
    lib.QUEUED: "En attente sur le serveur",
    lib.CONVERTING: "Reconnaissance en cours (de 30 s à quelques minutes par page)…",
}

IMPORT_ICON = ("\ueb7c", "\ueb7d")  # note de musique et « + » (police Icons : aplat, trait)


class ScoreCard(ButtonBehavior, Card):
    def __init__(self, row, on_open, on_rename, **kw):
        super().__init__(**kw)
        self.row = row
        self.on_open = on_open
        self.spacing = dp(4)
        head = BoxLayout(size_hint_y=None, height=dp(24))
        head.add_widget(label(row["title"], size="16sp", bold=True, height=dp(24),
                              shorten=True, shorten_from="right"))
        pencil = PencilButton(color=theme.MUTED)
        pencil.bind(on_release=lambda *_: on_rename(row))
        head.add_widget(pencil)
        head.add_widget(Label(text="\u203A", color=theme.FAINT, font_size="24sp",
                              size_hint_x=None, width=dp(20)))
        self.add_widget(head)
        status = row["status"]
        if status == lib.READY:
            parts = [f"{row['measures']} mesures" if row.get("measures") else "Prête"]
            if row.get("has_mscz"):
                parts.append("fichier .mscz")
            if row.get("has_audio"):
                parts.append("audio")
            parts.append(lib.added_on(row))
            text, color = " · ".join(parts), theme.MUTED
        elif status == lib.FAILED:
            text, color = f"Échec : {row.get('error') or 'erreur inconnue'}", theme.BAD
        else:
            text = STATUS_TEXT.get(status, status)
            if status == lib.CONVERTING and row.get("progress"):
                text = row["progress"]  # étape en cours, annoncée par le serveur
            elif row.get("progress"):
                text += f" ({row['progress']})"
            color = theme.ACCENT
        details = label(text, size="13sp", color=color)
        if status == lib.READY and row["level"]:
            line = BoxLayout(size_hint_y=None, height=dp(24), spacing=dp(8))
            line.add_widget(LevelTag(row["level"]))
            details.pos_hint = {"center_y": 0.5}
            line.add_widget(details)
            details.bind(height=lambda _w, h: setattr(line, "height", max(dp(24), h)))
            self.add_widget(line)
        else:
            self.add_widget(details)
        if status in STATUS_TEXT:
            part = app().library.fractions.get(row["id"])
            self.add_widget(BusyBar(height=dp(6)) if part is None
                            else LevelBar(value=part, height=dp(6)))

    def on_press(self):
        self.bg = theme.ACCENT_SOFT

    def on_release(self):
        self.bg = theme.CARD
        self.on_open(self.row)

    def on_touch_up(self, touch):
        self.bg = theme.CARD
        return super().on_touch_up(touch)


class ImportChoice(ButtonBehavior, Card):
    """Une façon d'importer : icône, titre et détail."""

    def __init__(self, icon, title, detail, on_choose, **kw):
        super().__init__(orientation="horizontal", spacing=dp(12), padding=dp(12), **kw)
        self.on_choose = on_choose
        self.add_widget(ModeIcon(kind=icon, pos_hint={"center_y": 0.5}))
        texts = BoxLayout(orientation="vertical", spacing=dp(2), size_hint_y=None,
                          pos_hint={"center_y": 0.5})
        texts.bind(minimum_height=texts.setter("height"))
        texts.add_widget(label(title, size="16sp", bold=True))
        texts.add_widget(label(detail, size="13sp", color=theme.MUTED))
        self.add_widget(texts)

    def on_press(self):
        self.bg = theme.ACCENT_SOFT

    def on_release(self):
        self.on_choose()

    def on_touch_up(self, touch):
        self.bg = theme.CARD
        return super().on_touch_up(touch)


class LibraryScreen(ScrollScreen):
    title = "Mes partitions"

    def __init__(self, **kw):
        super().__init__(**kw)
        gear = GearButton()
        gear.bind(on_release=lambda *_: open_server_settings(self.refresh))
        self.topbar.add_widget(gear)
        self.import_tile = IconTile(IMPORT_ICON, "Importer une partition", self.import_score,
                                    main=True)
        self.set_footer(self.import_tile)
        link = self.provided_link = BoxLayout(size_hint_y=None, padding=(dp(16), dp(4), dp(16), dp(12)))
        link.bind(minimum_height=link.setter("height"))
        link.add_widget(LinkCard("Morceaux à apprendre", "29 morceaux fournis avec l'appli, "
                                 "classés par niveau", lambda: app().go("catalogue")))
        column = self.topbar.parent
        column.add_widget(link, index=column.children.index(self.topbar))

    def on_pre_enter(self, *_):
        self.refresh()

    def refresh(self):
        a = app()
        c = self.content
        c.clear_widgets()
        rows, _provided = a.library.split_scores()
        if not rows:
            c.add_widget(label(
                "Aucune partition importée pour l'instant. Photographiez une partition imprimée "
                "(pas manuscrite) ou importez-la en PDF : elle est convertie en partition "
                "que vous pouvez écouter ici. " + (
                    "Tout se passe sur le téléphone, sans connexion après le premier scan."
                    if a.reads_on_phone() else
                    "Cette conversion demande un serveur, à régler avec l'engrenage, en haut à "
                    "droite. Un fichier MusicXML s'importe et s'écoute sans serveur."),
                size="14sp", color=theme.MUTED))
        for row in rows:
            c.add_widget(ScoreCard(row, self._open, self._rename))

    def tour_targets(self):
        cards = [w for w in reversed(self.content.children) if isinstance(w, ScoreCard)]
        return {"provided": self.provided_link.children, "import": self.import_tile,
                "first": cards[:1]}

    # ------------------------------------------------------------ actions
    def _open(self, row):
        a = app()
        if row["status"] == lib.READY:
            a.open_score(row["id"])
        elif row["status"] == lib.FAILED:
            confirm(row["title"], row.get("error") or "La conversion a échoué.", [
                ("Réessayer", lambda: self._retry(row), True),
                ("Renommer", lambda: self._rename(row), False),
                ("Supprimer", lambda: self._delete(row), False),
                ("Fermer", None, False),
            ])
        else:
            confirm(row["title"], "La lecture continue si vous quittez cet écran, mais gardez "
                    "l'appli ouverte." if row.get("job_id") == lib.ON_PHONE else
                    "La conversion continue même si vous quittez cet écran.", [
                ("Fermer", None, True),
                ("Renommer", lambda: self._rename(row), False),
                ("Supprimer", lambda: self._delete(row), False),
            ])

    def _retry(self, row):
        def start():
            a = app()
            a.library.update(row["id"], status=lib.UPLOADING, error=None)
            a.start_conversion(row["id"])
            self.refresh()

        self._when_ready(start)

    def _delete(self, row):
        confirm("Supprimer la partition ?", f"« {row['title']} » sera retirée de ce téléphone.", [
            ("Supprimer", lambda: (app().library.delete(row["id"]), self.refresh()), True),
            ("Annuler", None, False),
        ])

    def import_score(self):
        """Prendre une photo ou choisir un fichier ; sans scanner, le fichier directement."""
        if not files.can_scan():
            self.import_file()
            return
        view = ModalView(size_hint=(0.88, None), overlay_color=(0, 0, 0, 0.45),
                         background_color=(0, 0, 0, 0))
        card = Card()
        card.bind(height=lambda _w, h: setattr(view, "height", h))
        card.add_widget(label("Importer une partition", size="18sp", bold=True))

        def choose(start):
            view.dismiss()
            start()

        card.add_widget(ImportChoice("photo", "Prendre une photo", "Une partition imprimée, "
                                     "page par page", lambda: choose(self.import_scan)))
        card.add_widget(ImportChoice("file", "Choisir un fichier", "PDF, photo ou MusicXML",
                                     lambda: choose(self.import_file)))
        card.add_widget(secondary("Annuler", view.dismiss))
        view.add_widget(card)
        view.open()

    def _when_ready(self, start, cancel=lambda: None):
        """Appelle ``start`` si une conversion est possible, sinon ``cancel``. Sur le téléphone,
        la première annonce le téléchargement du lecteur, fait ensuite avec cette conversion."""
        a = app()
        if not a.reads_on_phone():
            if a.omr_configured():
                start()
            else:
                open_server_settings(
                    lambda: start() if a.reads_on_phone() or a.omr_configured() else cancel())
            return
        if a.page_reader.models.ready() or a.settings_get("reader_download_ok", False):
            start()
            return

        def go():
            a.settings_set("reader_download_ok", True)
            start()

        confirm("Premier scan", f"L'appli va télécharger son lecteur de notes ({DOWNLOAD_MB} Mo), "
                "une seule fois. Préférez le Wi-Fi. Ensuite, vos partitions sont lues sur le "
                "téléphone, sans connexion.",
                [("Continuer", go, True), ("Annuler", cancel, False)])

    def _import_pdf(self, path, name):
        a = app()
        title = os.path.splitext(name or "")[0] or None
        try:
            score_id = a.library.add_pdf(path, title)
        except (OmrError, OSError) as exc:
            confirm("Import impossible", str(exc), [("OK", None, True)])
            return
        finally:
            self._clean()
        a.start_conversion(score_id)
        self.refresh()

    def import_scan(self):
        self._when_ready(
            lambda: self._show_tips(lambda: files.scan(self._import_dir(), self._on_scan)))

    def import_file(self):
        files.pick_import(self._import_dir(), self._on_file)

    def _on_file(self, paths, name, message):
        """Suite de l'import selon le contenu des fichiers choisis."""
        if not paths:
            if message:
                confirm("Import impossible", message, [("OK", None, True)])
            return
        try:
            kind = lib.import_kind(paths)
        except (OmrError, OSError) as exc:
            self._clean()
            confirm("Import impossible", str(exc), [("OK", None, True)])
            return
        if kind == lib.SCORE:
            self._import_musicxml(paths[0], name)
        elif kind == lib.PDF:
            self._when_ready(lambda: self._import_pdf(paths[0], name), self._clean)
        else:
            self._when_ready(lambda: self._on_photos(paths, None), self._clean)

    def _show_tips(self, start):
        """Lance la prise de vue, précédée la première fois de quelques conseils."""
        a = app()
        if a.settings_get("photo_tips_seen", False):
            start()
            return

        def go():
            a.settings_set("photo_tips_seen", True)
            start()

        tips = ("Une photo par page, dans l'ordre. Posez la partition bien à plat, "
                "avec une lumière franche et sans ombre, et cadrez toute la page. "
                "Les partitions imprimées donnent de bons résultats ; les manuscrites, non.")
        confirm("Photographier une partition", tips, [("Continuer", go, True),
                                                      ("Annuler", None, False)])

    def _import_dir(self):
        """Copies des fichiers à importer, effacées par ``_clean`` une fois l'import fait."""
        return os.path.join(app().data_dir, "import_photos")

    def _clean(self):
        shutil.rmtree(self._import_dir(), ignore_errors=True)

    def _on_scan(self, paths, message):
        if paths is None and message:  # scanner indisponible : la galerie reste possible
            confirm("Scanner indisponible", message + "\n\nVous pouvez choisir des photos "
                    "prises avec l'appareil photo.",
                    [("Choisir un fichier", self.import_file, True),
                     ("Annuler", None, False)])
            return
        self._on_photos(paths, message)

    def _on_photos(self, paths, message):
        if not paths:
            if message:
                confirm("Import impossible", message, [("OK", None, True)])
            return
        pages = f"{len(paths)} page{'s' if len(paths) > 1 else ''}"
        ask_text("Nom de la partition", f"{pages} à convertir.", app().library.next_title(),
                 lambda title: self._import_photos(paths, title), ok_label="Convertir",
                 cancel_label="Annuler l'import",
                 on_cancel=self._clean)

    def _import_photos(self, paths, title):
        a = app()
        try:
            score_id = a.library.add_photos(paths, title)
        except (OmrError, OSError) as exc:
            confirm("Import impossible", str(exc), [("OK", None, True)])
            return
        finally:
            self._clean()
        a.start_conversion(score_id)
        self.refresh()

    def _rename(self, row):
        def done(title):
            app().library.rename(row["id"], title)
            self.refresh()
        ask_text("Renommer la partition", None, row["title"], done)

    def _import_musicxml(self, path, name):
        a = app()
        try:
            score_id = a.library.import_musicxml(path, filename=name)
        except (ScoreError, OSError) as exc:
            confirm("Import impossible", f"{name or 'Ce fichier'} : {exc}", [("OK", None, True)])
            return
        finally:
            self._clean()
        self.refresh()
        a.open_score(score_id)
