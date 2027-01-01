"""Ce qu'on joint à un message : photo ou fichier du téléphone, ou capture de la réserve, prise par un appui
long sur la pastille."""
from kivy.animation import Animation
from kivy.core.text import Label as CoreLabel
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget

from ..core.i18n import tr
from ..platform import files
from . import theme
from .screens.base import label
from .widgets import app, draw_check, primary, secondary

COLUMNS = 3


def draw_badge(text, x, y, color):
    """Petit disque avec un nombre, dont le coin en bas à gauche est en ``x, y``."""
    line = CoreLabel(text=str(text), font_size=dp(12), bold=True)
    line.refresh()
    side, (w, h) = dp(20), line.texture.size
    Color(*color)
    Ellipse(pos=(x, y), size=(side, side))
    Color(*theme.ON_ACCENT)
    Rectangle(texture=line.texture, pos=(x + (side - w) / 2, y + (side - h) / 2), size=(w, h))


class Notice(Widget):
    """Message bref par-dessus l'écran, qui laisse passer les appuis. ``flash`` : éclair de la capture."""

    shown = None

    def __init__(self, text, flash=False, **kw):
        super().__init__(**kw)
        look = dict(text=text, font_size=dp(15), bold=True)
        width = min(CoreLabel(**look).get_extents(text)[0] + dp(4), Window.width - dp(96))
        line = CoreLabel(halign="center", text_size=(width, None), **look)
        line.refresh()
        w, h = line.texture.width + dp(32), line.texture.height + dp(20)
        x, y = (Window.width - w) / 2, Window.height * 0.16
        with self.canvas:
            Color(*theme.INK[:3], 0.92)
            RoundedRectangle(pos=(x, y), size=(w, h), radius=[dp(14)])
            Color(*theme.PAPER)
            Rectangle(texture=line.texture, size=line.texture.size,
                      pos=((Window.width - line.texture.width) / 2, y + dp(10)))
            light = Color(1, 1, 1, 0.75 if flash else 0)
            Rectangle(size=Window.size)
        Animation(a=0, d=0.35).start(light)
        leave = Animation(d=1.6) + Animation(opacity=0, d=0.3)
        leave.bind(on_complete=lambda *_: self.close())
        leave.start(self)

    @classmethod
    def show(cls, text, flash=False):
        cls.clear()
        cls.shown = cls(text, flash)
        Window.add_widget(cls.shown)

    @classmethod
    def clear(cls):
        if cls.shown is not None:
            cls.shown.close()

    def close(self):
        Animation.cancel_all(self)
        Window.remove_widget(self)
        if Notice.shown is self:
            Notice.shown = None


class Thumb(ButtonBehavior, Image):
    """Capture de la réserve : la toucher la choisit."""

    def __init__(self, path, chosen, on_toggle, **kw):
        super().__init__(source=path, nocache=True, size_hint_y=None, **kw)
        self.chosen, self._toggle = chosen, on_toggle
        self.bind(pos=self._draw, size=self._draw)
        self.bind(width=lambda w, width: setattr(w, "height", width / (w.image_ratio or 0.5)))

    def _draw(self, *_):
        self.canvas.after.clear()
        with self.canvas.after:
            Color(*(theme.ACCENT if self.chosen else theme.with_alpha(theme.MUTED, 0.5)))
            Line(rectangle=(*self.pos, *self.size), width=dp(1.5 if self.chosen else 0.5))
            if self.chosen:
                draw_check(self.right - dp(18), self.top - dp(18), dp(26), theme.ACCENT, theme.ON_ACCENT)

    def on_release(self):
        self.chosen = not self.chosen
        self._draw()
        self._toggle()


class CapturesView(ModalView):
    """Choisit quoi joindre à un message. ``on_join(rangs)`` : captures ; ``on_pick(genre)`` : photo ou fichier
    à chercher sur le téléphone."""

    def __init__(self, store, on_join, on_change, on_pick, **kw):
        super().__init__(size_hint=(1, 1), background="", background_color=theme.PAPER,
                         overlay_color=(0, 0, 0, 0), **kw)
        self.store, self.on_join, self.on_change = store, on_join, on_change
        left, top, right, bottom = app().root_box.padding
        root = BoxLayout(orientation="vertical", spacing=dp(10),
                         padding=(left + dp(16), top + dp(12), right + dp(16), bottom + dp(12)))
        root.add_widget(label(tr("Joindre au message"), size="19sp", bold=True))
        phone = BoxLayout(size_hint_y=None, height=dp(56), spacing=dp(8))
        for text, kind, icon in ((tr("Une photo"), files.PHOTO, "photo"), (tr("Un fichier"), files.ANY, "file")):
            phone.add_widget(secondary(text, lambda kind=kind: on_pick(kind), icon=icon, size_hint_y=1))
        root.add_widget(phone)
        root.add_widget(label(tr("Captures d'écran"), size="15sp", bold=True))
        self.hint = label("", size="13sp", color=theme.MUTED)
        root.add_widget(self.hint)
        scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        self.grid = GridLayout(cols=COLUMNS, size_hint_y=None, spacing=dp(10), padding=dp(2))
        self.grid.bind(minimum_height=self.grid.setter("height"))
        scroll.add_widget(self.grid)
        root.add_widget(scroll)
        self.join = primary("", self._join)
        self.delete = secondary(tr("Supprimer"), self._delete, icon="delete")
        self.join.disabled_color, self.delete.disabled_color = theme.ON_ACCENT, theme.INK  # reste lisible
        row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        row.add_widget(self.delete)
        row.add_widget(secondary(tr("Fermer"), self.dismiss))
        for button in (self.join, *row.children):
            button.size_hint_y, button.height = None, dp(48)
        root.add_widget(self.join)
        root.add_widget(row)
        self.add_widget(root)
        self.thumbs = []  # dans l'ordre de la réserve
        self.refresh()

    def refresh(self):
        """Relit la réserve, sans perdre les choix : une capture peut arriver pendant ce temps."""
        chosen = {t.source for t in self.thumbs if t.chosen}
        self.thumbs = [Thumb(p, p in chosen, self._count) for p in self.store.paths()]
        self.grid.clear_widgets()
        for thumb in reversed(self.thumbs):  # la plus récente d'abord
            self.grid.add_widget(thumb)
        for _ in range(COLUMNS - len(self.thumbs)):  # garde la taille des vignettes
            self.grid.add_widget(Widget(size_hint_y=None, height=0))
        self.hint.text = (tr("Touchez les captures à joindre. Pour en prendre d'autres, restez appuyé sur l'ampoule.")
                          if self.thumbs else
                          tr("Aucune capture pour l'instant. Pour en prendre une, restez appuyé sur l'ampoule."))
        self._count()

    def _chosen(self):
        return [i for i, t in enumerate(self.thumbs) if t.chosen]

    def _count(self):
        count = len(self._chosen())
        self.join.text = tr("Joindre au message ({count})", count=count) if count else tr("Joindre au message")
        self.join.disabled = self.delete.disabled = not count
        self.join.opacity = self.delete.opacity = 1 if count else 0.5

    def _join(self):
        self.on_join(self._chosen())
        self.thumbs = []  # déjà jointes
        self.dismiss()

    def finish(self):
        """Une photo ou un fichier est joint : les captures déjà cochées partent avec."""
        self._join()

    def _delete(self):
        for index in reversed(self._chosen()):
            self.store.remove(index)
        self.thumbs = []  # un nom de fichier libéré peut resservir
        self.refresh()
        self.on_change()
