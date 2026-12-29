from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

from ...core.i18n import tr
from .. import theme
from ..widgets import TopBar, draw_mode_icon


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


def label(text, size="15sp", color=None, bold=False, halign="left", height=None, **kw):
    lbl = Label(text=text, font_size=size, color=color or theme.INK, bold=bold, halign=halign,
                valign="middle", size_hint_y=None, **kw)
    if height is not None:
        lbl.height = height
    if lbl.size_hint_x is None:  # largeur fixe : aucun changement de taille n'alignera le texte
        lbl.text_size = (lbl.width, height)
    if height is None:
        lbl.bind(width=lambda w, v: setattr(w, "text_size", (v, None)),
                 texture_size=lambda w, s: setattr(w, "height", s[1]))
    else:
        lbl.bind(size=lambda w, s: setattr(w, "text_size", s))
    return lbl


def section(text, icon=""):
    """Titre d'une rubrique. ``icon`` : une clé de ``MODE_ICONS``, devant le texte."""
    lbl = Label(text=text.upper(), font_size="12sp", color=theme.MUTED, bold=True,
                size_hint_y=None, height=dp(30), halign="left", valign="bottom",
                padding=(dp(24) if icon else 0, 0, 0, 0))
    lbl.bind(size=lambda w, s: setattr(w, "text_size", s))
    if icon:
        def draw(*_):
            lbl.canvas.after.clear()
            with lbl.canvas.after:  # au milieu de la ligne de texte, posée en bas
                draw_mode_icon(icon, lbl.x + dp(9), lbl.y + lbl.font_size * 0.6, dp(18),
                               theme.MUTED)
        lbl.bind(pos=draw, size=draw)
    return lbl


class ScrollScreen(Screen):
    """Écran avec barre de titre et contenu défilant."""

    title = ""  # en français : traduit à la création de l'écran

    def __init__(self, **kw):
        super().__init__(**kw)
        root = BoxLayout(orientation="vertical")
        self.topbar = TopBar(title=tr(self.title))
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
