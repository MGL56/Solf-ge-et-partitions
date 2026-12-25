from dataclasses import replace
from datetime import date, datetime

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from ...core import planning
from ...core.pieces import HAND_TITLES, passages_per_session, programme
from ...core.planning import DAY_NAMES, PracticePlan
from ...core.practice import PIECE
from ...core.storage import SOLFEGE
from ...platform import reminders
from .. import theme
from ..widgets import Card, DotRow, Segmented, Stepper, SwitchRow, app, confirm, primary, secondary
from .base import ScrollScreen, label, section
from .home import week_dots
from .pieces import open_book, passage_title

FOLLOW_UPS = [(60, "1 h après"), (120, "2 h après"), (180, "3 h après")]


TABS = [(SOLFEGE, "Solfège"), (PIECE, "Morceaux")]
SESSIONS = 3  # séances détaillées dans le programme


def day_title(day, today):
    days = (day - today).days
    if days < 2:
        return ("Aujourd'hui", "Demain")[days]
    return DAY_NAMES[day.weekday()] + (f" {day.day}" if days >= 7 else "")


class PlanScreen(ScrollScreen):
    """Réglage de deux plannings indépendants : le solfège, et les morceaux si on en crée un.

    Rien n'est appliqué avant « Enregistrer » : chaque onglet modifie un brouillon, gardé en
    passant d'un onglet à l'autre. L'écran ne lance aucun travail (voir l'accueil)."""

    title = "Planning"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.drafts, self.initial = {}, {}
        self.tab = Segmented(options=TABS, value=SOLFEGE)
        self.tab.bind(value=self._tab_changed)

    @property
    def pieces(self):
        return self.tab.value == PIECE

    @property
    def plan(self):
        """Brouillon de l'onglet affiché."""
        return self.drafts[self.tab.value]

    @property
    def changed(self):
        """Onglets modifiés depuis le dernier enregistrement."""
        return [k for k, plan in self.drafts.items() if plan != self.initial[k]]

    @property
    def creating(self):
        return self.pieces and not app().piece_plan.since

    def on_pre_enter(self, *_):
        self._load(SOLFEGE, PIECE)
        self.build()

    def _load(self, *kinds):
        """Brouillons repris des plannings enregistrés, ou du planning proposé au départ."""
        a = app()
        for kind in kinds:
            plan = a.piece_plan if kind == PIECE else a.plan
            if kind == PIECE and not plan.since:
                new = PracticePlan.for_pieces(date.today())
                # Planning supprimé puis recréé : mêmes réglages.
                plan = replace(plan, since=new.since) if a.storage.get("piece_plan") else new
            self.drafts[kind] = replace(plan, days=list(plan.days))
            self.initial[kind] = replace(plan, days=list(plan.days))

    def _tab_changed(self, *_):
        self.build()
        self.scroll.scroll_y = 1

    def build(self):
        p = self.plan
        c = self.content
        c.clear_widgets()
        c.add_widget(self.tab)

        card = Card()
        card.add_widget(label("Choisissez vos jours au piano et un objectif. Le temps passé sur vos "
                              "morceaux comptera ici, à part du solfège." if self.pieces else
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

        self.program = None
        if self.pieces:
            self.program = Card()
            c.add_widget(self.program)
        if not self.creating:
            c.add_widget(self._regularity_card())
        if self.pieces and not self.creating:
            c.add_widget(secondary("Supprimer ce planning", self._remove, height=dp(46), fg=theme.BAD))
        self.save_button = primary("", self.save, height=dp(54), disabled_color=theme.MUTED)
        self.set_footer(self.save_button)
        self._refresh()

    def _regularity_card(self):
        """Suivi du planning enregistré : le brouillon n'y change rien."""
        p = app().piece_plan if self.pieces else app().plan
        today = date.today()
        minutes = self._minutes()
        card = Card()
        card.add_widget(section("Assiduité"))
        week = DotRow()
        week.dots = week_dots(planning.week_statuses(p, minutes, today))
        card.add_widget(week)
        streak = planning.streak(p, minutes, today)
        comp = planning.compliance(p, minutes, today)
        parts = [f"Série en cours : {streak} séance{'s' if streak > 1 else ''} respectée{'s' if streak > 1 else ''}"]
        if comp is not None:
            parts.append(f"Planning respecté sur 4 semaines : {comp * 100:.0f} %")
        card.add_widget(label("\n".join(parts), size="14sp"))
        card.add_widget(label("Vert plein : objectif atteint · vert clair : séance bonus · orange : "
                              "séance trop courte · rouge : séance manquée · bleu : à faire",
                              size="12sp", color=theme.MUTED))
        return card

    def _minutes(self):
        return (app().storage.minutes_by_day(PIECE) if self.pieces else
                app().solfege_minutes())

    # ------------------------------------------------------------ morceaux
    def _remove(self):
        def do():
            app().save_piece_plan(replace(app().piece_plan, since=""))
            self._load(PIECE)
            self._tab_changed()
        confirm("Supprimer ce planning ?", "Vos morceaux et leur avancement restent. Le temps passé "
                "au piano comptera de nouveau avec le solfège.",
                [("Supprimer", do, True), ("Annuler", None, False)])

    def _fill_program(self):
        """Passages prévus aux prochaines séances, si chacun est réussi. Pour information : ces
        lignes ne se touchent pas."""
        a = app()
        box = self.program
        box.clear_widgets()
        box.add_widget(section("Au programme"))
        book = open_book()
        titles = {p["score_id"]: p["title"] for p in book.pieces()}
        if not titles:
            box.add_widget(label("Le contenu de vos séances s'affichera ici quand vous aurez choisi un "
                                 "morceau dans « Apprendre un morceau ».", size="14sp",
                                 color=theme.MUTED))
            return
        today = date.today()
        days = planning.next_days(self.plan, self._minutes(), today, SESSIONS)
        rows = programme(book.tracks(), days, passages_per_session(self.plan.goal_minutes))
        for day, tracks in rows:
            if not tracks:
                continue
            box.add_widget(label(day_title(day, today), size="14sp", bold=True))
            title = None
            for t in tracks:
                if t["score_id"] != title:
                    title = t["score_id"]
                    box.add_widget(label(titles[title], size="13sp", color=theme.MUTED))
                box.add_widget(label(f"{passage_title(t, a.load_score(title))} · "
                                     f"{HAND_TITLES[t['hand']].lower()}", size="14sp"))
        box.add_widget(label("Le programme s'adapte à vos réussites. Pour travailler, passez par "
                             "l'accueil." if days else "Choisissez au moins un jour.", size="12sp",
                             color=theme.MUTED))

    # ------------------------------------------------------------- réglages
    def _set(self, **changes):
        for k, v in changes.items():
            setattr(self.plan, k, v)
        self._refresh()

    def save(self):
        """Enregistre les onglets modifiés, et crée le planning des morceaux s'il est affiché."""
        a = app()
        kinds = self.changed
        if self.creating and PIECE not in kinds:
            kinds.append(PIECE)
        if any(self.drafts[k].enabled for k in kinds):
            reminders.request_notification_permission()
        for kind in kinds:
            plan = replace(self.drafts[kind])
            (a.save_piece_plan if kind == PIECE else a.save_plan)(plan)
        self._load(*kinds)
        self.build()

    def ask_leave(self):
        """Retour avec des changements non enregistrés : on demande quoi en faire."""
        if not self.changed:
            return False

        def leave(keep):
            if keep:
                self.save()
            else:
                self._load(SOLFEGE, PIECE)
            app().go_back()
        confirm("Enregistrer le planning ?", "Vos changements ne sont pas encore enregistrés.",
                [("Enregistrer", lambda: leave(True), True),
                 ("Ne pas enregistrer", lambda: leave(False), False), ("Annuler", None, False)])
        return True

    def _refresh(self):
        p = self.plan
        if self.pieces:
            self._fill_program()
        b = self.save_button
        waiting = bool(self.changed) or self.creating
        b.text = "Créer mon planning" if self.creating else "Enregistrer" if waiting else "Enregistré"
        b.disabled = not waiting
        b.bg = theme.ACCENT if waiting else theme.BORDER
        nxt = p.next_reminder(datetime.now())
        if not p.enabled:
            self.next_label.text = "Rappels désactivés."
        elif nxt is None:
            self.next_label.text = "Choisissez au moins un jour."
        else:
            when = f"{DAY_NAMES[nxt.weekday()].lower()} à {nxt:%H:%M}"
            note = "" if reminders.IS_ANDROID else " (les notifications ne fonctionnent que sur Android)"
            draft = self.creating or self.tab.value in self.changed
            start = "Prochain rappel, une fois enregistré" if draft else "Prochain rappel"
            self.next_label.text = f"{start} : {when}{note}"
