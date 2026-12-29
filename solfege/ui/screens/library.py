"""Rubrique « Morceaux » : morceaux en cours, et partitions de l'utilisateur (celles fournies avec
l'appli sont dans catalogue.py). Import par un seul bouton (photo prise sur place, ou fichier PDF, photo ou MusicXML ; photos
et PDF sont convertis sur le téléphone ou par un serveur), suivi des conversions, ouverture d'une partition."""
from __future__ import annotations

import os
import shutil
from datetime import date

from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label

from ...core import library as lib
from ...core.musicxml import ScoreError
from ...core.omr_client import OmrError
from ...core.page_reader import DOWNLOAD_MB
from ...core.pieces import HAND_TITLES, is_due
from ...core.practice import due_text
from ...platform import files
from .. import theme
from ..server_dialog import open_server_settings
from ..widgets import (
    AppButton, BusyBar, Card, GearButton, LevelBar, ModeIcon, PencilButton, app, ask_text,
    confirm, draw_glyph, primary,
)
from .base import ScrollScreen, label, section
from .catalogue import LevelTag
from .pieces import (
    TapCard, ask_source, chevron, choose, choose_use, open_book, plain_passage_title,
    progress_bars, text_column,
)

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


class AddButton(AppButton):
    """« Ajouter », à droite du titre « Mes partitions »."""

    def __init__(self, on_release, **kw):
        super().__init__(text="Ajouter", bg=theme.ACCENT_SOFT, fg=theme.ACCENT, bold=True,
                         font_size="14sp", size_hint=(None, None), size=(dp(112), dp(44)),
                         padding=(dp(36), 0, dp(10), 0), **kw)
        self.bind(on_release=lambda *_: on_release(), pos=self._draw_icon, size=self._draw_icon)

    def _draw_icon(self, *_):
        self.canvas.after.clear()
        with self.canvas.after:
            for char, alpha in zip(IMPORT_ICON, (0.3, 1)):
                draw_glyph(char, self.x + dp(22), self.center_y, dp(24),
                           theme.with_alpha(theme.ACCENT, alpha))


class LibraryScreen(ScrollScreen):
    """Morceaux : ceux que l'on apprend, les partitions importées, et l'accès au catalogue."""

    title = "Morceaux"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.gear = GearButton()
        self.gear.bind(on_release=lambda *_: self._settings())
        self.topbar.add_widget(self.gear)
        self.content.padding = (dp(16), dp(4), dp(16), dp(12))
        self.add_button = AddButton(self.import_score)
        # Toujours visible, même avec beaucoup de partitions.
        link = self.catalogue_link = TapCard(
            lambda: app().go("catalogue"), orientation="horizontal", padding=(dp(14), dp(12)),
            spacing=dp(12))
        link.add_widget(ModeIcon(kind="score", pos_hint={"center_y": 0.5}))
        count = len(app().catalogue.pieces)
        link.add_widget(text_column(
            label("Catalogue", size="16sp", bold=True),
            label(f"{count} morceaux fournis, classés par niveau", size="13sp",
                  color=theme.MUTED)))
        link.add_widget(chevron())
        self.footer.padding = (dp(16), dp(8), dp(16), dp(12))
        self.footer.add_widget(link)
        link.bind(height=lambda _w, h: setattr(self.footer, "height", h + dp(20)))
        self._tour = {}

    def on_pre_enter(self, *_):
        self.refresh()

    def refresh(self):
        a = app()
        c = self.content
        c.clear_widgets()
        self._tour = {"import": self.add_button, "catalogue": self.catalogue_link,
                      "settings": self.gear}
        book = open_book()
        pieces = book.pieces()
        if pieces:
            self._fill_current(book, pieces)

        head = BoxLayout(size_hint_y=None, height=dp(44))
        title = section("Mes partitions")
        title.height, title.valign = dp(44), "middle"
        head.add_widget(title)
        if self.add_button.parent:
            self.add_button.parent.remove_widget(self.add_button)
        head.add_widget(self.add_button)
        c.add_widget(head)
        mine = a.library.split_scores()[0]
        learning = {p["score_id"] for p in pieces}
        rows = [r for r in mine if r["id"] not in learning]
        if not mine:
            c.add_widget(label(
                "Aucune partition importée pour l'instant. Photographiez une partition imprimée "
                "(pas manuscrite) ou importez-la en PDF : elle est convertie en partition "
                "que vous pouvez écouter et apprendre ici. " + (
                    "Tout se passe sur le téléphone, sans connexion après le premier scan."
                    if a.reads_on_phone() else
                    "Cette conversion demande un serveur, à régler avec l'engrenage, en haut à "
                    "droite. Un fichier MusicXML s'importe et s'écoute sans serveur."),
                size="14sp", color=theme.MUTED))
        elif not rows:
            c.add_widget(label("Toutes vos partitions sont en cours d'apprentissage.",
                               size="14sp", color=theme.MUTED))
        for row in rows:
            card = ScoreCard(row, self._open, self._rename)
            self._tour.setdefault("first", card)
            c.add_widget(card)

    def _fill_current(self, book, pieces):
        """Morceaux commencés ; celui à travailler maintenant vient en premier."""
        today = date.today()
        chosen = book.next(today)
        if chosen:
            pieces = sorted(pieces, key=lambda p: p["score_id"] != chosen["score_id"])
        self.content.add_widget(section("En cours"))
        for piece in pieces:
            now = chosen if chosen and chosen["score_id"] == piece["score_id"] else None
            card = self._piece_card(piece, book.tracks(piece["score_id"]), now, today)
            self._tour.setdefault("piece", card)
            self.content.add_widget(card)

    def _piece_card(self, piece, tracks, now, today):
        """Avancement d'un morceau. ``now`` : passage à travailler, lancé par « Continuer »."""
        a = app()
        score_id = piece["score_id"]
        card = TapCard(lambda: choose_use(piece["title"], lambda: score_id))
        texts = [label(piece["title"], size="16sp", bold=True)]
        due = sum(1 for t in tracks if is_due(t, today))
        if now:
            texts.append(label(f"{HAND_TITLES[now['hand']]} · {due_text(now['due'], today)}",
                               size="13sp", bold=True, color=theme.ACCENT))
        elif due:
            texts.append(label(f"{due} à revoir", size="13sp", bold=True, color=theme.ACCENT))
        head = BoxLayout(size_hint_y=None, spacing=dp(8))
        head.bind(minimum_height=head.setter("height"))
        head.add_widget(text_column(*texts))
        head.add_widget(chevron())
        card.add_widget(head)
        card.add_widget(progress_bars(tracks, piece["target_bpm"]))
        if now:
            verb = "Continuer" if now["due"] else "Commencer"
            card.add_widget(primary(
                f"{verb} : {plain_passage_title(now, a.load_score(score_id))}",
                lambda: a.open_passage(now["id"], now["hand"]), height=dp(48), shorten=True))
        return card

    def _settings(self):
        choose("Réglages des morceaux", [
            ("piano", "Écouter mon piano", "Au micro ou par un câble MIDI", ask_source),
            ("score", "Lecture des partitions", "Conversion des photos et des PDF",
             lambda: open_server_settings(self.refresh)),
        ])

    def tour_targets(self):
        return self._tour

    # ------------------------------------------------------------ actions
    def _open(self, row):
        if row["status"] == lib.READY:
            choose_use(row["title"], lambda: row["id"])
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
        choose("Ajouter une partition", [
            ("photo", "Prendre une photo", "Une partition imprimée, page par page",
             self.import_scan),
            ("file", "Choisir un fichier", "PDF, photo ou MusicXML", self.import_file),
        ])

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
