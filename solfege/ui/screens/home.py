from datetime import date

from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

from ...core import planning
from .. import theme
from ..widgets import Card, DotRow, LevelBar, ModeIcon, app, primary, secondary
from .daily import current_session
from .base import french_date, label, section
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
     "Importez une partition : elle est jouée avec un curseur qui suit la musique.", "library"),
    ("piano", "Travailler une partition",
     "Passage par passage : main gauche, main droite, puis ensemble.", "pieces"),
    ("notes", "Exercices de solfège",
     "Lecture et écriture des notes, rythme, oreille, gammes.", "exercises"),
    ("book", "Théorie",
     "Les notes sur la portée, en clé de sol et de fa, et des repères pour les retenir.", "help"),
)


def week_dots(statuses):
    return [(*STATUS_STYLE[s], planning.DAY_LETTERS[i]) for i, s in enumerate(statuses)]


class NavTile(ButtonBehavior, Card):
    """Tuile de navigation : icône au-dessus d'un court libellé."""

    def __init__(self, icon, text, screen, **kw):
        kw.setdefault("padding", (dp(4), dp(12), dp(4), dp(8)))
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
    def __init__(self, **kw):
        super().__init__(**kw)
        scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        c = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(12),
                      padding=(dp(16), dp(18), dp(16), dp(24)))
        c.bind(minimum_height=c.setter("height"))
        scroll.add_widget(c)
        self.add_widget(scroll)

        self.date_label = label("", size="13sp", color=theme.MUTED)
        c.add_widget(self.date_label)
        c.add_widget(label("Lecture de notes", size="28sp", bold=True))

        # Les grandes rubriques de l'appli
        for icon, title, desc, screen in RUBRICS:
            c.add_widget(link_card(icon, title, desc, lambda s=screen: app().go(s)))

        # Objectif du jour et semaine
        self.goal_card = Card()
        head = BoxLayout(size_hint_y=None, height=dp(26))
        head.add_widget(label("Aujourd'hui", size="16sp", bold=True, height=dp(26)))
        self.goal_value = label("", size="15sp", color=theme.MUTED, halign="right", height=dp(26))
        head.add_widget(self.goal_value)
        self.goal_card.add_widget(head)
        self.goal_bar = LevelBar()
        self.goal_card.add_widget(self.goal_bar)
        self.week = DotRow()
        self.goal_card.add_widget(self.week)
        self.week_text = label("", size="13sp", color=theme.MUTED)
        self.goal_card.add_widget(self.week_text)
        self.daily_button = primary("", lambda: app().go("daily"), height=dp(48))
        self.goal_card.add_widget(self.daily_button)
        self.plan_button = secondary("Définir mon planning", lambda: app().go("plan"), height=dp(42))
        c.add_widget(self.goal_card)

        nav = GridLayout(cols=3, spacing=dp(8), size_hint_y=None)
        nav.bind(minimum_height=nav.setter("height"))
        nav.add_widget(NavTile("stats", "Statistiques", "stats"))
        nav.add_widget(NavTile("plan", "Planning", "plan"))
        nav.add_widget(NavTile("settings", "Réglages", "settings"))
        c.add_widget(section("Suivi"))
        c.add_widget(nav)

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
        self.date_label.text = french_date(today)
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
        parts = [f"Cette semaine : {achieved}/{planned} séances prévues faites"]
        if streak:
            parts.append(f"série de {streak} séance{'s' if streak > 1 else ''} respectée{'s' if streak > 1 else ''}")
        if done >= goal:
            parts.insert(0, "Objectif du jour atteint")
        self.week_text.text = " · ".join(parts)
        if self.plan_button.parent:
            self.goal_card.remove_widget(self.plan_button)
        if not plan.enabled:
            self.goal_card.add_widget(self.plan_button)
