from dataclasses import replace
from datetime import date, datetime

from kivy.metrics import dp

from ...core import planning
from ...core.i18n import Options, labelled, lower_first, tr, trn
from ...core.planning import DAY_NAMES, PracticePlan
from ...core.practice import PIECE
from ...core.storage import SOLFEGE
from ...platform import reminders
from .. import theme
from ..widgets import (
    SUBJECT_ICONS, Card, DotRow, Segmented, Stepper, SwitchRow, TimeField, app, confirm, primary,
    secondary,
)
from .base import ScrollScreen, label, section
from .home import week_dots

FOLLOW_UPS = Options([(60, "1 h après"), (120, "2 h après"), (180, "3 h après")])


TABS = Options([(SOLFEGE, "Solfège"), (PIECE, "Morceaux")])


class PlanScreen(ScrollScreen):
    """Réglage de deux plannings indépendants : le solfège, et les morceaux si on en crée un.

    Rien n'est appliqué avant « Enregistrer » : chaque onglet modifie un brouillon, gardé en
    passant d'un onglet à l'autre. L'écran ne lance aucun travail (voir l'accueil)."""

    title = "Planning"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.drafts, self.initial = {}, {}
        self.tab = Segmented(options=TABS, icons=SUBJECT_ICONS, value=SOLFEGE)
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
        if not self.drafts:  # onglet choisi par la séance du jour, avant la première ouverture
            return
        self.build()
        self.scroll.scroll_y = 1

    def build(self):
        p = self.plan
        c = self.content
        c.clear_widgets()
        c.add_widget(self.tab)

        card = Card()
        card.add_widget(label(tr("Fixez vos jours au piano et un objectif : le temps passé sur vos "
                                 "morceaux est suivi ici, à part du solfège.") if self.pieces else
                              tr("Fixez vos jours de séance et un objectif : l'appli vous le rappelle "
                                 "et suit si vous le respectez."), size="13sp", color=theme.MUTED))
        enabled = SwitchRow(tr("Rappels activés"), tr("Notification à l'heure choisie, les jours prévus"),
                            active=p.enabled, icon="bell")
        enabled.bind(active=lambda _w, v: self._set(enabled=v))
        card.add_widget(enabled)

        card.add_widget(section(tr("Jours de séance"), "days"))
        letters = planning.day_letters()
        days = Segmented(options=[(i, letters[i]) for i in range(7)], multi=True,
                         values=[i for i, on in enumerate(p.days) if on], spacing=dp(4))
        days.bind(values=lambda _w, v: self._set(days=[i in v for i in range(7)]))
        card.add_widget(days)

        card.add_widget(section(tr("Heure du rappel"), "clock"))
        self.time_field = TimeField(hour=p.hour, minute=p.minute, title=tr("Heure du rappel"))
        self.time_field.bind(on_pick=lambda _w, h, m: self._set(hour=h, minute=m))
        card.add_widget(self.time_field)

        card.add_widget(section(tr("Objectif par séance"), "count"))
        goal = Stepper(value=p.goal_minutes, minimum=5, maximum=90, step=5, 
                       fmt=lambda v: tr("{n} minutes", n=int(v)))
        goal.bind(value=lambda _w, v: self._set(goal_minutes=int(v)))
        card.add_widget(goal)

        follow = SwitchRow(tr("Relance si la séance n'est pas faite"),
                           tr("Second rappel si l'objectif du jour n'est pas atteint"),
                           active=p.follow_up, icon="bell_again")
        follow.bind(active=lambda _w, v: self._set(follow_up=v))
        card.add_widget(follow)
        delay = Segmented(options=FOLLOW_UPS, value=p.follow_up_delay_min)
        delay.bind(value=lambda _w, v: self._set(follow_up_delay_min=v))
        card.add_widget(delay)
        self.next_label = label("", size="13sp", color=theme.MUTED)
        card.add_widget(self.next_label)
        c.add_widget(card)

        if not self.creating:
            c.add_widget(self._regularity_card())
        if self.pieces and not self.creating:
            c.add_widget(secondary(tr("Supprimer ce planning"), self._remove, height=dp(46), fg=theme.BAD,
                                   icon="delete"))
        self.save_button = primary("", self.save, icon="save", height=dp(54),
                                   disabled_color=theme.MUTED)
        self.set_footer(self.save_button)
        self._refresh()

    def _regularity_card(self):
        """Suivi du planning enregistré : le brouillon n'y change rien."""
        p = app().piece_plan if self.pieces else app().plan
        today = date.today()
        minutes = self._minutes()
        card = Card()
        card.add_widget(section(tr("Assiduité"), "days_done"))
        week = DotRow()
        week.dots = week_dots(planning.week_statuses(p, minutes, today))
        card.add_widget(week)
        streak = planning.streak(p, minutes, today)
        comp = planning.compliance(p, minutes, today)
        parts = [trn("Série en cours : {n} séance respectée",
                     "Série en cours : {n} séances respectées", streak)]
        if comp is not None:
            parts.append(tr("Planning respecté sur 4 semaines : {n} %", n=f"{comp * 100:.0f}"))
        card.add_widget(label("\n".join(parts), size="14sp"))
        legend = (tr("Vert plein : objectif atteint · vert sombre : séance bonus · orange : séance "
                     "trop courte · rouge : séance manquée · bleu : à faire") if theme.DARK else
                  tr("Vert plein : objectif atteint · vert clair : séance bonus · orange : séance "
                     "trop courte · rouge : séance manquée · bleu : à faire"))
        card.add_widget(label(legend, size="12sp", color=theme.MUTED))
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
        confirm(tr("Supprimer ce planning ?"), tr("Vos morceaux et leur avancement restent. Le temps passé "
                   "au piano comptera de nouveau avec le solfège."),
                [(tr("Supprimer"), do, True, "delete"), (tr("Annuler"), None, False)])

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
        confirm(tr("Enregistrer le planning ?"), tr("Vos changements ne sont pas encore enregistrés."),
                [(tr("Enregistrer"), lambda: leave(True), True, "save"),
                 (tr("Ne pas enregistrer"), lambda: leave(False), False, "leave"), (tr("Annuler"), None, False)])
        return True

    def _refresh(self):
        p = self.plan
        b = self.save_button
        waiting = bool(self.changed) or self.creating
        b.text = tr("Enregistrer") if waiting else tr("Enregistré")
        b.disabled = not waiting
        b.bg = theme.ACCENT if waiting else theme.BORDER
        b.fg = theme.ON_ACCENT if waiting else theme.MUTED
        b.icon = "save" if waiting else "check"
        nxt = p.next_reminder(datetime.now())
        if not p.enabled:
            self.next_label.text = tr("Rappels désactivés.")
        elif nxt is None:
            self.next_label.text = tr("Choisissez au moins un jour.")
        else:
            when = tr("{day} à {time}", day=lower_first(DAY_NAMES[nxt.weekday()]), time=f"{nxt:%H:%M}")
            note = "" if reminders.IS_ANDROID else " " + tr("(les notifications ne fonctionnent que sur Android)")
            draft = self.creating or self.tab.value in self.changed
            start = tr("Prochain rappel, une fois enregistré") if draft else tr("Prochain rappel")
            self.next_label.text = labelled(start, when + note)
