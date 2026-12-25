from datetime import date, datetime

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from ...core import planning
from ...core.pieces import passages_per_session, programme
from ...core.planning import DAY_NAMES, PracticePlan
from ...core.practice import PIECE
from ...core.storage import SOLFEGE
from ...platform import reminders
from .. import theme
from ..widgets import (
    Card, DotRow, HandsIcon, Segmented, Stepper, SwitchRow, app, confirm, primary, secondary,
)
from .base import ScrollScreen, label, section
from .home import week_dots
from .pieces import TapCard, chevron, open_book, passage_title, text_column

FOLLOW_UPS = [(60, "1 h après"), (120, "2 h après"), (180, "3 h après")]


TABS = [(SOLFEGE, "Solfège"), (PIECE, "Morceaux")]
SESSIONS = 3  # séances détaillées dans le programme


def day_title(day, today):
    days = (day - today).days
    if days < 2:
        return ("Aujourd'hui", "Demain")[days]
    return DAY_NAMES[day.weekday()] + (f" {day.day}" if days >= 7 else "")


class PlanScreen(ScrollScreen):
    """Deux plannings indépendants : le solfège, et les morceaux si on en crée un."""

    title = "Planning"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.tab = Segmented(options=TABS, value=SOLFEGE)
        self.tab.bind(value=self._tab_changed)

    @property
    def pieces(self):
        return self.tab.value == PIECE

    def on_pre_enter(self, *_):
        self.build()

    def _tab_changed(self, *_):
        self.build()
        self.scroll.scroll_y = 1

    def build(self):
        stored = app().piece_plan if self.pieces else app().plan
        p = self.plan = PracticePlan.from_dict(stored.to_dict())
        c = self.content
        c.clear_widgets()
        c.add_widget(self.tab)
        if self.pieces and not p.since:
            self._build_intro()
            return
        self.program = None
        if self.pieces:
            self.program = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8))
            self.program.bind(minimum_height=self.program.setter("height"))
            c.add_widget(self.program)

        card = Card()
        card.add_widget(label("Vos jours au piano et un objectif : le temps passé sur vos morceaux "
                              "compte ici, à part du solfège." if self.pieces else
                              "Fixez vos jours de séance et un objectif : l'appli vous le rappelle "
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
        if self.pieces:
            c.add_widget(secondary("Supprimer ce planning", self._remove, height=dp(46), fg=theme.BAD))
        self._refresh_status()

    # ------------------------------------------------------------ morceaux
    def _build_intro(self):
        card = Card()
        card.add_widget(label("Un planning pour vos morceaux", size="17sp", bold=True))
        card.add_widget(label("Choisissez vos jours au piano. L'appli prépare le programme de chaque "
                              "séance (quel passage, quelle main) et vous le rappelle à l'heure "
                              "choisie. Le planning du solfège ne change pas.",
                              size="14sp", color=theme.MUTED))
        card.add_widget(primary("Créer mon planning", self._create, height=dp(52)))
        self.content.add_widget(card)

    def _create(self):
        a = app()
        plan = PracticePlan.for_pieces(date.today())
        if a.storage.get("piece_plan"):  # planning supprimé puis recréé : mêmes réglages
            plan = PracticePlan.from_dict({**a.piece_plan.to_dict(), "since": plan.since})
        if plan.enabled:
            reminders.request_notification_permission()
        a.save_piece_plan(plan)
        self._tab_changed()

    def _remove(self):
        def do():
            self.plan.since = ""
            app().save_piece_plan(self.plan)
            self._tab_changed()
        confirm("Supprimer ce planning ?", "Vos morceaux et leur avancement restent. Le temps passé "
                "au piano comptera de nouveau avec le solfège.",
                [("Supprimer", do, True), ("Annuler", None, False)])

    def _fill_program(self, minutes, today):
        """Passages prévus aux prochaines séances, si chacun est réussi."""
        a = app()
        box = self.program
        box.clear_widgets()
        book = open_book()
        titles = {p["score_id"]: p["title"] for p in book.pieces()}
        if not titles:
            card = Card()
            card.add_widget(label("Choisissez un morceau à apprendre : le programme de vos séances "
                                  "s'affichera ici.", size="14sp", color=theme.MUTED))
            card.add_widget(primary("Choisir un morceau", lambda: a.go("pieces"), height=dp(48)))
            box.add_widget(card)
            return
        days = planning.next_days(self.plan, minutes, today, SESSIONS)
        rows = programme(book.tracks(), days, passages_per_session(self.plan.goal_minutes))
        for day, tracks in rows:
            if not tracks:
                continue
            box.add_widget(section(day_title(day, today)))
            for t in tracks:
                box.add_widget(self._program_row(t, titles[t["score_id"]]))
        if box.children:
            box.add_widget(label("Le programme s'adapte à vos réussites et à vos difficultés.",
                                 size="12sp", color=theme.MUTED))

    @staticmethod
    def _program_row(t, title):
        card = TapCard(lambda: app().open_passage(t["id"], t["hand"]), orientation="horizontal",
                       padding=(dp(14), dp(10)), spacing=dp(12))
        card.add_widget(HandsIcon(28, hand=t["hand"], pos_hint={"center_y": 0.5}))
        card.add_widget(text_column(
            label(passage_title(t, app().load_score(t["score_id"])), size="15sp", bold=True),
            label(title, size="13sp", color=theme.MUTED)))
        card.add_widget(chevron())
        return card

    # ------------------------------------------------------------- réglages
    def _set(self, **changes):
        for k, v in changes.items():
            setattr(self.plan, k, v)
        if changes.get("enabled"):
            reminders.request_notification_permission()
        if self.pieces:
            app().save_piece_plan(self.plan)
        else:
            app().save_plan(self.plan)
        self._refresh_status()

    def _refresh_status(self):
        p = self.plan
        today = date.today()
        minutes = (app().storage.minutes_by_day(PIECE) if self.pieces else
                   app().solfege_minutes())
        if self.pieces:
            self._fill_program(minutes, today)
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
