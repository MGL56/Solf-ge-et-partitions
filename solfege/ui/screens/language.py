"""Choix de la langue, au premier lancement. Elle se change ensuite dans Réglages."""
from kivy.metrics import dp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

from ...core import i18n
from ...core.i18n import tr
from .. import theme
from ..widgets import app, draw_flag, primary, secondary
from .base import label


class LanguageScreen(Screen):
    """Les langues, chacune écrite dans la sienne. Celle du téléphone est mise en avant ; un appui
    suffit pour choisir."""

    def __init__(self, **kw):
        super().__init__(**kw)
        column = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(12),
                           padding=(dp(24), dp(24)))
        column.bind(minimum_height=column.setter("height"))
        column.add_widget(label(tr("Choisissez votre langue"), size="24sp", bold=True,
                                halign="center"))
        column.add_widget(label(tr("Vous pourrez en changer dans Réglages."), size="15sp",
                                color=theme.MUTED, halign="center"))
        self.buttons = {}
        for code, name in i18n.LANGUAGES.items():
            make = primary if code == i18n.language else secondary
            button = make(name, lambda code=code: app().choose_language(code), height=dp(56))
            button.bind(pos=self._draw_flag, size=self._draw_flag)
            button.lang = code
            self.buttons[code] = button
            column.add_widget(button)
        # Centré, ou défilant si l'écran est trop bas (paysage).
        scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        holder = AnchorLayout(size_hint_y=None)
        holder.add_widget(column)

        def fit(*_):
            holder.height = max(scroll.height, column.height)

        scroll.bind(height=fit)
        column.bind(height=fit)
        scroll.add_widget(holder)
        self.add_widget(scroll)

    @staticmethod
    def _draw_flag(button, *_):
        """Au bord gauche du bouton : les drapeaux sont alignés d'une langue à l'autre."""
        button.canvas.after.clear()
        with button.canvas.after:
            draw_flag(button.lang, button.x + dp(38), button.center_y, dp(42))
