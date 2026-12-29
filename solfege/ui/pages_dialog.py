"""Fenêtre « Pages de la partition » : réunir des photos avant de les lire comme un seul morceau."""
from __future__ import annotations

import threading

from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget

from ..core.i18n import tr, trn
from ..core.omr_client import OmrError
from ..core.page_stack import PageStack, thumbnail
from . import theme
from .screens.base import label
from .widgets import Card, ChevronButton, confirm, primary, secondary

ROW = dp(76)


class PagesDialog(ModalView):
    """``pick`` et ``shoot`` (``None`` sans appareil photo) lancent un choix de photos et rendent
    leurs chemins à la fonction reçue. ``on_done(chemins)`` à la validation, ``on_cancel()``
    sinon."""

    def __init__(self, stack: PageStack, pick, shoot, on_done, on_cancel):
        super().__init__(size_hint=(0.92, None), auto_dismiss=False,
                         overlay_color=(0, 0, 0, 0.45), background_color=(0, 0, 0, 0))
        self.stack, self.on_done, self.on_cancel = stack, on_done, on_cancel
        self._images = {}
        card = Card()
        card.add_widget(label(tr("Pages de la partition"), size="18sp", bold=True, halign="center"))
        self.info = label("", size="14sp", color=theme.MUTED, halign="center")
        card.add_widget(self.info)
        self.rows = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6))
        self.rows.bind(minimum_height=self.rows.setter("height"))
        self.scroll = ScrollView(do_scroll_x=False, bar_width=dp(3), size_hint_y=None)
        self.scroll.add_widget(self.rows)
        card.add_widget(self.scroll)
        self.adders = []
        if shoot:
            self.adders.append(secondary(tr("Prendre une autre photo"), lambda: shoot(self.add)))
        self.adders.append(secondary(tr("Ajouter des photos du téléphone") if shoot else
                                     tr("Ajouter des photos"), lambda: pick(self.add)))
        self.read = primary(tr("Lire la partition"), self._finish)
        self.buttons = GridLayout(cols=1, size_hint_y=None, spacing=dp(10))
        self.buttons.bind(minimum_height=self.buttons.setter("height"))
        for button in (*self.adders, self.read, secondary(tr("Annuler l'import"), self._cancel)):
            button.disabled_color = button.color
            self.buttons.add_widget(button)
        card.add_widget(self.buttons)
        self.card = card
        self.add_widget(card)
        card.bind(minimum_height=self._fit)
        Window.bind(size=self._fit)
        self.bind(on_dismiss=lambda *_: Window.unbind(size=self._fit))
        self._fill()

    def add(self, paths):
        """Pages en plus, à la suite des autres."""
        try:
            extra = self.stack.add(paths)
        except (OmrError, OSError) as exc:
            confirm(tr("Ajout impossible"), str(exc), [("OK", None, True)])
            return
        if extra:
            confirm(tr("Trop de pages"),
                    trn("Une partition a {total} pages au plus : la dernière photo n'a pas été "
                        "ajoutée.",
                        "Une partition a {total} pages au plus : les {n} dernières photos n'ont pas "
                        "été ajoutées.", extra, total=len(self.stack.pages)),
                    [("OK", None, True)])
        self._fill()
        if self.rows.height > self.scroll.height:
            self.scroll.scroll_y = 0

    def _fill(self):
        pages = self.stack.pages
        self.info.text = trn("Une seule page. Ajoutez les suivantes s'il y en a.",
                             "{n} pages, lues dans cet ordre comme un seul morceau.", len(pages))
        self.rows.clear_widgets()
        for number, page in enumerate(pages, start=1):
            self.rows.add_widget(self._row(number, page))
        for button in self.adders:
            button.disabled = self.stack.full
            button.opacity = 0.4 if self.stack.full else 1
        self._fit()
        missing = [p for p in pages if p not in self._images]
        if missing:
            self._images.update(dict.fromkeys(missing))
            threading.Thread(target=self._load, args=(missing,), daemon=True).start()

    def _row(self, number, page):
        row = BoxLayout(size_hint_y=None, height=ROW, spacing=dp(8))
        picture = Image(size_hint_x=None, width=dp(60), fit_mode="contain",
                        source=self._images.get(page) or "")
        picture.opacity = 1 if picture.source else 0
        picture.page = page
        row.picture = picture
        row.add_widget(picture)
        row.add_widget(label(tr("Page {n}", n=number), size="16sp", bold=True,
                             pos_hint={"center_y": 0.5}))
        if number > 1:
            up = ChevronButton(up=True, color=theme.INK)
            up.bind(on_release=lambda *_: (self.stack.move_up(page), self._fill()))
            row.add_widget(up)
        if len(self.stack.pages) > 1:
            row.add_widget(secondary(tr("Retirer"), lambda: (self.stack.remove(page), self._fill()),
                                     size_hint_x=None, width=dp(84), height=dp(40),
                                     font_size="14sp", pos_hint={"center_y": 0.5}))
        else:
            row.add_widget(Widget(size_hint_x=None, width=dp(1)))
        return row

    def _load(self, pages):
        for page in pages:
            source = thumbnail(page)
            if source:
                Clock.schedule_once(lambda _dt, p=page, s=source: self._show(p, s), 0)

    def _show(self, page, source):
        self._images[page] = source
        for row in self.rows.children:
            if row.picture.page == page:
                row.picture.source, row.picture.opacity = source, 1

    def _fit(self, *_):
        """Les pages défilent quand la fenêtre remplirait l'écran."""
        self.buttons.cols = 2 if Window.width > Window.height else 1  # tient en paysage
        others = self.card.minimum_height - self.scroll.height
        count = len(self.stack.pages)
        wanted = count * ROW + max(0, count - 1) * dp(6)
        self.scroll.height = max(ROW, min(wanted, Window.height * 0.94 - others))
        self.height = others + self.scroll.height

    def _finish(self):
        self.dismiss()
        self.on_done(list(self.stack.pages))

    def _cancel(self):
        self.dismiss()
        self.on_cancel()
