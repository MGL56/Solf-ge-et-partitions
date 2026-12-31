from datetime import date

from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget

from ...core import daily, planning
from ...core.exercise import READ, TIMED, ExerciseConfig
from ...core.i18n import N_, tr, trn
from ...core.levels import PIANO, SOLFEGE, SUBJECT_TITLES
from ...core.mastery import note_mastery, weak_group
from ...core.notes import TREBLE, Note, note_range, staff_position
from ...core.path import level_notes, track_for
from ...core.practice import PIECE
from .. import theme
from ..staff import NoteColumns, StaffItem, StaffView
from ..widgets import (
    MODE_ICONS, SUBJECT_ICONS, Card, DotRow, HalvesLegend, IconButton, LevelBar, ModeIcon, app,
    fit_words, primary,
)
from .daily import part_done, todays_session
from .journey import announce, open_journey
from .base import label
from .path import path_octaves
from .pieces import TapCard, chevron, open_book, text_column


def _status_style():
    return {
        planning.DONE: (theme.GOOD, theme.GOOD),
        planning.EXTRA: (theme.GOOD_SOFT, theme.GOOD),
        planning.PARTIAL: (theme.with_alpha(theme.WARN, 0.25), theme.WARN),
        planning.MISSED: (theme.BAD_SOFT, theme.BAD),
        planning.PENDING: (theme.CARD, theme.BLUE),
        planning.REST: (theme.PAPER, theme.BORDER),
    }


# Rubriques de l'accueil : icône, titre, écran. La première prend toute la largeur.
RUBRICS = (
    ("piano", N_("Morceaux"), "library"),
    ("notes", N_("Exercices de solfège"), "exercises"),
    ("book", N_("Théorie"), "theory"),
)


def week_dots(statuses):
    style = _status_style()
    letters = planning.day_letters()
    return [(*style[s], letters[i]) for i, s in enumerate(statuses)]


def week_half_dots(halves):
    """Pastilles en deux moitiés : solfège à gauche, piano à droite."""
    style = _status_style()
    letters = planning.day_letters()
    return [(*zip(style[left], style[right]), letters[i]) for i, (left, right) in enumerate(halves)]


class NavTile(ButtonBehavior, Card):
    """Tuile de navigation : icône au-dessus d'un court libellé."""

    def __init__(self, icon, text, screen, **kw):
        kw.setdefault("padding", (dp(4), dp(10), dp(4), dp(6)))
        kw.setdefault("spacing", dp(6))
        super().__init__(**kw)
        self.screen = screen
        self.add_widget(ModeIcon(kind=icon, pos_hint={"center_x": 0.5}))
        self.add_widget(fit_words(label(text, size="13sp", halign="center", height=dp(20))))
        self.bind(state=self._update_bg)

    def _update_bg(self, *_):
        self.bg = theme.ACCENT_SOFT if self.state == "down" else theme.CARD

    def on_release(self):
        app().go(self.screen)


def _tile_label(text, color):
    return label(text, size="13sp", bold=True, color=color)


class RubricTile(TapCard):
    """Grande rubrique : icône et titre côte à côte. La grille fixe la hauteur. ``wide`` : tuile
    sur toute la largeur, avec une ligne de détail (``detail``) et un chevron."""

    def __init__(self, icon, title, screen, wide=False, **kw):
        super().__init__(lambda: app().go(screen), orientation="horizontal",
                         padding=(dp(10), dp(8)), spacing=dp(10), size_hint_y=1, **kw)
        self.add_widget(ModeIcon(kind=icon, size=(dp(40), dp(40)), pos_hint={"center_y": 0.5}))
        texts = [fit_words(label(title, size="16sp" if wide else "14sp", bold=True))]
        if wide:
            self.detail = label("", size="13sp", color=theme.MUTED)
            texts.append(self.detail)
        self.add_widget(text_column(*texts))
        if wide:
            self.add_widget(chevron())


def note_staff(notes, height, spaces):
    """Petite portée avec le nom des notes ``(clé, degré)``, toutes de la même clé."""
    clef = notes[0][0]
    positions = [staff_position(Note(step), clef) for _, step in notes]
    staff = StaffView(mode=clef, size_hint_y=None, height=height, min_width_spaces=spaces,
                      max_space=dp(9), pos_range=[min(-2, *positions), max(8, *positions)])

    def place(*_):
        staff.items = [StaffItem(clef, pos, staff.slot_x(i, len(notes)),
                                 label=Note(step).name(app().naming), label_color=theme.INK)
                       for i, (pos, (_, step)) in enumerate(zip(positions, notes))]

    staff.bind(size=place)
    place()
    return staff


def suggestion_card(target, title, color, *widgets, action):
    """Carte touchable d'une suggestion : titre en couleur, contenu, action en bas."""
    card = TapCard(target, padding=(dp(12), dp(10)), spacing=dp(4), size_hint_y=1)
    card.add_widget(_tile_label(title, color))
    for w in widgets:
        card.add_widget(w)
    if all(w.size_hint_y is None for w in widgets):
        card.add_widget(Widget())  # pousse l'action en bas de la carte
    card.add_widget(_tile_label(f"{action} \u203A", color))
    return card


def resume_link(icon, kicker, title, detail, target):
    card = TapCard(target, orientation="horizontal", padding=(dp(14), dp(12)), spacing=dp(12))
    card.add_widget(ModeIcon(kind=icon, pos_hint={"center_y": 0.5}))
    card.add_widget(text_column(_tile_label(kicker, theme.named(MODE_ICONS[icon][2])),
                                label(title, size="16sp", bold=True),
                                label(detail, size="13sp", color=theme.MUTED)))
    card.add_widget(chevron())
    return card


class HomeScreen(Screen):
    """Accueil : tient sur une page de téléphone. Il ne défile que sur un petit écran.

    En haut, la prochaine étape du parcours, puis la journée, les suggestions du moment et les
    rubriques. Une suggestion sans contenu n'est pas affichée.
    """

    def __init__(self, **kw):
        super().__init__(**kw)
        self.scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        c = self.content = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10),
                                     padding=(dp(16), dp(12), dp(16), dp(12)))
        c.bind(minimum_height=c.setter("height"))
        self.scroll.add_widget(c)
        self.add_widget(self.scroll)
        self.suggestions = None

        # Objectif du jour et semaine
        goal_card = self.goal_card = Card(padding=(dp(16), dp(12)), spacing=dp(8))
        head = BoxLayout(size_hint_y=None, height=dp(26))
        head.add_widget(label(tr("Aujourd'hui"), size="16sp", bold=True, height=dp(26)))
        self.goal_value = label("", size="15sp", color=theme.MUTED, halign="right", height=dp(26))
        head.add_widget(self.goal_value)
        goal_card.add_widget(head)
        self.goal_bar = LevelBar()
        goal_card.add_widget(self.goal_bar)
        # Présent seulement avec un planning des morceaux.
        self.piece_goal = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(34),
                                    spacing=dp(4))
        self.piece_value = label("", size="15sp", color=theme.MUTED, halign="right", height=dp(22))
        self.piece_bar = LevelBar()
        self.piece_goal.add_widget(self.piece_value)
        self.piece_goal.add_widget(self.piece_bar)
        self.week = DotRow()
        goal_card.add_widget(self.week)
        # Présente seulement quand les pastilles sont en deux moitiés.
        self.week_legend = HalvesLegend(SUBJECT_TITLES[SOLFEGE], SUBJECT_TITLES[PIANO])
        # La séance du jour, en deux parties qui se lancent l'une sans l'autre.
        goal_card.add_widget(label(tr("Séance du jour"), size="14sp", bold=True))
        row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        self.daily_buttons = {}
        for part in daily.PARTS:
            button = self.daily_buttons[part] = IconButton(
                text=SUBJECT_TITLES[part], icon=SUBJECT_ICONS[part], height=dp(48))
            button.bind(on_release=lambda _b, p=part: app().open_daily(p))
            row.add_widget(button)
        goal_card.add_widget(row)

        # Les grandes rubriques de l'appli
        self.rubrics = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        self.rubric_tiles = {}
        row = BoxLayout(spacing=dp(8))
        for i, (icon, title, screen) in enumerate(RUBRICS):
            tile = self.rubric_tiles[screen] = RubricTile(icon, tr(title), screen, wide=i == 0)
            (row if i else self.rubrics).add_widget(tile)
        self.rubrics.add_widget(row)

        self.nav = GridLayout(cols=4, spacing=dp(8), size_hint_y=None)
        self.nav.bind(minimum_height=self.nav.setter("height"))
        self.nav.add_widget(NavTile("stats", tr("Progrès"), "stats"))
        self.nav.add_widget(NavTile("plan", tr("Planning"), "plan"))
        self.nav.add_widget(NavTile("settings", tr("Réglages"), "settings"))
        self.nav.add_widget(NavTile("help", tr("Aide"), "support"))

        self._fit = Clock.create_trigger(self._spread, -1)
        self.scroll.bind(height=self._fit)
        c.bind(minimum_height=self._fit)

    def _spread(self, *_):
        """Agrandit les tuiles puis aère les blocs sur un grand écran, les resserre sur un petit."""
        c = self.content
        # Tuiles : (grille, hauteur mini, hauteur maxi, nombre de rangées)
        grids = [(self.rubrics, dp(60), dp(84), 2)]
        if self.suggestions is not None:
            grids.append((self.suggestions, dp(150), dp(176), 1))
        flexible = [g for g, *_ in grids]
        gaps = len(c.children) - 1
        rows_gap = self.rubrics.spacing
        free = (self.scroll.height - c.padding[1] - c.padding[3] - dp(10) * gaps - rows_gap
                - sum(w.height for w in c.children if w not in flexible))
        low = sum(lo * rows for _, lo, _, rows in grids)
        high = sum(hi * rows for _, _, hi, rows in grids)
        share = min(1.0, max(0.0, (free - low) / (high - low)))
        for grid, lo, hi, rows in grids:
            row = lo + (hi - lo) * share
            grid.height = row * rows + rows_gap * (rows - 1)
        left = free - low - (high - low) * share
        c.spacing = max(dp(8), min(dp(18), dp(10) + left / gaps))

    def on_pre_enter(self, *_):
        self.refresh()

    def on_enter(self, *_):
        announce(self.path.states)

    def refresh(self):
        a = app()
        a.daily_index = None
        mastery = note_mastery(a.storage.answer_rows(task=READ))
        minutes = a.storage.minutes_by_day()
        beginner = not mastery and not minutes
        learning = len(open_book().pieces())
        self.rubric_tiles["library"].detail.text = self._pieces_detail(learning)
        beginner = beginner and not learning
        self.path = open_journey()
        beginner = beginner and not self.path.lessons  # une leçon ne laisse pas de temps
        top = self.start_card = self._first_notes() if beginner else self._journey_card()
        self.suggestions = self._suggestions(mastery, beginner)
        c = self.content
        c.clear_widgets()
        for w in (top, self.goal_card, self.suggestions, self.rubrics, self.nav):
            if w is not None:
                c.add_widget(w)
        self._refresh_today(beginner)
        self._fit()

    @staticmethod
    def _pieces_detail(learning):
        mine = len(app().library.split_scores()[0])
        parts = [tr("{n} en cours", n=learning)] if learning else []
        if mine:
            parts.append(trn("{n} partition importée", "{n} partitions importées", mine))
        return " · ".join(parts) or tr("À écouter, à apprendre, ou à importer")

    def tour_targets(self):
        *tools, support = reversed(self.nav.children)
        return {"start": self.start_card, "today": self.goal_card, "suggestions": self.suggestions,
                "tools": tools, "help": support, **self.rubric_tiles}

    # ----------------------------------------------------------------- parcours
    def _journey_card(self):
        """Prochaine étape du parcours : solfège d'abord, piano si le solfège est terminé."""
        states = self.path.states
        subject = next((s for s in states if not states[s].completed), SOLFEGE)
        action = self.path.next(subject)
        detail = " · ".join(tr("{subject} : niveau {n}", subject=SUBJECT_TITLES[s],
                               n=state.number)
                            for s, state in states.items())
        return resume_link("path", tr("Mon parcours"), action.title if action else tr("Terminé"), detail,
                           lambda: app().open_journey(subject))

    @staticmethod
    def _landmarks():
        return level_notes(track_for(TREBLE, path_octaves(READ)), 0)

    def _first_notes(self):
        """Tout premier lancement : les notes repères, avant toute autre chose."""
        card = Card(padding=(dp(16), dp(12)), spacing=dp(6))
        card.add_widget(_tile_label(tr("Pour commencer"), theme.ACCENT))
        card.add_widget(label(tr("Vos premières notes"), size="19sp", bold=True))
        card.add_widget(label(tr("Des repères pour retrouver toutes les autres."), size="14sp",
                              color=theme.MUTED))
        card.add_widget(note_staff(self._landmarks(), dp(104), 12))
        card.add_widget(primary(tr("Commencer"), lambda: app().open_journey(SOLFEGE), height=dp(48),
                                icon="play"))
        return card

    # -------------------------------------------------------------- suggestions
    def _suggestions(self, mastery, beginner):
        cards = [] if beginner else [w for w in (self._weak_card(mastery), self._lesson_card()) if w]
        if not cards:
            return None
        row = GridLayout(cols=len(cards), spacing=dp(8), size_hint_y=None, height=dp(150))
        for card in cards:
            row.add_widget(card)
        return row

    def _weak_card(self, mastery):
        if not mastery:  # un morceau commencé, mais encore aucune note lue
            return suggestion_card(lambda: app().open_path(READ), tr("Vos premières notes"), theme.BLUE,
                                   NoteColumns(self._landmarks(), app().naming), action=tr("Commencer"))
        notes = weak_group(mastery)
        if not notes:
            return None
        return suggestion_card(lambda: self._practise(notes), tr("À renforcer"), theme.BLUE,
                               NoteColumns(notes, app().naming), action=tr("S'entraîner 2 min"))

    def _practise(self, notes):
        steps = {step for _, step in notes}
        clef = notes[0][0]
        octaves = next((o for o in (1, 2, 3)
                        if steps <= {n.step for n in note_range(clef, o)}), 3)
        app().start_exercise(ExerciseConfig(mode=TIMED, task=READ, clefs=(clef,), octaves=octaves,
                                            duration_s=120, focus=tuple(notes)))

    def _lesson_card(self):
        """Prochaine leçon de théorie, ou rien si elles sont toutes acquises."""
        a = app()
        lesson = a.lesson_of_the_day()
        if lesson is None:
            return None
        return suggestion_card(lambda: a.open_lesson(lesson["id"]), tr("La notion du jour"),
                               theme.OCHRE, label(lesson["title"], size="15sp", bold=True),
                               label(lesson["summary"], size="13sp", color=theme.MUTED),
                               action=tr("Lire"))

    # -------------------------------------------------------------- aujourd'hui
    def _refresh_today(self, beginner):
        a = app()
        minutes = a.solfege_minutes()
        # Au premier lancement, « Commencer » est la seule action mise en avant.
        session = todays_session(self.path)
        for part, b in self.daily_buttons.items():
            b.checked = part_done(session, part)
            quiet = beginner or daily.next_step(session, part) is None
            b.bg, b.fg, b.border_color = ((theme.CARD, theme.INK, theme.BORDER) if quiet else
                                          (theme.ACCENT, theme.ON_ACCENT, (0, 0, 0, 0)))
        today = date.today()
        plan = a.plan
        done = minutes.get(today.isoformat(), 0.0)
        goal = plan.goal_minutes
        self.goal_value.text = f"{done:.0f} / {goal} min"
        self.goal_bar.value = done / goal if goal else 0
        self.goal_bar.color = theme.GOOD if done >= goal else theme.ACCENT

        worked = a.storage.minutes_by_day(PIECE)
        halves = planning.week_halves(plan, a.piece_plan, a.storage.minutes_by_day(), worked, today)
        pieces = a.piece_plan
        card = self.goal_card
        if self.piece_goal.parent:
            card.remove_widget(self.piece_goal)
        if pieces.since:
            spent = worked.get(today.isoformat(), 0.0)
            self.goal_value.text = tr("Solfège : {progress}", progress=self.goal_value.text)
            if pieces.is_planned(today) or spent:
                self.piece_value.text = tr("Morceaux : {progress}",
                                           progress=f"{spent:.0f} / {pieces.goal_minutes} min")
                self.piece_bar.value = spent / pieces.goal_minutes
                self.piece_bar.color = (theme.GOOD if spent >= pieces.goal_minutes
                                        else theme.ACCENT)
                card.add_widget(self.piece_goal, index=card.children.index(self.goal_bar))
        if self.week_legend.parent:
            card.remove_widget(self.week_legend)
        if pieces.since or any(piano != planning.REST for _, piano in halves):
            self.week.dots = week_half_dots(halves)
            card.add_widget(self.week_legend, index=card.children.index(self.week))
        else:  # que du solfège : pastilles entières
            self.week.dots = week_dots([solfege for solfege, _ in halves])
