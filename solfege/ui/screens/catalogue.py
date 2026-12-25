"""Morceaux à apprendre, livrés avec l'appli et classés par niveau, et leurs sources."""
from __future__ import annotations

from kivy.graphics import Color, Ellipse, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label

from ...core.catalogue import LEVELS
from ...core.difficulty import NAMES
from ...core.library import EXAMPLE
from ...core.musicxml import ScoreError
from .. import theme
from ..widgets import Card, app, confirm, secondary
from .base import ScrollScreen, label, section


LEVEL_COLORS = {1: (theme.GOOD, theme.GOOD_SOFT), 2: (theme.ACCENT, theme.ACCENT_SOFT),
                3: (theme.OCHRE, theme.OCHRE_SOFT), 4: (theme.BAD, theme.BAD_SOFT)}


class LevelTag(Label):
    """Pastille du niveau d'un morceau : point de couleur et nom, sur un fond de même teinte."""

    def __init__(self, level, text=None, **kw):
        self.ink, self.soft = LEVEL_COLORS[level]
        super().__init__(text=text or NAMES[level], color=self.ink, font_size="12sp", bold=True,
                         size_hint=(None, None), height=dp(22), padding=(dp(20), 0, dp(9), 0),
                         pos_hint={"center_y": 0.5}, **kw)
        self.bind(texture_size=lambda w, s: setattr(w, "width", s[0]), pos=self._draw,
                  size=self._draw)

    def _draw(self, *_):
        dot = dp(7)
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*self.soft)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[self.height / 2])
            Color(*self.ink)
            Ellipse(pos=(self.x + dp(8), self.center_y - dot / 2), size=(dot, dot))


class LinkCard(ButtonBehavior, Card):
    """Titre, ligne de détail et chevron."""

    def __init__(self, title, detail, on_open, detail_color=theme.MUTED, **kw):
        super().__init__(**kw)
        self.on_open = on_open
        self.spacing = dp(4)
        head = BoxLayout(size_hint_y=None, height=dp(24))
        head.add_widget(label(title, size="16sp", bold=True, height=dp(24), shorten=True,
                              shorten_from="right"))
        head.add_widget(Label(text="\u203A", color=theme.FAINT, font_size="24sp",
                              size_hint_x=None, width=dp(20)))
        self.add_widget(head)
        self.add_widget(label(detail, size="13sp", color=detail_color))

    def on_press(self):
        self.bg = theme.ACCENT_SOFT

    def on_release(self):
        self.bg = theme.CARD
        self.on_open()

    def on_touch_up(self, touch):
        self.bg = theme.CARD
        return super().on_touch_up(touch)


class CatalogueScreen(ScrollScreen):
    title = "Morceaux à apprendre"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.set_footer(secondary("Sources et droits", lambda: app().go("catalogue_sources"),
                                  height=dp(48)))

    def on_pre_enter(self, *_):
        a = app()
        c = self.content
        c.clear_widgets()
        opened = a.catalogue.in_library(a.library)
        for level, pieces in a.catalogue.by_level():
            head = BoxLayout(size_hint_y=None, height=dp(30))
            head.add_widget(LevelTag(level, LEVELS[level]))
            c.add_widget(head)
            for piece in pieces:
                detail = f"{piece['composer']} · {piece['measures']} mesures"
                if piece["id"] in opened:
                    detail += "\nDéjà ouvert"
                c.add_widget(LinkCard(piece["title"], detail, lambda p=piece: self._open(p)))
        examples = [r for r in a.library.split_scores()[1] if r["origin"].startswith(EXAMPLE)]
        if examples:
            c.add_widget(section("Exemple"))
        for row in examples:
            c.add_widget(LinkCard(row["title"], f"{row['measures']} mesures",
                                  lambda s=row["id"]: a.open_score(s)))

    def _open(self, piece):
        a = app()
        try:
            score_id = a.catalogue.open(a.library, piece)
        except (ScoreError, OSError) as exc:
            confirm("Ouverture impossible", f"{piece['title']} : {exc}", [("OK", None, True)])
            return
        a.open_score(score_id)


class CatalogueSourcesScreen(ScrollScreen):
    title = "Sources et droits"

    def on_pre_enter(self, *_):
        c = self.content
        c.clear_widgets()
        c.add_widget(label(
            "Tous ces morceaux sont dans le domaine public. Les pièces du répertoire ont été "
            "recopiées par les bénévoles du projet Mutopia (mutopiaproject.org), qui ont placé "
            "leurs fichiers dans le domaine public (CC0). Les airs « Premiers pas » ont été "
            "arrangés pour cette appli.\n\nLes nuances, les ornements et les doigtés ne sont pas "
            "affichés.", size="14sp", color=theme.MUTED))
        for _level, pieces in app().catalogue.by_level():
            for piece in pieces:
                card = Card(spacing=dp(4))
                card.add_widget(label(piece["title"], size="15sp", bold=True))
                lines = [piece["composer"]]
                if piece.get("url"):
                    who = piece["typesetter"]
                    lines.append("Mutopia" + (f", copie de {who}" if who != "Anonymous" else ""))
                    if piece.get("edition"):
                        lines.append(f"Édition d'origine : {piece['edition']}")
                    lines.append(piece["url"].split("//www.")[1])
                else:
                    lines.append(piece["source"])
                card.add_widget(label("\n".join(lines), size="13sp", color=theme.MUTED))
                c.add_widget(card)
