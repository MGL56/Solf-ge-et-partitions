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
from kivy.graphics import Color, Ellipse, Line, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget

from ...core import edition
from ...core import library as lib
from ...core.i18n import Table, labelled, lower_first, tr, trn
from ...core.musicxml import ScoreError
from ...core.omr_client import OmrError
from ...core.page_reader import DOWNLOAD_MB
from ...core.page_stack import PageStack
from ...core.pieces import (
    HAND_TITLES, STATUS_TITLES, draft_id, draft_tracks, is_due, next_track, progress,
)
from ...core.practice import due_text
from ...platform import files
from .. import theme
from ..pages_dialog import PagesDialog
from ..server_dialog import open_server_settings
from ..widgets import (
    NAME_HINT, BusyBar, GearButton, LevelBar, ModeIcon, NameField, app,
    ask_text, confirm, primary, scroll_page, secondary,
)
from .base import ScrollScreen, label
from .catalogue import LevelMark
from .pieces import (
    WHOLE, PassageGrid, TapCard, ask_source, ask_split, chevron, choose, open_book,
    passage_title, play_piece, print_score, text_column,
)

STATUS_TEXT = Table({
    lib.UPLOADING: "Envoi au serveur…",
    lib.QUEUED: "En attente sur le serveur",
    lib.CONVERTING: "Reconnaissance en cours (de 30 s à quelques minutes par page)…",
})


class NameLine(BoxLayout):
    """Nom d'une partition, modifiable sur place."""

    def __init__(self, row, **label_kw):
        super().__init__(size_hint_y=None, height=dp(24))
        self.row = row
        self.name = label(row["title"], size="16sp", bold=True, pos_hint={"center_y": 0.5},
                          **label_kw)
        self.name.bind(height=lambda _w, h: setattr(self, "height", max(dp(24), h)))
        self.add_widget(self.name)

    def edit(self, on_done):
        """Remplace le nom par un champ de saisie, que l'écran retire en refaisant la liste."""
        field = NameField(self.row["title"], on_done, pos_hint={"center_y": 0.5})
        self.remove_widget(self.name)
        self.add_widget(field)
        self.height = field.height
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


class DotsButton(ButtonBehavior, Widget):
    """Menu « ••• » d'une carte."""

    def __init__(self, **kw):
        super().__init__(size_hint=(None, None), size=(dp(44), dp(44)),
                         pos_hint={"center_y": 0.5}, **kw)
        self.bind(pos=self._draw, size=self._draw, state=self._draw)

    def _draw(self, *_):
        cx, cy, r = self.center_x, self.center_y, dp(1.8)
        self.canvas.clear()
        with self.canvas:
            if self.state == "down":
                Color(*theme.with_alpha(theme.INK, 0.08))
                Ellipse(pos=(cx - dp(18), cy - dp(18)), size=(dp(36), dp(36)))
            Color(*theme.INK)
            for dx in (-dp(6.5), 0, dp(6.5)):
                Ellipse(pos=(cx + dx - r, cy - r), size=(2 * r, 2 * r))


class PieceCard(TapCard):
    """Morceau de la liste. Repliée, la carte dit s'il est en cours ; dépliée (``on_menu`` donné),
    elle a un menu et reçoit le détail du morceau."""

    def __init__(self, row, on_tap, opened=False, on_menu=None, level=None, detail="",
                 detail_color=None, state=(), **kw):
        super().__init__(on_tap, **kw)
        self.line = NameLine(row)
        head = BoxLayout(size_hint_y=None, spacing=dp(8))
        head.bind(minimum_height=head.setter("height"))
        details = (LevelMark(level, detail=detail) if level else
                   label(detail, size="13sp", color=detail_color or theme.MUTED))
        head.add_widget(text_column(self.line, details, *state))
        if on_menu:
            self.menu = DotsButton()
            self.menu.bind(on_release=lambda *_: on_menu())
            head.add_widget(self.menu)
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


class ChoicePanel(BoxLayout):
    """En haut d'un morceau déplié : ce qui est choisi, et ce que l'on peut en faire. Sa hauteur ne
    change pas d'un choix à l'autre.
    ``action`` : ``(texte, icône, fonction)`` du bouton principal."""

    def __init__(self, name, info, advised, listen, action, **kw):
        super().__init__(orientation="vertical", size_hint_y=None, spacing=dp(8),
                         padding=(dp(10), dp(8), dp(10), dp(10)), **kw)
        self.bind(minimum_height=self.setter("height"), pos=self._draw, size=self._draw)
        if advised:
            info = tr("Étape conseillée") + " · " + lower_first(info)
        self.add_widget(text_column(
            label(name, size="15sp", bold=True, height=dp(22), shorten=True, shorten_from="right"),
            label(info, size="13sp", color=theme.ACCENT if advised else theme.MUTED, height=dp(18),
                  shorten=True, shorten_from="right")))
        row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        row.add_widget(secondary(tr("Écouter"), listen, icon="sound", height=dp(48)))
        text, icon, start = action
        row.add_widget(primary(text, start, icon=icon, height=dp(48)))
        self.add_widget(row)

    def on_touch_down(self, touch):
        # À côté des boutons, un appui ne replie pas la carte.
        return super().on_touch_down(touch) or self.collide_point(*touch.pos)

    def _draw(self, *_):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*theme.ACCENT_SOFT)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(12)])


class PinnedPanel(BoxLayout):
    """Copie du panneau d'un long morceau, posée en haut de la liste quand l'original a défilé."""

    def __init__(self, **kw):
        super().__init__(orientation="vertical", size_hint=(None, None), spacing=dp(4),
                         padding=(dp(32), dp(4), dp(32), dp(8)), **kw)
        self.bind(minimum_height=self.setter("height"), pos=self._draw, size=self._draw)

    def fill(self, title, panel):
        self.clear_widgets()
        self.add_widget(label(title, size="16sp", bold=True, height=dp(24), shorten=True,
                              shorten_from="right"))
        self.add_widget(panel)

    def on_touch_down(self, touch):  # rien ne passe à la liste, dessous
        return super().on_touch_down(touch) or self.collide_point(*touch.pos)

    def _draw(self, *_):
        x, w = self.x + dp(16), self.width - dp(32)
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*theme.CARD)
            Rectangle(pos=(x, self.y), size=(w, self.height))
            Color(*theme.BORDER)
            Line(points=(x, self.y, x + w, self.y), width=dp(0.5))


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
        tiles = BoxLayout(size_hint_y=None, spacing=dp(8))
        tiles.bind(minimum_height=tiles.setter("height"))
        tiles.add_widget(self.catalogue_link)
        tiles.add_widget(self.add_button)
        self.footer.padding = (dp(16), dp(8), dp(16), dp(12))
        self.footer.bind(minimum_height=self.footer.setter("height"))
        self.footer.add_widget(tiles)
        self._tour = {}
        self._cards = {}
        self._field = None  # nom en cours de saisie
        self._opened = None  # morceau déplié
        self._choice = None  # case choisie dans ce morceau ; None : l'étape conseillée
        self._grid = None  # sa grille de passages
        self._slot = None  # place du panneau, en haut de sa carte
        self._show_panel = None  # montre ce que l'on peut faire de la case choisie
        self._pinned = PinnedPanel()
        self._pin_soon = Clock.create_trigger(self._pin, 0)
        self.scroll.bind(scroll_y=lambda *_: self._pin(), pos=self._pin_soon, size=self._pin_soon)
        self.content.bind(height=self._pin_soon)

    def open(self, score_id):
        """Déplie ce morceau à l'arrivée sur l'écran."""
        self._opened, self._choice = score_id, None
        if app().sm.current == self.name:
            self.refresh()
        self._place_soon(score_id)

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
        self._grid = self._slot = self._show_panel = None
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
        if self._opened not in self._cards:  # retiré ou supprimé entre-temps
            self._opened = None
        if self._show_panel:
            self._show_panel()
        self._pin_soon()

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
        opened = self._opened == score_id
        # L'état a sa ligne et sa barre ; un morceau pas commencé n'en a pas. Dépliée, la carte
        # montre cette barre sur la ligne « Tout le morceau ».
        state = [label(text, size="13sp", bold=True, color=color, height=dp(22))]
        if not opened:
            state.append(LevelBar(value=share, color=color, height=dp(6)))
        row = app().library.get(score_id) or {}
        measures = row.get("measures")
        measures = trn("{n} mesure", "{n} mesures", measures) if measures else ""
        entry = {"id": score_id, "title": piece["title"], "status": lib.READY}
        card = PieceCard(entry, lambda: self._toggle(score_id), opened,
                         (lambda: self._menu(entry, True)) if opened else None,
                         row.get("level") or self._provided_levels().get(score_id),
                         measures, state=state)
        if opened:
            score = app().load_score(score_id)
            self._add_detail(card, PassageGrid(tracks, target, score, self._choose))
            self._show_panel = lambda: self._passage_panel(score_id, tracks, score, measures, today)
        return card

    def _add_detail(self, card, grid):
        """Contenu d'une carte dépliée : le panneau, à une place fixe, puis les passages."""
        self._grid = grid
        self._slot = BoxLayout(size_hint_y=None)
        self._slot.bind(minimum_height=self._slot.setter("height"))
        card.add_widget(self._slot)
        card.add_widget(grid)

    def _choose(self, choice):
        self._choice = choice
        self._show_panel()

    def _show(self, choice, *panel):
        """Marque la case choisie et remplit le panneau (et sa copie épinglée)."""
        self._grid.show(choice)
        self._slot.clear_widgets()
        self._slot.add_widget(ChoicePanel(*panel))
        self._pinned.fill(self._cards[self._opened].line.row["title"], ChoicePanel(*panel))

    def _passage_panel(self, score_id, tracks, score, measures, today):
        a = app()
        best = next_track(tracks, today)
        advised = (best["id"], best["hand"]) if best else None
        if self._choice not in self._grid.cells:
            # Le morceau vient de commencer : même passage, désormais enregistré. Sinon rien n'est
            # choisi, ou le passage a été supprimé.
            self._choice = next(((t["id"], t["hand"]) for t in tracks
                                 if (draft_id(t["first"]), t["hand"]) == self._choice), None)
        choice = self._choice or advised or WHOLE
        if choice == WHOLE:
            self._show(choice, tr("Tout le morceau"), measures, False,
                       lambda: a.open_score(score_id),
                       (tr("Jouer"), "piano", lambda: play_piece(score_id)))
            return
        t = next(t for t in tracks if (t["id"], t["hand"]) == choice)
        info = STATUS_TITLES[t["status"]] + (f" · {t['bpm']} bpm" if t["bpm"] else "")
        if t["due"]:
            due = due_text(t["due"], today)
            # L'étape conseillée est annoncée à part : la révision suffit, pour tenir sur la ligne.
            info = due if choice == advised else f"{info} · {due}"
        name = passage_title(t, score) + " \u00b7 " + lower_first(HAND_TITLES[t["hand"]])
        draft = t if t["id"] < 0 else None
        self._show(choice, name, info, choice == advised,
                   lambda: a.open_passage(*choice, listen=True, draft=draft),
                   (tr("Travailler"), "play", lambda: a.open_passage(*choice, draft=draft)))

    def _menu(self, row, learning):
        """Ce qui concerne le morceau entier et sert moins souvent."""
        a, score_id = app(), row["id"]
        choices = [("write", tr("Renommer"), tr("Changer le nom du morceau"), lambda: self._rename(row)),
                   ("print", tr("Imprimer"), tr("Sur papier, ou dans un fichier PDF"),
                    lambda: print_score(score_id))]
        if a.library.is_composed(score_id):
            choices.append(("notes", tr("Continuer à écrire"), tr("Ajouter ou corriger des notes"),
                            lambda: a.continue_composition(score_id)))
        if learning:
            choices.append(("options", tr("Réglages du morceau"),
                            tr("Tempo visé, passages, ne plus l'apprendre"),
                            lambda: a.open_piece_settings(score_id)))
        else:
            choices.append(("options", tr("Découper en passages"), tr("Choisir leur longueur"),
                            lambda: ask_split(score_id, self.refresh)))
        choose(row["title"], choices)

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
            length = trn("{n} mesure", "{n} mesures", row["measures"]) if row.get("measures") else tr("Prête")
            parts = [length]
            if app().library.is_composed(score_id):
                parts.insert(0, tr("Écrite par vous"))
            if row.get("has_mscz"):
                parts.append(tr("fichier .mscz"))
            if row.get("has_audio"):
                parts.append("audio")
            opened = self._opened == score_id
            if not opened:  # dépliée, la carte laisse la place au menu
                parts.append(lib.added_on(row))
            card = PieceCard(row, lambda: self._toggle(score_id), opened,
                             (lambda: self._menu(row, False)) if opened else None,
                             row["level"], " · ".join(parts))
            if opened:
                # Mêmes cases que pour un morceau commencé, toutes vides.
                score = app().load_score(score_id)
                tracks = draft_tracks(score_id, score) if score else []
                self._add_detail(card, PassageGrid(tracks, 0, score, self._choose))
                self._show_panel = lambda: self._passage_panel(score_id, tracks, score, length,
                                                               date.today())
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
        card = PieceCard(row, lambda: self._open(row), detail=text, detail_color=color)
        if status in STATUS_TEXT:
            part = app().library.fractions.get(score_id)
            card.add_widget(BusyBar(height=dp(6)) if part is None
                            else LevelBar(value=part, height=dp(6)))
        return card

    def _toggle(self, score_id):
        """Déplie une carte (une seule à la fois) ou la replie, sans qu'elle bouge à l'écran, sauf
        pour montrer ce qui vient de se déplier."""
        if self._field:
            return
        top = self._cards[score_id].to_window(0, self._cards[score_id].top)[1]
        self._opened = None if self._opened == score_id else score_id
        self._choice = None
        self.refresh()
        self._place_soon(score_id, top)

    def _place_soon(self, score_id, top=0, seen=None, tries=60):
        """Place la carte à l'image suivante, puis encore tant que l'écran n'a pas fini de prendre
        sa taille (première arrivée sur l'écran)."""
        def step(*_):
            self._place(score_id, top)
            state = (*self.scroll.size, self.content.height)
            unsized = self.manager is not None and self.size != self.manager.size
            if (state != seen or unsized) and tries:
                self._place_soon(score_id, top, state, tries - 1)

        Clock.schedule_once(step, 0)

    def _place(self, score_id, top=0):
        """Défile pour garder le haut de la carte à ``top``, ou plus haut s'il faut la montrer."""
        scroll, c = self.scroll, self.content
        card = self._cards.get(score_id)
        if card is None:
            scroll_page(scroll, 0)
            return
        bottom, ceiling = scroll.to_window(0, scroll.y)[1], scroll.to_window(0, scroll.top)[1]
        wanted = min(ceiling - dp(4), max(top, bottom + card.height + dp(8)))
        above = c.top - card.top  # du haut de la liste au haut de la carte
        scroll_page(scroll, above - (ceiling - wanted))
        if self._opened == score_id and self._grid:
            self._show_choice()

    def _top_of(self, widget):
        """Distance du haut de la liste visible au haut de ``widget``, selon le défilement."""
        scroll, c = self.scroll, self.content
        return c.top - widget.top - (1 - scroll.scroll_y) * max(0, c.height - scroll.height)

    def _show_choice(self):
        """Défile, s'il le faut, pour voir la case choisie sous le panneau."""
        scroll, cell = self.scroll, self._grid.cells[self._grid.choice]
        top = self._top_of(cell)
        if top + cell.height + dp(12) > scroll.height:
            scroll_page(scroll, self.content.top - cell.top + cell.height + dp(12) - scroll.height)

    def _pin(self, *_):
        """Épingle le panneau quand il passe au-dessus de la liste, tant que sa carte est visible."""
        bar, scroll = self._pinned, self.scroll
        bar.width, bar.x, bar.top = scroll.width, scroll.x, scroll.top
        shown = False
        if self._slot:
            card = self._cards[self._opened]
            # Même place que l'original à ce moment-là : il ne saute pas.
            shown = (self._top_of(self._slot) < bar.height - bar.padding[3] - self._slot.height
                     and self._top_of(card) + card.height > bar.height)
        if shown and bar.parent is None:
            self.add_widget(bar)
        elif not shown and bar.parent:
            self.remove_widget(bar)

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
