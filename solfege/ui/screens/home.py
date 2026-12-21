from datetime import date

from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

from ...core import planning
from ...core.exercise import (
    MODE_DESCRIPTIONS, MODE_TITLES, MODES, READ, WRITE, WRITE_DESCRIPTIONS, WRITE_MODES,
)
from .. import theme
from ..widgets import Card, DotRow, LevelBar, Segmented, app, secondary
from .base import french_date, label, section

STATUS_STYLE = {
    planning.DONE: (theme.GOOD, theme.GOOD),
    planning.EXTRA: (theme.GOOD_SOFT, theme.GOOD),
    planning.PARTIAL: (theme.with_alpha(theme.WARN, 0.25), theme.WARN),
    planning.MISSED: (theme.BAD_SOFT, theme.BAD),
    planning.PENDING: (theme.CARD, theme.ACCENT),
    planning.REST: (theme.PAPER, theme.BORDER),
}


def week_dots(statuses):
    return [(*STATUS_STYLE[s], planning.DAY_LETTERS[i]) for i, s in enumerate(statuses)]


class ModeCard(ButtonBehavior, Card):
    def __init__(self, mode, task=READ, **kw):
        super().__init__(**kw)
        self.mode = mode
        self.task = task
        self.target = lambda: app().open_setup(self.mode, self.task)
        self.spacing = dp(4)
        row = BoxLayout(size_hint_y=None, height=dp(24))
        self.title_label = label("", size="16sp", bold=True, height=dp(24))
        row.add_widget(self.title_label)
        row.add_widget(Label(text="\u203A", color=theme.FAINT, font_size="24sp",
                             size_hint_x=None, width=dp(20)))
        self.add_widget(row)
        self.desc_label = label("", size="13sp", color=theme.MUTED)
        self.add_widget(self.desc_label)
        if mode is not None:
            desc = WRITE_DESCRIPTIONS[mode] if task == WRITE else MODE_DESCRIPTIONS[mode]
            self.set_texts(MODE_TITLES[mode], desc)

    def set_texts(self, title, desc):
        self.title_label.text = title
        self.desc_label.text = desc

    def on_press(self):
        self.bg = theme.ACCENT_SOFT

    def on_release(self):
        self.bg = theme.CARD
        self.target()

    def on_touch_up(self, touch):
        self.bg = theme.CARD
        return super().on_touch_up(touch)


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

        help_card = ModeCard(None)
        help_card.set_texts("Aide : les notes sur la portée",
                            "Toutes les notes sur plusieurs octaves, en clé de sol et de fa, "
                            "et des repères pour les retenir.")
        help_card.target = lambda: app().go("help")
        c.add_widget(help_card)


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
        self.plan_button = secondary("Définir mon planning", lambda: app().go("plan"), height=dp(42))
        c.add_widget(self.goal_card)

        c.add_widget(section("Exercices"))
        self.task_choice = Segmented(options=[(READ, "Lecture"), (WRITE, "Écriture")],
                                     value=app().settings_get("home_task", READ))
        self.task_choice.bind(value=lambda _w, v: self._fill_cards(v))
        c.add_widget(self.task_choice)
        self.cards = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(12))
        self.cards.bind(minimum_height=self.cards.setter("height"))
        c.add_widget(self.cards)
        self._fill_cards(self.task_choice.value)

        nav = GridLayout(cols=3, spacing=dp(8), size_hint_y=None, height=dp(48))
        nav.add_widget(secondary("Statistiques", lambda: app().go("stats")))
        nav.add_widget(secondary("Planning", lambda: app().go("plan")))
        nav.add_widget(secondary("Réglages", lambda: app().go("settings")))
        c.add_widget(section("Suivi"))
        c.add_widget(nav)

    def _fill_cards(self, task):
        app().settings_set("home_task", task)
        self.cards.clear_widgets()
        for mode in (WRITE_MODES if task == WRITE else MODES):
            self.cards.add_widget(ModeCard(mode, task))

    def on_pre_enter(self, *_):
        self.refresh()

    def refresh(self):
        a = app()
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
