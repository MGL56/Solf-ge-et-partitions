from datetime import date

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

from .. import theme
from ..widgets import TopBar

MONTHS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
          "septembre", "octobre", "novembre", "décembre")
WEEKDAYS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")


def french_date(d: date) -> str:
    return f"{WEEKDAYS[d.weekday()].capitalize()} {d.day} {MONTHS[d.month - 1]}"


def fmt_duration(seconds: float) -> str:
    seconds = int(round(seconds))
    if seconds < 60:
        return f"{seconds} s"
    m, s = divmod(seconds, 60)
    if m < 60:
        return f"{m} min {s:02d}" if s else f"{m} min"
    h, m = divmod(m, 60)
    return f"{h} h {m:02d}"


def fmt_clock(seconds: float) -> str:
    seconds = max(0, int(seconds + 0.999))
    return f"{seconds // 60}:{seconds % 60:02d}"


def label(text, size="15sp", color=theme.INK, bold=False, halign="left", height=None, **kw):
    lbl = Label(text=text, font_size=size, color=color, bold=bold, halign=halign,
                valign="middle", size_hint_y=None, **kw)
    if height is None:
        lbl.bind(width=lambda w, v: setattr(w, "text_size", (v, None)),
                 texture_size=lambda w, s: setattr(w, "height", s[1]))
    else:
        lbl.height = height
        lbl.bind(size=lambda w, s: setattr(w, "text_size", s))
    return lbl


def section(text):
    lbl = Label(text=text.upper(), font_size="12sp", color=theme.MUTED, bold=True,
                size_hint_y=None, height=dp(30), halign="left", valign="bottom")
    lbl.bind(size=lambda w, s: setattr(w, "text_size", s))
    return lbl


class ScrollScreen(Screen):
    """Écran avec barre de titre et contenu défilant."""

    title = ""

    def __init__(self, **kw):
        super().__init__(**kw)
        root = BoxLayout(orientation="vertical")
        self.topbar = TopBar(title=self.title)
        root.add_widget(self.topbar)
        self.scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        self.content = BoxLayout(orientation="vertical", size_hint_y=None,
                                 padding=(dp(16), dp(4), dp(16), dp(24)), spacing=dp(12))
        self.content.bind(minimum_height=self.content.setter("height"))
        self.scroll.add_widget(self.content)
        root.add_widget(self.scroll)
        self.footer = BoxLayout(size_hint_y=None, height=0, padding=(dp(16), 0, dp(16), dp(12)))
        root.add_widget(self.footer)
        self.add_widget(root)

    def set_footer(self, widget):
        self.footer.clear_widgets()
        self.footer.add_widget(widget)
        self.footer.height = widget.height + dp(12)
