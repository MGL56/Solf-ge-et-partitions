"""Rubrique « Morceaux » : morceaux en cours, et partitions de l'utilisateur (celles fournies avec
l'appli sont dans catalogue.py). Import par un seul bouton (photo prise sur place, ou fichier PDF, photo ou MusicXML ; photos
et PDF sont convertis sur le téléphone ou par un serveur), suivi des conversions, ouverture d'une partition."""
from __future__ import annotations

import os
import shutil
from datetime import date

from kivy.animation import Animation
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label

from ...core import edition
from ...core import library as lib
from ...core.i18n import Table, labelled, tr, trn, upper_first
from ...core.musicxml import ScoreError
from ...core.omr_client import OmrError
from ...core.page_reader import DOWNLOAD_MB
from ...core.page_stack import PageStack
from ...core.pieces import is_due
from ...core.practice import due_text
from ...platform import files
from .. import theme
from ..pages_dialog import PagesDialog
from ..server_dialog import open_server_settings
from ..widgets import (
    NAME_HINT, BusyBar, Card, GearButton, LevelBar, ModeIcon, NameField, PencilButton, app,
    ask_text, confirm, primary,
)
from .base import ScrollScreen, label, section
from .catalogue import LevelTag
from .pieces import (
    TapCard, ask_source, by_hand, chevron, choose, choose_use, hands_legend, open_book,
    plain_passage_title, progress_bars, text_column,
)

STATUS_TEXT = Table({
    lib.UPLOADING: "Envoi au serveur…",
    lib.QUEUED: "En attente sur le serveur",
    lib.CONVERTING: "Reconnaissance en cours (de 30 s à quelques minutes par page)…",
})


class NameLine(BoxLayout):
    """Nom d'une partition et crayon qui le rend modifiable sur place."""

    def __init__(self, row, on_rename, **label_kw):
        super().__init__(size_hint_y=None, height=dp(24))
        self.row = row
        self.name = label(row["title"], size="16sp", bold=True, pos_hint={"center_y": 0.5},
                          **label_kw)
        self.name.bind(height=lambda _w, h: setattr(self, "height", max(dp(24), h)))
        self.add_widget(self.name)
        self.pencil = PencilButton(color=theme.MUTED)
        self.pencil.bind(on_release=lambda *_: on_rename(row))
        self.add_widget(self.pencil)

    def edit(self, on_done):
        """Remplace le nom par un champ de saisie, que l'écran retire en refaisant la liste."""
        field = NameField(self.row["title"], on_done, pos_hint={"center_y": 0.5})
        self.remove_widget(self.name)
        self.add_widget(field, index=len(self.children))
        self.height = field.height
        self.pencil.active = True
        return field


class ScoreCard(ButtonBehavior, Card):
    def __init__(self, row, on_open, on_rename, **kw):
        super().__init__(**kw)
        self.row = row
        self.on_open = on_open
        self.spacing = dp(4)
        head = BoxLayout(size_hint_y=None)
        head.bind(minimum_height=head.setter("height"))
        self.line = NameLine(row, on_rename, height=dp(24), shorten=True, shorten_from="right")
        head.add_widget(self.line)
        head.add_widget(Label(text="\u203A", color=theme.FAINT, font_size="24sp",
                              size_hint=(None, None), size=(dp(20), dp(24)),
                              pos_hint={"center_y": 0.5}))
        self.add_widget(head)
        status = row["status"]
        if status == lib.READY:
            parts = [trn("{n} mesure", "{n} mesures", row["measures"]) if row.get("measures") else tr("Prête")]
            if app().library.is_composed(row["id"]):
                parts.insert(0, tr("Écrite par vous"))
            if row.get("has_mscz"):
                parts.append(tr("fichier .mscz"))
            if row.get("has_audio"):
                parts.append("audio")
            parts.append(lib.added_on(row))
            text, color = " · ".join(parts), theme.MUTED
        elif status == lib.FAILED:
            text, color = tr("Échec : {error}", error=row.get("error") or tr("erreur inconnue")), theme.BAD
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


class FooterTile(TapCard):
    """Tuile du bas de l'écran : icône, titre et court détail."""

    def __init__(self, icon, title, detail, on_tap, **kw):
        super().__init__(on_tap, orientation="horizontal", padding=(dp(10), dp(12)),
                         spacing=dp(10), **kw)
        self.add_widget(ModeIcon(kind=icon, size=(dp(40), dp(40)), pos_hint={"center_y": 0.5}))
        self.add_widget(text_column(label(title, size="15sp", bold=True),
                                    label(detail, size="13sp", color=theme.MUTED)))


class LibraryScreen(ScrollScreen):
    """Morceaux : ceux que l'on apprend, les partitions importées, et l'accès au catalogue."""

    title = "Morceaux"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.gear = GearButton()
        self.gear.bind(on_release=lambda *_: self._settings())
        self.topbar.add_widget(self.gear)
        self.content.padding = (dp(16), dp(4), dp(16), dp(12))
        # Toujours visibles, même avec beaucoup de partitions.
        self.catalogue_link = FooterTile("score", tr("Catalogue"),
                                         trn("{n} morceau", "{n} morceaux",
                                             len(app().catalogue.pieces)),
                                         lambda: app().go("catalogue"))
        self.add_button = FooterTile("import", tr("Ajouter"), tr("Écrire, photo, PDF…"), self.import_score)
        row = BoxLayout(size_hint_y=None, spacing=dp(8))
        row.bind(minimum_height=row.setter("height"))
        row.add_widget(self.catalogue_link)
        row.add_widget(self.add_button)
        self.footer.padding = (dp(16), dp(8), dp(16), dp(12))
        self.footer.add_widget(row)
        row.bind(height=lambda _w, h: setattr(self.footer, "height", h + dp(20)))
        self._tour = {}
        self._cards = {}
        self._field = None  # nom en cours de saisie

    def on_pre_enter(self, *_):
        self.refresh()

    def on_pre_leave(self, *_):
        if self._field:
            self._field.finish()

    def refresh(self):
        if self._field:  # la liste sera refaite à la fin de la saisie
            return
        a = app()
        c = self.content
        c.clear_widgets()
        self._cards = {}
        self._tour = {"import": self.add_button, "catalogue": self.catalogue_link,
                      "settings": self.gear}
        book = open_book()
        pieces = book.pieces()
        if pieces:
            self._fill_current(book, pieces)

        c.add_widget(section(tr("Mes partitions"), "score"))
        mine = a.library.split_scores()[0]
        learning = {p["score_id"] for p in pieces}
        rows = [r for r in mine if r["id"] not in learning]
        if not mine:
            c.add_widget(label(
                tr("Aucune partition pour l'instant. Écrivez la vôtre, ou photographiez une partition "
                   "imprimée (pas manuscrite) ou importez-la en PDF : elle est convertie en partition "
                   "que vous pouvez écouter et apprendre ici.") + " " + (
                    tr("Tout se passe sur le téléphone, sans connexion après le premier scan.")
                    if a.reads_on_phone() else
                    tr("Cette conversion demande un serveur, à régler avec l'engrenage, en haut à "
                       "droite. Un fichier MusicXML s'importe et s'écoute sans serveur.")),
                size="14sp", color=theme.MUTED))
        elif not rows:
            c.add_widget(label(tr("Toutes vos partitions sont en cours d'apprentissage."),
                               size="14sp", color=theme.MUTED))
        for row in rows:
            card = ScoreCard(row, self._open, self._rename)
            self._cards[row["id"]] = card
            self._tour.setdefault("first", card)
            c.add_widget(card)

    def _fill_current(self, book, pieces):
        """Morceaux commencés ; celui à travailler maintenant vient en premier."""
        today = date.today()
        chosen = book.next(today)
        if chosen:
            pieces = sorted(pieces, key=lambda p: p["score_id"] != chosen["score_id"])
        self.content.add_widget(section(tr("En cours"), "play"))
        tracks = {p["score_id"]: book.tracks(p["score_id"]) for p in pieces}
        if any(len(by_hand(rows)) > 1 for rows in tracks.values()):
            self.content.add_widget(hands_legend())
        for piece in pieces:
            now = chosen if chosen and chosen["score_id"] == piece["score_id"] else None
            card = self._piece_card(piece, tracks[piece["score_id"]], now, today)
            self._tour.setdefault("piece", card)
            self.content.add_widget(card)

    def _piece_card(self, piece, tracks, now, today):
        """Avancement d'un morceau. ``now`` : passage à travailler, lancé par « Continuer »."""
        a = app()
        score_id = piece["score_id"]
        card = TapCard(lambda: choose_use(piece["title"], lambda: score_id,
                                          self._composed(score_id)))
        card.line = NameLine({"id": score_id, "title": piece["title"]}, self._rename)
        self._cards[score_id] = card
        texts = [card.line]
        due = sum(1 for t in tracks if is_due(t, today))
        if now:
            texts.append(label(upper_first(due_text(now["due"], today)), size="13sp",
                               bold=True, color=theme.ACCENT))
        elif due:
            texts.append(label(tr("{n} à revoir", n=due), size="13sp", bold=True, color=theme.ACCENT))
        head = BoxLayout(size_hint_y=None, spacing=dp(8))
        head.bind(minimum_height=head.setter("height"))
        head.add_widget(text_column(*texts))
        head.add_widget(chevron())
        card.add_widget(head)
        card.add_widget(progress_bars(tracks, piece["target_bpm"]))
        if now:
            verb = tr("Continuer") if now["due"] else tr("Commencer")
            card.add_widget(primary(
                labelled(verb, plain_passage_title(now, a.load_score(score_id))),
                lambda: a.open_passage(now["id"], now["hand"]), height=dp(48), shorten=True,
                icon="play"))
        return card

    def _settings(self):
        if edition.play_store():  # pas de serveur à régler
            ask_source()
            return
        choose(tr("Réglages des morceaux"), [
            ("piano", tr("Écouter mon piano"), tr("Au micro ou par un câble MIDI"), ask_source),
            ("score", tr("Lecture des partitions"), tr("Conversion des photos et des PDF"),
             lambda: open_server_settings(self.refresh)),
        ])

    def tour_targets(self):
        return self._tour

    # ------------------------------------------------------------ actions
    @staticmethod
    def _composed(score_id):
        return score_id if app().library.is_composed(score_id) else None

    def _open(self, row):
        if row["status"] == lib.READY:
            choose_use(row["title"], lambda: row["id"], self._composed(row["id"]))
        elif row["status"] == lib.FAILED:
            confirm(row["title"], row.get("error") or tr("La conversion a échoué."), [
                (tr("Réessayer"), lambda: self._retry(row), True, "again"),
                (tr("Renommer"), lambda: self._rename(row), False, "write"),
                (tr("Supprimer"), lambda: self._delete(row), False, "delete"),
                (tr("Fermer"), None, False),
            ])
        else:
            confirm(row["title"], tr("La lecture continue si vous quittez cet écran, mais gardez "
                       "l'appli ouverte.") if row.get("job_id") == lib.ON_PHONE else
                    tr("La conversion continue même si vous quittez cet écran."), [
                (tr("Fermer"), None, True),
                (tr("Renommer"), lambda: self._rename(row), False, "write"),
                (tr("Supprimer"), lambda: self._delete(row), False, "delete"),
            ])

    def _retry(self, row):
        def start():
            a = app()
            a.library.update(row["id"], status=lib.UPLOADING, error=None)
            a.start_conversion(row["id"])
            self.refresh()

        self._when_ready(start)

    def _delete(self, row):
        confirm(tr("Supprimer la partition ?"), tr("« {title} » sera retirée de ce téléphone.", title=row['title']), [
            (tr("Supprimer"), lambda: (app().library.delete(row["id"]), self.refresh()), True, "delete"),
            (tr("Annuler"), None, False),
        ])

    def import_score(self):
        """Écrire, prendre une photo (si l'appareil a un scanner) ou choisir un fichier."""
        choices = [("write", tr("Écrire une partition"), tr("Note par note, avec un clavier de piano"),
                    app().new_composition)]
        if files.can_scan():
            choices.append(("photo", tr("Prendre une photo"),
                            tr("Une ou plusieurs pages d'une partition imprimée"),
                            self.import_scan))
        choices.append(("file", tr("Choisir un fichier"),
                        tr("PDF, MusicXML, une ou plusieurs photos"), self.import_file))
        choose(tr("Ajouter une partition"), choices)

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

        confirm(tr("Premier scan"), tr("L'appli va télécharger son lecteur de notes ({size} Mo), "
                   "une seule fois. Préférez le Wi-Fi. Ensuite, vos partitions sont lues sur le "
                   "téléphone, sans connexion.", size=DOWNLOAD_MB),
                [(tr("Continuer"), go, True, "play"), (tr("Annuler"), cancel, False)])

    def _import_pdf(self, path, name):
        a = app()
        title = os.path.splitext(name or "")[0] or None
        try:
            score_id = a.library.add_pdf(path, title)
        except (OmrError, OSError) as exc:
            confirm(tr("Import impossible"), str(exc), [("OK", None, True)])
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
                confirm(tr("Import impossible"), message, [("OK", None, True)])
            return
        try:
            kind = lib.import_kind(paths)
        except (OmrError, OSError) as exc:
            self._clean()
            confirm(tr("Import impossible"), str(exc), [("OK", None, True)])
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

        tips = (tr("Une photo par page, dans l'ordre. Posez la partition bien à plat, "
                   "avec une lumière franche et sans ombre, et cadrez toute la page. "
                   "Les partitions imprimées donnent de bons résultats ; les manuscrites, non."))
        confirm(tr("Photographier une partition"), tips, [(tr("Continuer"), go, True, "play"),
                                                      (tr("Annuler"), None, False)])

    def _import_dir(self):
        """Copies des fichiers à importer, effacées par ``_clean`` une fois l'import fait."""
        return os.path.join(app().data_dir, "import_photos")

    def _clean(self):
        shutil.rmtree(self._import_dir(), ignore_errors=True)

    def _on_scan(self, paths, message):
        if paths is None and message:  # scanner indisponible : la galerie reste possible
            confirm(tr("Scanner indisponible"), message + "\n\n" + tr("Vous pouvez choisir des photos "
                       "prises avec l'appareil photo."),
                    [(tr("Choisir un fichier"), self.import_file, True, "file"),
                     (tr("Annuler"), None, False)])
            return
        self._on_photos(paths, message)

    def _on_photos(self, paths, message):
        if not paths:
            if message:
                confirm(tr("Import impossible"), message, [("OK", None, True)])
            return
        stack = PageStack(os.path.join(app().data_dir, "import_pages"))
        try:
            extra = stack.add(paths)
        except (OmrError, OSError) as exc:
            confirm(tr("Import impossible"), str(exc), [("OK", None, True)])
            return
        finally:
            self._clean()

        def add(paths, message, then):
            """Suite d'un ajout ; sans photo ni message, il a été annulé."""
            if paths:
                then(paths)
                self._clean()
            elif message:
                confirm(tr("Ajout impossible"), message, [("OK", None, True)])

        def pick(then):
            files.pick_import(self._import_dir(), lambda p, _name, m: add(p, m, then))

        def shoot(then):
            files.scan(self._import_dir(), lambda p, m: add(p, m, then))

        PagesDialog(stack, pick, shoot if files.can_scan() else None,
                    lambda pages: self._name_photos(pages, stack.clear), stack.clear).open()
        if extra:
            confirm(tr("Trop de pages"), tr("Seules les {n} premières photos sont gardées.",
                                            n=len(stack.pages)), [("OK", None, True)])

    def _name_photos(self, paths, clean):
        pages = trn("{n} page à convertir.", "{n} pages à convertir.", len(paths))
        ask_text(tr("Nom de la partition"), pages, "",
                 lambda title: self._import_photos(paths, title, clean), ok_label=tr("Convertir"),
                 cancel_label=tr("Annuler l'import"),
                 on_cancel=clean, hint=tr(NAME_HINT),
                 missing=tr("Donnez un nom à la partition."))

    def _import_photos(self, paths, title, clean):
        a = app()
        try:
            score_id = a.library.add_photos(paths, title)
        except (OmrError, OSError) as exc:
            confirm(tr("Import impossible"), str(exc), [("OK", None, True)])
            return
        finally:
            clean()
        a.start_conversion(score_id)
        self.refresh()

    def _rename(self, row):
        """Le nom se change dans la carte, sans quitter la liste des yeux : elle ne défile que de ce
        qu'il faut pour que le clavier du téléphone (moitié basse de l'écran) ne cache pas le nom."""
        card = self._cards.get(row["id"])
        if card is None or self._field:
            return
        c, scroll = self.content, self.scroll
        padding, scroll_y = list(c.padding), scroll.scroll_y

        def done(title):
            self._field = None
            Animation.cancel_all(scroll, "scroll_y")
            if title:
                app().library.rename(row["id"], title)
            c.padding = padding
            scroll.scroll_y = scroll_y
            self.refresh()

        line = card.line
        before, top = line.height, line.to_window(0, line.top)[1]
        self._field = line.edit(done)
        missing = Window.height * 0.5 - (top - line.height)
        if missing > 0:
            hidden = c.height + line.height - before - scroll.height  # hauteur hors de l'écran
            above = (1 - scroll_y) * max(0, c.height - scroll.height)  # part au-dessus
            room = max(0, above + missing - hidden)  # de quoi défiler jusque-là
            hidden += room
            c.padding = (*padding[:3], padding[3] + room)
            scroll.scroll_y = 1 - above / hidden
            Animation(scroll_y=1 - (above + missing) / hidden, d=0.2, t="out_quad").start(scroll)

    def _import_musicxml(self, path, name):
        a = app()
        try:
            score_id = a.library.import_musicxml(path, filename=name)
        except (ScoreError, OSError) as exc:
            confirm(tr("Import impossible"), labelled(name or tr('Ce fichier'), str(exc)), [("OK", None, True)])
            return
        finally:
            self._clean()
        self.refresh()
        a.open_score(score_id)
