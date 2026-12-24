from datetime import date

from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

from ...core import planning
from .. import theme
from ..widgets import Card, DotRow, LevelBar, ModeIcon, app, primary
from .daily import current_session
from .base import label
from .exercises import link_card

STATUS_STYLE = {
    planning.DONE: (theme.GOOD, theme.GOOD),
    planning.EXTRA: (theme.GOOD_SOFT, theme.GOOD),
    planning.PARTIAL: (theme.with_alpha(theme.WARN, 0.25), theme.WARN),
    planning.MISSED: (theme.BAD_SOFT, theme.BAD),
    planning.PENDING: (theme.CARD, theme.ACCENT),
    planning.REST: (theme.PAPER, theme.BORDER),
}


# Rubriques de l'accueil : icône, titre, description, écran.
RUBRICS = (
    ("score", "Lire et écouter une partition",
     "Un curseur suit la musique sur la portée.", "library"),
    ("piano", "Travailler une partition",
     "Passage par passage, main par main.", "pieces"),
    ("notes", "Exercices de solfège",
     "Notes, rythme, oreille et gammes.", "exercises"),
    ("book", "Théorie",
     "Les notes en clé de sol et en clé de fa.", "help"),
)


def week_dots(statuses):
    return [(*STATUS_STYLE[s], planning.DAY_LETTERS[i]) for i, s in enumerate(statuses)]


class NavTile(ButtonBehavior, Card):
    """Tuile de navigation : icône au-dessus d'un court libellé."""

    def __init__(self, icon, text, screen, **kw):
        kw.setdefault("padding", (dp(4), dp(10), dp(4), dp(6)))
        kw.setdefault("spacing", dp(6))
        super().__init__(**kw)
        self.screen = screen
        self.add_widget(ModeIcon(kind=icon, pos_hint={"center_x": 0.5}))
        self.add_widget(label(text, size="13sp", halign="center", height=dp(20)))
        self.bind(state=self._update_bg)

    def _update_bg(self, *_):
        self.bg = theme.ACCENT_SOFT if self.state == "down" else theme.CARD

    def on_release(self):
        app().go(self.screen)


class HomeScreen(Screen):
    """Accueil : tient sur une page de téléphone. Il ne défile que sur un petit écran."""

    def __init__(self, **kw):
        super().__init__(**kw)
        scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        c = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10),
                      padding=(dp(16), dp(12), dp(16), dp(12)))
        c.bind(minimum_height=c.setter("height"))
        scroll.add_widget(c)
        self.add_widget(scroll)

        # Les grandes rubriques de l'appli
        for icon, title, desc, screen in RUBRICS:
            c.add_widget(link_card(icon, title, desc, lambda s=screen: app().go(s),
                                   padding=(dp(14), dp(12))))

        # Objectif du jour et semaine
        goal_card = Card(padding=(dp(16), dp(12)), spacing=dp(8))
        head = BoxLayout(size_hint_y=None, height=dp(26))
        head.add_widget(label("Aujourd'hui", size="16sp", bold=True, height=dp(26)))
        self.goal_value = label("", size="15sp", color=theme.MUTED, halign="right", height=dp(26))
        head.add_widget(self.goal_value)
        goal_card.add_widget(head)
        self.goal_bar = LevelBar()
        goal_card.add_widget(self.goal_bar)
        self.week = DotRow()
        goal_card.add_widget(self.week)
        self.week_text = label("", size="13sp", color=theme.MUTED)
        goal_card.add_widget(self.week_text)
        self.daily_button = primary("", lambda: app().go("daily"), height=dp(48))
        goal_card.add_widget(self.daily_button)
        c.add_widget(goal_card)

        nav = GridLayout(cols=3, spacing=dp(8), size_hint_y=None)
        nav.bind(minimum_height=nav.setter("height"))
        nav.add_widget(NavTile("stats", "Statistiques", "stats"))
        nav.add_widget(NavTile("plan", "Planning", "plan"))
        nav.add_widget(NavTile("settings", "Réglages", "settings"))
        c.add_widget(nav)

        def spread(*_):
            """Aère les blocs sur un grand écran, les resserre sur un petit."""
            gaps = len(c.children) - 1
            blocks = c.minimum_height - c.spacing * gaps
            c.spacing = max(dp(8), min(dp(18), (scroll.height - blocks) / gaps))

        scroll.bind(height=spread)
        c.bind(minimum_height=spread)

    def on_pre_enter(self, *_):
        self.refresh()

    def refresh(self):
        a = app()
        a.daily_index = None
        session = current_session()
        if session is None:
            self.daily_button.text = f"Séance guidée · {a.settings_get('daily_minutes', 15)} min"
        else:
            left = sum(1 for s in session["steps"] if not s["done"])
            self.daily_button.text = (f"Continuer la séance · {left} étape{'s' if left > 1 else ''}"
                                      if left else "Séance du jour terminée")
        today = date.today()
        plan = a.plan
        minutes = a.storage.minutes_by_day()
        done = minutes.get(today.isoformat(), 0.0)
        goal = plan.goal_minutes
        self.goal_value.text = f"{done:.0f} / {goal} min"
        self.goal_bar.value = done / goal if goal else 0
        self.goal_bar.color = theme.GOOD if done >= goal else theme.ACCENT

        statuses = planning.week_statuses(plan, minutes, today)
        self.week.dots = week_dots(statuses)
        planned = sum(plan.days)
        achieved = sum(1 for i, s in enumerate(statuses) if s == planning.DONE)
        streak = planning.streak(plan, minutes, today)
        parts = [f"{achieved}/{planned} séances cette semaine"]
        if streak:
            parts.append(f"série de {streak}")
        if done >= goal:
            parts.insert(0, "Objectif atteint")
        self.week_text.text = " · ".join(parts)
