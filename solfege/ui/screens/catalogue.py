"""Catalogue : morceaux livrés avec l'appli, classés par niveau, et leurs sources."""
from __future__ import annotations

from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget

from ...core.catalogue import LEVELS
from ...core.difficulty import NAMES
from ...core.i18n import tr, trn
from ...core.library import EXAMPLE
from ...core.musicxml import ScoreError
from .. import theme
from ..widgets import Card, app, confirm, secondary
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


class CatalogueScreen(ScrollScreen):
    title = "Catalogue"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.set_footer(secondary(tr("Sources et droits"), lambda: app().go("catalogue_sources"),
                                  height=dp(48), icon="info"))

    def on_pre_enter(self, *_):
        a = app()
        c = self.content
        c.clear_widgets()
        learning = {p["score_id"] for p in open_book().pieces()}
        opened = a.catalogue.in_library(a.library)
        for level, pieces in a.catalogue.by_level():
            head = BoxLayout(size_hint_y=None, height=dp(30))
            head.add_widget(LevelMark(level, LEVELS[level], title=True, pos_hint={"center_y": 0.5}))
            c.add_widget(head)
            for piece in pieces:
                detail = (tr(piece["composer"]) + " · "
                          + trn("{n} mesure", "{n} mesures", piece["measures"]))
                score_id = opened.get(piece["id"])
                if score_id is not None and score_id not in learning:
                    detail += "\n" + tr("Déjà ouvert")
                c.add_widget(LinkCard(
                    tr(piece["title"]), detail,
                    lambda p=piece: choose_use(tr(p["title"]), lambda: self._find(p)),
                    note=tr("En cours") if score_id in learning else None))
        examples = [r for r in a.library.split_scores()[1] if r["origin"].startswith(EXAMPLE)]
        if examples:
            c.add_widget(section(tr("Exemple")))
        for row in examples:
            c.add_widget(LinkCard(
                row["title"], trn("{n} mesure", "{n} mesures", row["measures"]),
                lambda r=row: choose_use(r["title"], lambda: r["id"]),
                note=tr("En cours") if row["id"] in learning else None))

    def _find(self, piece):
        """Partition du morceau, copiée dans la bibliothèque la première fois."""
        a = app()
        try:
            return a.catalogue.open(a.library, piece)
        except (ScoreError, OSError) as exc:
            confirm(tr("Ouverture impossible"), f"{piece['title']} : {exc}", [("OK", None, True)])
            return None


class CatalogueSourcesScreen(ScrollScreen):
    title = "Sources et droits"

    def on_pre_enter(self, *_):
        c = self.content
        c.clear_widgets()
        c.add_widget(label(
            tr("Tous ces morceaux sont dans le domaine public. Les pièces du répertoire ont été "
               "recopiées par les bénévoles du projet Mutopia (mutopiaproject.org), qui ont placé "
               "leurs fichiers dans le domaine public (CC0). Les airs « Premiers pas » ont été "
               "arrangés pour cette appli.\n\nLes nuances, les ornements et les doigtés ne sont pas "
               "affichés."), size="14sp", color=theme.MUTED))
        for _level, pieces in app().catalogue.by_level():
            for piece in pieces:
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
                c.add_widget(card)
