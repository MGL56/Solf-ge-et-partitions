"""« Mon parcours » : niveau en solfège et au piano, et prochaine étape de chacun."""
from kivy.graphics import Color, Ellipse
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from ...core import course, levels
from ...core.course import LESSON, NOTES, SPEED
from ...core.exercise import COUNT, READ, TEMPO, TIMED, ExerciseConfig
from ...core.i18n import Table, lower_first, tr, trn
from ...core.journey import CHOOSE, Journey
from ...core.levels import PASSAGE, PIANO, SOLFEGE
from ...core.pieces import HAND_TITLES
from .. import theme
from ..widgets import (
    SUBJECT_ICONS, Card, FoldPanel, LevelBar, ModeIcon, Segmented, app, confirm, primary, secondary,
)
from .base import ScrollScreen, label, section
from .path import path_config
from .pieces import TapCard, chevron, open_book, passage_title, text_column
from .theory import LessonBadge

ICONS = {LESSON: "book", NOTES: "notes", PASSAGE: "piano", CHOOSE: "score"}
PACE = Table({SOLFEGE: "Plus vous répondez vite et juste, plus vous avancez vite.",
        PIANO: "Le tempo suit votre réponse : «\u00a0Facile\u00a0», «\u00a0Réussi\u00a0» ou «\u00a0Difficile\u00a0»."})


def open_journey():
    """Parcours à jour. ``open_book`` complète d'abord les carnets d'avant le suivi par main."""
    open_book()
    a = app()
    return Journey(a.storage, a.catalogue.pieces)


def describe(action):
    """Texte sous le titre d'une étape ; celui d'un passage dépend de la partition."""
    if action.kind != PASSAGE:
        return action.detail
    p = open_book().track(action.params["passage"], action.params["hand"])
    score = app().load_score(p["score_id"])
    text = f"{passage_title(p, score)} · {lower_first(HAND_TITLES[p['hand']])}"
    bpm = action.params.get("bpm")
    return f"{text} · {bpm} bpm" if bpm else text


def readable(action):
    """Faux si la partition du passage ne peut plus être lue."""
    p = open_book().track(action.params["passage"], action.params["hand"])
    return p is not None and app().load_score(p["score_id"]) is not None


def icon(action):
    return action.params["mode"] if action.kind == SPEED else ICONS[action.kind]


def launch(kind, params, goal="", minutes=0):
    """Ouvre l'exercice d'une étape. ``minutes`` : durée prévue par la séance du jour. Renvoie
    faux si le passage n'existe plus."""
    a = app()
    if kind == LESSON:
        if params.get("quiz"):
            a.open_quiz_of(params["lesson"])
        else:
            a.open_lesson(params["lesson"])
    elif kind == NOTES:
        if params.get("focus"):
            config = ExerciseConfig(clefs=(params["track"],), octaves=params["octaves"],
                                    page_size=5, focus=tuple(tuple(f) for f in params["focus"]))
        else:
            config = path_config(params["track"], params["level"], params["task"], params["octaves"])
        config.goal, config.mode, config.note_count = goal, COUNT, params["count"]
        if minutes:
            config.mode, config.duration_s = TIMED, minutes * 60
        a.start_exercise(config)
    elif kind == SPEED:
        clefs, octaves = tuple(params["clefs"]), params["octaves"]
        config = (path_config(params["track"], params["level"], READ, octaves) if params["track"]
                  else ExerciseConfig(clefs=clefs, octaves=octaves, page_size=5))
        config.content, config.key = params["content"], params["key"]
        config.accidentals = params["accidentals"]
        config.goal, config.mode = goal, params["mode"]
        if config.mode == TEMPO:
            config.accelerate = True
        else:
            config.duration_s = max(params["seconds"], minutes * 60)
        config.scroll_npm = params.get("npm", config.scroll_npm)
        a.start_exercise(config)
    elif kind == PASSAGE:
        return a.open_passage(params["passage"], params["hand"], minutes, params.get("bpm"))
    elif open_book().pieces() and params["level"] <= 1:
        a.go("library")
    else:
        a.go("catalogue")
    return True


def start_next(subject):
    """Lance la prochaine étape, ou montre le parcours s'il est terminé."""
    a = app()
    action = open_journey().next(subject)
    if action is None or not launch(action.kind, action.params, action.goal):
        a.back_to_journey()


def announce(states):
    """Fenêtre quand un niveau vient d'être passé."""
    a = app()
    for state in levels.take_news(a.storage, states):
        subject = levels.SUBJECT_TITLES[state.subject]
        if state.completed:
            title, text = tr("{subject} : parcours terminé !", subject=subject), tr("Vous avez atteint tous les objectifs.")
        else:
            title = tr("{subject} : niveau {number} !", subject=subject, number=state.number)
            text = tr("« {title} » : de nouvelles étapes vous attendent.", title=state.title)

        def show(subject=state.subject):
            a.open_journey(subject)

        confirm(title, text, [(tr("Voir mon parcours"), show, True, "path"),
                              (tr("Continuer"), None, False, "play")])


class PendingBadge(LessonBadge):
    """Même pastille, avec l'anneau de l'étape en cours."""

    def _draw(self, *_):
        super()._draw()
        self.canvas.before.clear()
        if not self.done:
            with self.canvas.before:
                Color(*theme.OCHRE)
                Ellipse(pos=(self.x - dp(2), self.y - dp(2)),
                        size=(self.width + dp(4), self.height + dp(4)))


class JourneyScreen(ScrollScreen):
    title = "Mon parcours"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.subject = SOLFEGE
        self.tab = Segmented(options=list(levels.SUBJECT_TITLES.items()), icons=SUBJECT_ICONS, value=SOLFEGE)
        self.tab.bind(value=self._tab_changed)

    def open(self, subject):
        self.tab.value = subject
        self.scroll.scroll_y = 1

    def _tab_changed(self, _w, value):
        self.subject = value
        self.refresh()
        self.scroll.scroll_y = 1

    def on_pre_enter(self, *_):
        app().daily_index = None
        self.refresh()

    def tour_targets(self):
        # Ordre de ``refresh`` : onglets, niveau, puis la prochaine étape s'il en reste une.
        tab, level, following, *_ = reversed(self.content.children)
        return {"tab": tab, "level": level,
                "next": following if self.path.next(self.subject) else None}

    def on_enter(self, *_):
        announce(self.path.states)

    def refresh(self):
        self.path = path = open_journey()
        state = path.states[self.subject]
        c = self.content
        c.clear_widgets()
        c.add_widget(self.tab)
        c.add_widget(self._level_card(state))
        action = path.next(self.subject)
        if action:
            c.add_widget(self._next_card(action))
        if self.subject == SOLFEGE:
            self._add_parts(c, state, action)
            return
        c.add_widget(section(tr("Étapes du niveau"), "path"))
        for i, goal in enumerate(state.goals, 1):
            c.add_widget(self._goal_row(i, goal, action))
        self._level_buttons(c, state)
        for index in range(state.index + 1, len(state.levels)):
            c.add_widget(section(tr("Niveau {number} · {title}", number=index + 1, title=levels.TITLES[index])))
            card = Card(spacing=dp(6))
            for goal in state.levels[index]:
                card.add_widget(label(goal.goal.title, size="14sp",
                                      color=theme.GOOD if goal.done else theme.MUTED))
            c.add_widget(card)

    def _add_parts(self, c, state, action):
        """Les dix niveaux de la partie en cours, puis les autres parties, repliées."""
        def rows(part):
            first = part * course.PART_SIZE
            return [self._goal_row(i + 1, state.levels[i][0], action, i in state.skipped)
                    for i in range(first, first + course.PART_SIZE)]

        c.add_widget(section(state.title, "path"))
        for row in rows(state.part):
            c.add_widget(row)
        self._level_buttons(c, state)
        c.add_widget(section(tr("Tout le parcours")))
        for part, title in course.PARTS.items():
            if part == state.part:
                continue

            def fill(body, part=part):
                for row in rows(part):
                    body.add_widget(row)

            def summary(part=part):
                first = part * course.PART_SIZE
                done = sum(goals[0].done for goals in state.levels[first:first + course.PART_SIZE])
                text = tr("Niveaux {first} à {last}", first=first + 1, last=first + course.PART_SIZE)
                return f"{text} · " + tr("{n} sur {total}", n=done, total=course.PART_SIZE) if done else text

            panel = FoldPanel(title, self.scroll, fill, summary)
            panel.refresh()
            c.add_widget(panel)

    def _ask_level(self, index):
        """Niveau touché dans la liste : le faire une fois, ou y placer le parcours."""
        state = self.path.states[SOLFEGE]
        goal = state.levels[index][0]
        confirm(tr("Niveau {n}", n=index + 1), goal.goal.title, [
            (tr("Faire ce niveau"), lambda: self._launch(self.path.action(goal)), True, "play"),
            (tr("Reprendre le parcours ici"),
             lambda: self._change(lambda storage, s: levels.go_to(storage, s, index), state), False, "path"),
            (tr("Annuler"), None, False)])

    def _level_buttons(self, c, state):
        """Passer un niveau trop simple, ou revenir à un niveau passé trop vite."""
        if state.number < len(state.levels):
            c.add_widget(secondary(tr("Trop simple ? Passer au niveau {number}", number=state.number + 1),
                                   lambda: self._change(levels.skip_level, state), height=dp(48),
                                   icon="next"))
        if state.last_skipped is not None:
            c.add_widget(secondary(tr("Trop difficile ? Revenir au niveau {number}", number=state.last_skipped + 1),
                                   lambda: self._change(levels.go_back, state), height=dp(48),
                                   icon="back"))

    def _change(self, change, state):
        storage = app().storage
        change(storage, state)
        levels.take_news(storage, open_journey().states)  # voulu : rien à annoncer
        self.refresh()
        self.scroll.scroll_y = 1

    def _level_card(self, state):
        card = Card(spacing=dp(8))
        head = BoxLayout(size_hint_y=None, height=dp(26))
        solfege = self.subject == SOLFEGE  # le nom de la partie est écrit plus bas
        title = (tr("Niveau {n}", n=state.number) if solfege else
                 tr("Niveau {number} · {title}", number=state.number, title=state.title))
        head.add_widget(label(title, size="18sp", bold=True, height=dp(26)))
        head.add_widget(label(tr("{n} sur {total}", n=state.number, total=len(state.levels)), size="13sp",
                              color=theme.MUTED, halign="right", height=dp(26), size_hint_x=None,
                              width=dp(76)))
        card.add_widget(head)
        card.add_widget(LevelBar(value=state.share, color=theme.GOOD))
        skips = self.path.skips() if self.subject == SOLFEGE else 0
        if state.completed:
            text = tr("Tous les objectifs sont atteints. La séance du jour continue avec des révisions.")
        elif skips:
            text = trn("Vous avancez vite : {n} niveau sauté en 7 jours.",
                       "Vous avancez vite : {n} niveaux sautés en 7 jours.", skips)
        else:
            text = PACE[self.subject]
        card.add_widget(label(text, size="13sp",
                              color=theme.GOOD if skips or state.completed else theme.MUTED))
        return card

    def _next_card(self, action):
        card = Card(spacing=dp(10))
        card.add_widget(label(tr("Prochaine étape"), size="13sp", bold=True, color=theme.ACCENT))
        row = BoxLayout(size_hint_y=None, spacing=dp(12))
        row.bind(minimum_height=row.setter("height"))
        row.add_widget(ModeIcon(kind=icon(action), pos_hint={"center_y": 0.5}))
        row.add_widget(text_column(label(action.title, size="17sp", bold=True),
                                   label(describe(action), size="13sp", color=theme.MUTED)))
        card.add_widget(row)
        card.add_widget(primary(tr("Choisir un morceau") if action.kind == CHOOSE else tr("Commencer"),
                                lambda: self._launch(action), height=dp(50),
                                icon="piano" if action.kind == CHOOSE else "play"))
        if self.path.can_test(action):
            card.add_widget(secondary(tr("Je sais déjà faire : passer le test"),
                                      lambda: self._test(action), height=dp(44), icon="quiz"))
        return card

    def _goal_row(self, number, state, action, skipped=False):
        current = action is not None and action.goal == state.goal.id
        if self.subject == SOLFEGE:  # un seul exercice par niveau : le résultat dès qu'il y en a un
            detail = state.goal.hint
            if skipped and not state.done:
                detail = f"{tr('Passé')} · {detail}"
            elif state.count and not state.done and state.goal.kind != NOTES:
                detail = state.text
        else:
            detail = state.text if state.done else f"{state.text} · {state.goal.hint}"
        badge = (PendingBadge if current else LessonBadge)(number, state.done)
        texts = text_column(label(state.goal.title, size="15sp", bold=True),
                            label(detail, size="13sp",
                                  color=theme.GOOD if state.done else theme.MUTED))
        kw = dict(orientation="horizontal", padding=(dp(14), dp(10)), spacing=dp(12))
        if self.subject == SOLFEGE and not current and not state.done:
            card = TapCard(lambda: self._ask_level(number - 1), **kw)
        elif state.done and self.subject != SOLFEGE:
            card = Card(**kw)
        else:  # un niveau de solfège réussi peut se refaire
            card = TapCard(lambda: self._launch(self.path.action(state)), **kw)
        card.add_widget(badge)
        card.add_widget(texts)
        if not state.done:
            card.add_widget(chevron())
        return card

    def _launch(self, action):
        if action and not launch(action.kind, action.params, action.goal):
            confirm(tr("Passage introuvable"), tr("La partition a changé ou n'est plus lisible."),
                    [("OK", None, True)])

    def _test(self, action):
        state = next(g for goals in self.path.states[self.subject].levels for g in goals
                     if g.goal.id == action.goal)
        self._launch(self.path.action(state, test=True))
