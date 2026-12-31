"""Rubrique « Morceaux » : une seule liste de cartes à déplier, les morceaux en cours puis les autres
partitions de l'utilisateur (celles fournies avec l'appli sont dans catalogue.py). Import par un seul bouton (photo prise sur place, ou fichier PDF, photo ou MusicXML ; photos
et PDF sont convertis sur le téléphone ou par un serveur), suivi des conversions, ouverture d'une partition."""
from __future__ import annotations

import os
import shutil
from datetime import date

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Line
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget

from ...core import edition
from ...core import library as lib
from ...core.i18n import Table, labelled, tr, trn
from ...core.musicxml import ScoreError
from ...core.omr_client import OmrError
from ...core.page_reader import DOWNLOAD_MB
from ...core.page_stack import PageStack
from ...core.pieces import is_due, next_track, progress
from ...platform import files
from .. import theme
from ..pages_dialog import PagesDialog
from ..server_dialog import open_server_settings
from ..widgets import (
    NAME_HINT, BusyBar, GearButton, LevelBar, ModeIcon, NameField, PencilButton, app,
    ask_text, confirm, primary, secondary,
)
from .base import ScrollScreen, label
from .catalogue import LevelMark
from .pieces import (
    TapCard, ask_source, chevron, choose, learn, open_book, passage_lines, play_piece, print_score,
    text_column,
)

STATUS_TEXT = Table({
    lib.UPLOADING: "Envoi au serveur…",
    lib.QUEUED: "En attente sur le serveur",
    lib.CONVERTING: "Reconnaissance en cours (de 30 s à quelques minutes par page)…",
})


class NameLine(BoxLayout):
    """Nom d'une partition et crayon qui le rend modifiable sur place."""

    def __init__(self, row, on_rename, pencil=True, **label_kw):
        super().__init__(size_hint_y=None, height=dp(24))
        self.row = row
        self.name = label(row["title"], size="16sp", bold=True, pos_hint={"center_y": 0.5},
                          **label_kw)
        self.name.bind(height=lambda _w, h: setattr(self, "height", max(dp(24), h)))
        self.add_widget(self.name)
        self.pencil = PencilButton(color=theme.MUTED)
        self.pencil.bind(on_release=lambda *_: on_rename(row))
        if pencil:
            self.add_widget(self.pencil)

    def edit(self, on_done):
        """Remplace le nom par un champ de saisie, que l'écran retire en refaisant la liste."""
        field = NameField(self.row["title"], on_done, pos_hint={"center_y": 0.5})
        self.remove_widget(self.name)
        self.add_widget(field, index=len(self.children))
        self.height = field.height
        self.pencil.active = True
        return field


class Arrow(Widget):
    """Flèche d'une carte : vers le bas repliée, vers le haut dépliée."""

    def __init__(self, up, **kw):
        super().__init__(size_hint=(None, None), size=(dp(20), dp(24)),
                         pos_hint={"center_y": 0.5}, **kw)
        self.up = up
        self.bind(pos=self._draw, size=self._draw)

    def _draw(self, *_):
        x, y, w = self.center_x, self.center_y, dp(5)
        h = dp(2.5) if self.up else -dp(2.5)
        self.canvas.clear()
        with self.canvas:
            Color(*theme.MUTED)
            Line(points=(x - w, y - h, x, y + h, x + w, y - h), width=dp(0.9), cap="round",
                 joint="round")


class PieceCard(TapCard):
    """Morceau de la liste. Repliée, la carte dit s'il est en cours ; dépliée, elle reçoit en plus
    le détail et les boutons (``LibraryScreen._add_buttons``)."""

    def __init__(self, row, on_tap, on_rename, opened=False, level=None, detail="",
                 detail_color=None, state=(), **kw):
        super().__init__(on_tap, **kw)
        self.line = NameLine(row, on_rename, pencil=opened)
        head = BoxLayout(size_hint_y=None, spacing=dp(8))
        head.bind(minimum_height=head.setter("height"))
        details = (LevelMark(level, detail=detail) if level else
                   label(detail, size="13sp", color=detail_color or theme.MUTED))
        head.add_widget(text_column(self.line, details, *state))
        # Une conversion en attente ou ratée n'a rien à déplier : elle ouvre une fenêtre.
        head.add_widget(Arrow(opened) if row["status"] == lib.READY else chevron())
        self.add_widget(head)


class FooterTile(TapCard):
    """Tuile du bas de l'écran : icône, titre et court détail."""

    def __init__(self, icon, title, detail, on_tap, **kw):
        super().__init__(on_tap, orientation="horizontal", padding=(dp(10), dp(12)),
                         spacing=dp(10), **kw)
        self.add_widget(ModeIcon(kind=icon, size=(dp(40), dp(40)), pos_hint={"center_y": 0.5}))
        self.add_widget(text_column(label(title, size="15sp", bold=True),
                                    label(detail, size="13sp", color=theme.MUTED)))


class LibraryScreen(ScrollScreen):
    """Morceaux de l'utilisateur, commencés ou non, et accès au catalogue."""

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
        self._opened = None  # morceau déplié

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
        today = date.today()
        book = open_book()
        pieces = book.pieces()
        mine = a.library.split_scores()[0]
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
        # Les morceaux commencés d'abord, et parmi eux celui à travailler maintenant.
        chosen = book.next(today)
        if chosen:
            pieces.sort(key=lambda p: p["score_id"] != chosen["score_id"])
        for piece in pieces:
            self._add_card("piece", self._piece_card(piece, book.tracks(piece["score_id"]), today))
        learning = {p["score_id"] for p in pieces}
        for row in mine:
            if row["id"] not in learning:
                self._add_card("first", self._score_card(row))

    def _add_card(self, step, card):
        self._cards[card.line.row["id"]] = card
        self._tour.setdefault(step, card)
        self.content.add_widget(card)

    def _piece_card(self, piece, tracks, today):
        """Morceau que l'on apprend."""
        score_id, target = piece["score_id"], piece["target_bpm"]
        share = progress(tracks, target)
        due = sum(1 for t in tracks if is_due(t, today))
        done = share >= 1
        text = (tr("Au tempo") if done else tr("En cours")) + " · " + tr("{n} %", n=int(share * 100))
        if due:
            text += " · " + tr("{n} à revoir", n=due)
        color = theme.GOOD if done else theme.ACCENT
        # L'état a sa ligne et sa barre ; un morceau pas commencé n'en a pas.
        state = (label(text, size="13sp", bold=True, color=color, height=dp(22)),
                 LevelBar(value=share, color=color, height=dp(6)))
        row = app().library.get(score_id) or {}
        measures = row.get("measures")
        opened = self._opened == score_id
        card = PieceCard({"id": score_id, "title": piece["title"], "status": lib.READY},
                         lambda: self._toggle(score_id), self._rename, opened,
                         row.get("level") or self._provided_levels().get(score_id),
                         trn("{n} mesure", "{n} mesures", measures) if measures else "", state=state)
        if opened:
            a = app()
            now = next_track(tracks, today)
            action = None
            if now:
                action = (tr("Continuer") if now["due"] else tr("Commencer"), "play",
                          lambda: a.open_passage(now["id"], now["hand"]))
            self._add_buttons(card, score_id, action, [
                ("list", lambda: a.open_notebook(score_id))],
                passage_lines(tracks, target, a.load_score(score_id), now, today))
        return card

    @staticmethod
    def _provided_levels():
        """Niveau des morceaux du catalogue, par partition ouverte."""
        a = app()
        opened = a.catalogue.in_library(a.library)
        return {opened[p["id"]]: p["level"] for p in a.catalogue.pieces if p["id"] in opened}

    def _score_card(self, row):
        """Partition importée ou écrite, pas encore commencée."""
        status, score_id = row["status"], row["id"]
        if status == lib.READY:
            parts = [trn("{n} mesure", "{n} mesures", row["measures"]) if row.get("measures") else tr("Prête")]
            if app().library.is_composed(score_id):
                parts.insert(0, tr("Écrite par vous"))
            if row.get("has_mscz"):
                parts.append(tr("fichier .mscz"))
            if row.get("has_audio"):
                parts.append("audio")
            parts.append(lib.added_on(row))
            opened = self._opened == score_id
            card = PieceCard(row, lambda: self._toggle(score_id), self._rename, opened,
                             row["level"], " · ".join(parts))
            if opened:
                self._add_buttons(card, score_id, (tr("Apprendre"), "lesson", lambda: learn(score_id)), [])
            return card
        color = theme.ACCENT
        if status == lib.FAILED:
            text, color = tr("Échec : {error}", error=row.get("error") or tr("erreur inconnue")), theme.BAD
        else:
            text = STATUS_TEXT.get(status, status)
            if status == lib.CONVERTING and row.get("progress"):
                text = row["progress"]  # étape en cours, annoncée par le serveur
            elif row.get("progress"):
                text += f" ({row['progress']})"
        card = PieceCard(row, lambda: self._open(row), self._rename, detail=text, detail_color=color)
        if status in STATUS_TEXT:
            part = app().library.fractions.get(score_id)
            card.add_widget(BusyBar(height=dp(6)) if part is None
                            else LevelBar(value=part, height=dp(6)))
        return card

    def _add_buttons(self, card, score_id, action, others, lines=None):
        """Contenu d'une carte dépliée : une ligne de boutons, l'action principale avec son texte et
        les autres en icônes, puis ``lines`` (détail des passages, parfois long). « Jouer » a aussi
        son texte quand il y a la place."""
        a = app()
        icons = [("sound", lambda: a.open_score(score_id)), *others]
        if a.library.is_composed(score_id):
            icons.append(("notes", lambda: a.continue_composition(score_id)))
        icons.append(("print", lambda: print_score(score_id)))
        # Avec cinq icônes, il ne resterait pas la place d'écrire l'action principale.
        named = len(icons) < 3 and bool(action)
        if not named:
            icons.insert(1, ("piano", lambda: play_piece(score_id)))
        apart = len(icons) > 4
        row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        for icon, start in icons:
            row.add_widget(secondary("", start, icon=icon, height=dp(48), size_hint_x=None if action and not apart else 1,
                                     width=dp(48)))
        if action:
            text, icon, start = action
            button = primary(text, start, icon=icon, height=dp(48), font_size="14sp", shorten=True)
            if apart:
                card.add_widget(button)
            else:
                if named:
                    row.add_widget(secondary(tr("Jouer"), lambda: play_piece(score_id), icon="piano",
                                             height=dp(48), font_size="14sp", shorten=True))
                row.add_widget(button)
        card.add_widget(row)
        if lines:
            card.add_widget(lines)

    def _toggle(self, score_id):
        """Déplie une carte (une seule à la fois) ou la replie, sans qu'elle bouge à l'écran, sauf
        pour montrer ce qui vient de se déplier."""
        if self._field:
            return
        scroll, c = self.scroll, self.content
        top = self._cards[score_id].to_window(0, self._cards[score_id].top)[1]
        self._opened = None if self._opened == score_id else score_id
        self.refresh()

        def place(*_):
            card = self._cards.get(score_id)
            hidden = c.height - scroll.height
            if card is None or hidden <= 0:
                scroll.scroll_y = 1
                return
            bottom, ceiling = scroll.to_window(0, scroll.y)[1], scroll.to_window(0, scroll.top)[1]
            wanted = min(ceiling - dp(4), max(top, bottom + card.height + dp(8)))
            above = c.top - card.top  # du haut de la liste au haut de la carte
            scroll.scroll_y = 1 - max(0, min(hidden, above - (ceiling - wanted))) / hidden

        Clock.schedule_once(place, 0)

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
    def _open(self, row):
        """Conversion ratée ou en attente."""
        if row["status"] == lib.FAILED:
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
