from datetime import date, datetime

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from ...core import planning
from ...core.planning import DAY_NAMES, PracticePlan
from ...platform import reminders
from .. import theme
from ..widgets import Card, DotRow, Segmented, Stepper, SwitchRow, app
from .base import ScrollScreen, label, section
from .home import week_dots

FOLLOW_UPS = [(60, "1 h après"), (120, "2 h après"), (180, "3 h après")]


class PlanScreen(ScrollScreen):
    title = "Planning & rappels"

    def on_pre_enter(self, *_):
        self.plan = PracticePlan.from_dict(app().plan.to_dict())
        self.build()

    def build(self):
        p = self.plan
        c = self.content
        c.clear_widgets()

        card = Card()
        card.add_widget(label("Fixez vos jours de séance et un objectif : l'application vous le rappelle "
                              "et suit si vous le respectez.", size="13sp", color=theme.MUTED))
        enabled = SwitchRow("Rappels activés", "Notification à l'heure choisie, les jours prévus",
                            active=p.enabled)
        enabled.bind(active=lambda _w, v: self._set(enabled=v))
        card.add_widget(enabled)

        card.add_widget(section("Jours de séance"))
        days = Segmented(options=[(i, planning.DAY_LETTERS[i]) for i in range(7)], multi=True,
                         values=[i for i, on in enumerate(p.days) if on], spacing=dp(4))
        days.bind(values=lambda _w, v: self._set(days=[i in v for i in range(7)]))
        card.add_widget(days)

        card.add_widget(section("Heure du rappel"))
        row = BoxLayout(spacing=dp(10), size_hint_y=None, height=dp(42))
        hour = Stepper(value=p.hour, minimum=0, maximum=23, wrap=True, fmt=lambda v: f"{int(v):02d} h")
        hour.bind(value=lambda _w, v: self._set(hour=int(v)))
        minute = Stepper(value=p.minute, minimum=0, maximum=55, step=5, wrap=True,
                         fmt=lambda v: f"{int(v):02d} min")
        minute.bind(value=lambda _w, v: self._set(minute=int(v)))
        row.add_widget(hour)
        row.add_widget(minute)
        card.add_widget(row)

        card.add_widget(section("Objectif par séance"))
        goal = Stepper(value=p.goal_minutes, minimum=5, maximum=90, step=5, fmt=lambda v: f"{int(v)} minutes")
        goal.bind(value=lambda _w, v: self._set(goal_minutes=int(v)))
        card.add_widget(goal)

        follow = SwitchRow("Relance si la séance n'est pas faite",
                           "Second rappel si l'objectif du jour n'est pas atteint",
                           active=p.follow_up)
        follow.bind(active=lambda _w, v: self._set(follow_up=v))
        card.add_widget(follow)
        delay = Segmented(options=FOLLOW_UPS, value=p.follow_up_delay_min)
        delay.bind(value=lambda _w, v: self._set(follow_up_delay_min=v))
        card.add_widget(delay)
        self.next_label = label("", size="13sp", color=theme.MUTED)
        card.add_widget(self.next_label)
        c.add_widget(card)

        card = Card()
        card.add_widget(section("Assiduité"))
        self.week = DotRow()
        card.add_widget(self.week)
        self.summary = label("", size="14sp")
        card.add_widget(self.summary)
        card.add_widget(label("Vert plein : objectif atteint · vert clair : séance bonus · orange : "
                              "séance trop courte · rouge : séance manquée · bleu : à faire",
                              size="12sp", color=theme.MUTED))
        c.add_widget(card)
        self._refresh_status()

    def _set(self, **changes):
        for k, v in changes.items():
            setattr(self.plan, k, v)
        if changes.get("enabled"):
            reminders.request_notification_permission()
        app().save_plan(self.plan)
        self._refresh_status()

    def _refresh_status(self):
        p = self.plan
        today = date.today()
        minutes = app().storage.minutes_by_day()
        self.week.dots = week_dots(planning.week_statuses(p, minutes, today))
        streak = planning.streak(p, minutes, today)
        comp = planning.compliance(p, minutes, today)
        parts = [f"Série en cours : {streak} séance{'s' if streak > 1 else ''} respectée{'s' if streak > 1 else ''}"]
        if comp is not None:
            parts.append(f"Planning respecté sur 4 semaines : {comp * 100:.0f} %")
        self.summary.text = "\n".join(parts)
        nxt = p.next_reminder(datetime.now())
        if not p.enabled:
            self.next_label.text = "Rappels désactivés."
        elif nxt is None:
            self.next_label.text = "Choisissez au moins un jour."
        else:
            when = f"{DAY_NAMES[nxt.weekday()].lower()} à {nxt:%H:%M}"
            note = "" if reminders.IS_ANDROID else " (les notifications ne fonctionnent que sur Android)"
            self.next_label.text = f"Prochain rappel : {when}{note}"
