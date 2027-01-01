"""Catalogue : morceaux livrés avec l'appli, par type ou par niveau, recherche, et leurs sources."""
from __future__ import annotations

from kivy.clock import Clock
from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget

from ...core.catalogue import KINDS, LEVELS
from ...core.difficulty import NAMES
from ...core.i18n import tr, trn
from ...core.library import EXAMPLE
from ...core.musicxml import ScoreError
from .. import theme
from ..text_field import TextField
from ..widgets import AppButton, Card, Segmented, app, confirm, secondary
from .base import ScrollScreen, label, section
from .pieces import choose_use, open_book


class LevelMark(BoxLayout):
    """Niveau d'un morceau : petite jauge à quatre barres, puis son nom et ``detail``. Gris et sans
    fond, pour ne pas passer pour l'avancement du morceau. ``title`` : en tête d'une rubrique."""

    def __init__(self, level, text=None, detail="", title=False, **kw):
        super().__init__(size_hint_y=None, height=dp(20), spacing=dp(8), **kw)
        self.level = level
        self.gauge = Widget(size_hint_x=None, width=dp(18))
        self.gauge.bind(pos=self._draw, size=self._draw)
        self.add_widget(self.gauge)
        self.add_widget(label(" · ".join(filter(None, (text or NAMES[level], detail))), size="13sp",
                              color=theme.INK if title else theme.MUTED, bold=title,
                              height=dp(20), shorten=True, shorten_from="right"))

    def _draw(self, gauge, *_):
        gauge.canvas.clear()
        bottom = gauge.center_y - dp(6)
        with gauge.canvas:
            for k in range(len(NAMES)):
                Color(*(theme.INK if k < self.level else theme.BORDER))
                RoundedRectangle(pos=(gauge.x + dp(4.8) * k, bottom), size=(dp(3.4), dp(3 + 3 * k)),
                                 radius=[dp(1)])


class LinkCard(ButtonBehavior, Card):
    """Titre, ligne de détail et chevron. ``note`` : ligne en couleur, sous le détail."""

    def __init__(self, title, detail, on_open, detail_color=None, note=None, **kw):
        super().__init__(**kw)
        self.on_open = on_open
        self.spacing = dp(4)
        head = BoxLayout(size_hint_y=None, height=dp(24))
        head.add_widget(label(title, size="16sp", bold=True, height=dp(24), shorten=True,
                              shorten_from="right"))
        head.add_widget(Label(text="\u203A", color=theme.FAINT, font_size="24sp",
                              size_hint_x=None, width=dp(20)))
        self.add_widget(head)
        self.add_widget(label(detail, size="13sp", color=detail_color or theme.MUTED))
        if note:
            self.add_widget(label(note, size="13sp", bold=True, color=theme.ACCENT))

    def on_press(self):
        self.bg = theme.ACCENT_SOFT

    def on_release(self):
        self.bg = theme.CARD
        self.on_open()

    def on_touch_up(self, touch):
        self.bg = theme.CARD
        return super().on_touch_up(touch)


class Filling:
    """Remplit une colonne en plusieurs fois : le haut tout de suite, la suite pendant que l'on
    regarde. Une centaine de cartes d'un coup bloquerait l'écran d'un téléphone."""

    FIRST = 10
    NEXT = 4

    def __init__(self, column):
        self.column = column
        self._left = iter(())
        self._event = None

    def show(self, builders):
        """``builders`` : fonctions qui créent chacune un élément de la colonne."""
        self.stop()
        self.column.clear_widgets()
        self._left = iter(builders)
        if self._add(self.FIRST):
            self._event = Clock.schedule_interval(lambda _dt: self._add(self.NEXT), 0)

    def _add(self, count):
        """Faux quand tout est là, ce qui arrête aussi l'horloge."""
        for _ in range(count):
            build = next(self._left, None)
            if build is None:
                return False
            self.column.add_widget(build())
        return True

    def stop(self):
        if self._event:
            self._event.cancel()
            self._event = None


def count_of(pieces) -> str:
    return trn("{n} morceau", "{n} morceaux", len(pieces))


def level_head(level):
    head = BoxLayout(size_hint_y=None, height=dp(30))
    head.add_widget(LevelMark(level, LEVELS[level], title=True, pos_hint={"center_y": 0.5}))
    return head


class PieceCards:
    """Cartes des morceaux du catalogue, avec ce que l'utilisateur en a déjà fait."""

    def __init__(self):
        a = app()
        self.learning = {p["score_id"] for p in open_book().pieces()}
        self.opened = a.catalogue.in_library(a.library)

    def state(self):
        """Change quand une carte n'est plus à jour."""
        return self.learning, self.opened

    def by_level(self, pieces):
        """Éléments pour ``Filling`` : ``pieces``, rangés sous le nom de leur niveau."""
        for level in LEVELS:
            group = [p for p in pieces if p["level"] == level]
            if group:
                yield lambda level=level: level_head(level)
            for piece in group:
                yield lambda p=piece: self.card(p)

    def by_kind(self, pieces):
        for kind, name in KINDS.items():
            group = [p for p in pieces if p["kind"] == kind]
            if group:
                yield lambda name=name: section(name)
            for piece in group:
                yield lambda p=piece: self.card(p)

    def card(self, piece):
        detail = (tr(piece["composer"]) + " · "
                  + trn("{n} mesure", "{n} mesures", piece["measures"]))
        score_id = self.opened.get(piece["id"])
        learning = score_id in self.learning
        if score_id is not None and not learning:
            detail += "\n" + tr("Déjà ouvert")
        return LinkCard(tr(piece["title"]), detail,
                        lambda: choose_use(tr(piece["title"]), lambda: find_score(piece)),
                        note=tr("En cours") if learning else None)


def find_score(piece):
    """Partition du morceau, copiée dans la bibliothèque la première fois."""
    a = app()
    try:
        return a.catalogue.open(a.library, piece)
    except (ScoreError, OSError) as exc:
        confirm(tr("Ouverture impossible"), f"{tr(piece['title'])} : {exc}", [("OK", None, True)])
        return None


class CatalogueScreen(ScrollScreen):
    """Recherche, et rayons par type ou par niveau."""

    title = "Catalogue"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.set_footer(secondary(tr("Sources et droits"), lambda: app().go("catalogue_sources"),
                                  height=dp(48), icon="info"))
        self.field = TextField(hint_text=tr("Titre, compositeur ou type"), multiline=False,
                               size_hint_y=None, height=dp(48), hint_text_color=theme.FAINT,
                               font_size="16sp",
                               padding=(dp(12), dp(13)), background_normal="", background_active="",
                               background_color=(0, 0, 0, 0), foreground_color=theme.INK,
                               cursor_color=theme.ACCENT)
        box = Card(padding=0)  # mêmes coins arrondis que les morceaux
        box.add_widget(self.field)
        self.erase = AppButton(text="\u00D7", font_size="24sp", bg=theme.CARD, fg=theme.MUTED,
                               size_hint=(None, None), size=(dp(48), dp(48)))
        self.erase.bind(on_release=lambda *_: self.clear())
        self.bar = BoxLayout(size_hint_y=None, height=dp(60), spacing=dp(6),
                             padding=(dp(16), dp(4), dp(16), dp(8)))
        self.bar.add_widget(box)
        self.topbar.parent.add_widget(self.bar, index=2)  # fixe, sous le titre
        self.order = Segmented(options=[("kind", tr("Par type")), ("level", tr("Par niveau"))],
                               value="kind")
        self.order.bind(value=lambda *_: self.refresh())
        self._filling = Filling(self.content)
        self._search = Clock.create_trigger(lambda _dt: self._restart(), 0.25)
        self.field.bind(text=self._typed)
        self._shown = None  # ce que la colonne affiche, pour ne pas la refaire au retour

    def on_pre_enter(self, *_):
        self.refresh()

    def on_leave(self, *_):
        self.field.focus = False

    def ask_leave(self):
        """Retour pendant une recherche : revient aux rayons."""
        if not self.field.text:
            return False
        self.clear()
        return True

    def clear(self):
        self.field.text = ""
        self.field.focus = False
        self._search.cancel()
        self._restart()

    def _typed(self, _field, text):
        if text and not self.erase.parent:
            self.bar.add_widget(self.erase)
        elif not text and self.erase.parent:
            self.bar.remove_widget(self.erase)
        self._search()

    def _restart(self):
        self.refresh()
        self.scroll.scroll_y = 1

    def refresh(self):
        cards = PieceCards()
        text = self.field.text.strip()
        now = text, self.order.value, cards.state()
        if now == self._shown:
            return
        self._shown = now
        self._filling.show(self._results(text, cards) if text else self._shelves(cards))

    def _results(self, text, cards):
        pieces = app().catalogue.search(text)
        yield lambda: label(count_of(pieces) if pieces else
                            tr("Aucun morceau trouvé. Essayez un seul mot, ou le nom du compositeur."),
                            size="14sp", color=theme.MUTED)
        yield from cards.by_level(pieces)

    def _shelves(self, cards):
        yield lambda: self.order
        catalogue = app().catalogue
        names, shelves = ((KINDS, catalogue.by_kind()) if self.order.value == "kind"
                          else (LEVELS, catalogue.by_level()))
        for key, pieces in shelves:
            yield lambda key=key, pieces=pieces: LinkCard(
                names[key], count_of(pieces), lambda: self._open(key))
        examples = [r for r in app().library.split_scores()[1] if r["origin"].startswith(EXAMPLE)]
        if examples:
            yield lambda: section(tr("Exemple"))
        for row in examples:
            yield lambda r=row: LinkCard(
                r["title"], trn("{n} mesure", "{n} mesures", r["measures"]),
                lambda: choose_use(r["title"], lambda: r["id"]),
                note=tr("En cours") if r["id"] in cards.learning else None)

    def _open(self, key):
        app().sm.get_screen("catalogue_shelf").open(self.order.value, key)
        app().go("catalogue_shelf")


class CatalogueShelfScreen(ScrollScreen):
    """Un rayon du catalogue : un type, rangé par niveau, ou un niveau, rangé par type."""

    title = "Catalogue"

    def __init__(self, **kw):
        super().__init__(**kw)
        self._filling = Filling(self.content)
        self._shelf = self._shown = None

    def open(self, order, key):
        self._shelf = order, key
        self._shown = None
        self.topbar.title = (KINDS if order == "kind" else LEVELS)[key]
        self.scroll.scroll_y = 1

    def on_pre_enter(self, *_):
        cards = PieceCards()
        if self._shelf is None or cards.state() == self._shown:
            return
        self._shown = cards.state()
        order, key = self._shelf
        pieces = [p for p in app().catalogue.pieces if p[order] == key]
        self._filling.show(cards.by_level(pieces) if order == "kind" else cards.by_kind(pieces))


class CatalogueSourcesScreen(ScrollScreen):
    title = "Sources et droits"

    def __init__(self, **kw):
        super().__init__(**kw)
        self._filling = Filling(self.content)

    def on_pre_enter(self, *_):
        self._filling.show(self._cards())

    def on_leave(self, *_):
        self._filling.stop()

    def _cards(self):
        yield lambda: label(
            tr("Tous ces morceaux sont dans le domaine public. Les pièces du répertoire ont été "
               "recopiées par les bénévoles du projet Mutopia (mutopiaproject.org), qui ont placé "
               "leurs fichiers dans le domaine public (CC0). Les airs les plus simples, chansons et "
               "Noël surtout, ont été arrangés pour cette appli.\n\nLes nuances, les ornements et "
               "les doigtés ne sont pas affichés."), size="14sp", color=theme.MUTED)
        for kind, pieces in app().catalogue.by_kind():
            yield lambda kind=kind: section(KINDS[kind])
            for piece in pieces:
                yield lambda p=piece: self._card(p)

    @staticmethod
    def _card(piece):
        card = Card(spacing=dp(4))
        card.add_widget(label(tr(piece["title"]), size="15sp", bold=True))
        lines = [tr(piece["composer"])]
        if piece.get("url"):
            who = piece["typesetter"]
            lines.append("Mutopia" + (", " + tr("copie de {who}", who=who) if who != "Anonymous" else ""))
            if piece.get("edition"):
                lines.append(tr("Édition d'origine : {edition}", edition=tr(piece["edition"])))
            lines.append(piece["url"].split("//www.")[1])
        else:
            lines.append(tr(piece["source"]))
        card.add_widget(label("\n".join(lines), size="13sp", color=theme.MUTED))
        return card
