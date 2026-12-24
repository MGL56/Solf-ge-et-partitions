"""Parcours progressif : pistes (clé de sol, clé de fa, les deux, ou l'oreille) et niveaux par notes repères."""
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView

from ...core.exercise import COUNT, EAR, NOTES, READ, TASK_TITLES, ExerciseConfig
from ...core.keys import displayed_accidentals
from ...core.mastery import note_mastery
from ...core.notes import Note, position_range, staff_position
from ...core.path import (
    DEFAULT_OCTAVES, TRACKS_BY_OCTAVES, advance, carry_over, is_mastered, level_notes, level_progress, new_notes, track_for,
    track_states,
)
from .. import theme
from ..staff import StaffItem, StaffView
from ..widgets import Card, DotRow, LevelBar, Segmented, app, primary, secondary
from .base import ScrollScreen, label, section

SESSION_NOTES = 20
OCTAVE_OPTIONS = [(1, "1 octave"), (2, "2 octaves"), (3, "3 octaves")]
OCTAVE_HELP = {1: "La portée seule, sans ligne supplémentaire.",
               2: "Avec le do central et 1 ligne supplémentaire au-dessus et en dessous.",
               3: "Jusqu'à 3 lignes supplémentaires au-dessus et en dessous."}
INTRO = ("On apprend d'abord quelques notes repères, puis leurs voisines deux par deux. "
         "Le niveau suivant se débloque quand toutes les notes vues sont trouvées justes "
         "et sans hésiter.")
EAR_INTRO = ("Une note est jouée après le Do4 : retrouvez-la au clavier. On commence par trois "
             "notes bien distinctes, puis on complète la gamme et on ajoute les touches noires. Le niveau suivant se débloque "
             "quand toutes les notes entendues sont reconnues sans hésiter.")


def _progress_key(task, octaves):
    # Sans suffixe pour l'étendue par défaut : progression d'avant le choix de l'étendue.
    return f"path_{task}" if octaves == DEFAULT_OCTAVES else f"path_{task}_{octaves}"


def path_octaves(task):
    """Étendue choisie pour le parcours (l'oreille n'a pas de choix)."""
    return DEFAULT_OCTAVES if task == EAR else app().settings_get(f"path_octaves_{task}", DEFAULT_OCTAVES)


def unlocked_levels(task, octaves=DEFAULT_OCTAVES):
    storage = app().storage
    if task == EAR:
        return dict(storage.get(_progress_key(task, DEFAULT_OCTAVES), {}))
    return carry_over({o: storage.get(_progress_key(task, o), {}) for o in TRACKS_BY_OCTAVES}, octaves)


def path_config(track_key, level, task, octaves=DEFAULT_OCTAVES):
    track = track_for(track_key, octaves)
    return ExerciseConfig(mode=COUNT, clefs=track.clefs, octaves=track.octaves,
                          note_count=SESSION_NOTES, page_size=5,
                          task=READ if task == EAR else task,
                          content=EAR if task == EAR else NOTES, reference=task == EAR,
                          path=track_key, level=level)


def update_progress(task, octaves=DEFAULT_OCTAVES):
    """Débloque les niveaux maîtrisés. Renvoie les niveaux débloqués : ``[(piste, index)]``."""
    storage = app().storage
    unlocked = unlocked_levels(task, octaves)
    mastery = note_mastery(storage.answer_rows(task=task))
    gained = []
    for state in track_states(unlocked, task, octaves):
        if not state.available:
            continue
        key = state.track.key
        new = advance(state.track, state.unlocked, mastery)
        if new > state.unlocked:
            unlocked[key] = new
            gained.extend((key, i) for i in range(state.unlocked + 1, new + 1))
    if gained:
        storage.set(_progress_key(task, octaves), unlocked)
    return gained


def current_state(mastery, octaves):
    """Piste de lecture à continuer : la plus avancée, ou ``None`` si tout est acquis."""
    states = [s for s in track_states(unlocked_levels(READ, octaves), READ, octaves)
              if s.available and not s.completed]
    # La piste entamée plutôt que la première : on peut avoir commencé par la clé de fa.
    return max(states, key=lambda s: level_progress(s.track, s.current, mastery) + s.unlocked,
               default=None)


def mastery_colors(m, fresh):
    if is_mastered(m):
        return theme.GOOD
    if fresh:
        return theme.ACCENT
    if m is None:
        return theme.FAINT
    return theme.WARN if m.error_rate <= 0.4 else theme.BAD


class PathScreen(ScrollScreen):
    title = "Parcours"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.task = READ

    def open(self, task=READ):
        self.task = task
        self.topbar.title = ("Reconnaître à l'oreille" if task == EAR
                             else f"Apprendre les notes · {TASK_TITLES[task]}")
        self.scroll.scroll_y = 1

    def _set_octaves(self, value):
        app().settings_set(f"path_octaves_{self.task}", value)
        # Après l'appui : refresh() remplace le sélecteur lui-même.
        Clock.schedule_once(lambda *_: self.refresh(), 0)

    def on_pre_enter(self, *_):
        self.refresh()

    def refresh(self):
        a = app()
        naming = a.naming
        c = self.content
        c.clear_widgets()
        octaves = path_octaves(self.task)
        update_progress(self.task, octaves)
        mastery = note_mastery(a.storage.answer_rows(task=self.task))
        c.add_widget(label(EAR_INTRO if self.task == EAR else INTRO, size="13sp", color=theme.MUTED))
        if self.task != EAR:
            card = Card()
            card.add_widget(section("Étendue"))
            choice = Segmented(options=OCTAVE_OPTIONS, value=octaves)
            choice.bind(value=lambda _w, v: self._set_octaves(v))
            card.add_widget(choice)
            card.add_widget(label(OCTAVE_HELP[octaves], size="13sp", color=theme.MUTED))
            c.add_widget(card)

        for state in track_states(unlocked_levels(self.task, octaves), self.task, octaves):
            track = state.track
            card = Card()
            head = BoxLayout(size_hint_y=None, height=dp(30))
            head.add_widget(section(track.title))
            done = min(state.unlocked, len(track.levels))
            head.add_widget(label(f"{done} / {len(track.levels)}", size="13sp", color=theme.MUTED,
                                  halign="right", height=dp(30), size_hint_x=None, width=dp(60)))
            card.add_widget(head)
            if not state.available:
                card.add_widget(label("Terminez les parcours en clé de sol et en clé de fa "
                                      "pour débloquer celui-ci.", size="13sp", color=theme.MUTED))
                card.opacity = 0.6
                c.add_widget(card)
                continue
            card.add_widget(DotRow(height=dp(26), dot_size=dp(14), dots=[
                (theme.GOOD if i < state.unlocked else
                 theme.ACCENT_SOFT if i == state.current else theme.PAPER,
                 theme.GOOD if i < state.unlocked else
                 theme.ACCENT if i == state.current else theme.BORDER, str(i + 1))
                for i in range(len(track.levels))
            ]))
            if state.completed:
                card.add_widget(label("Parcours terminé. Vous pouvez revoir chaque niveau.",
                                      size="13sp", color=theme.GOOD))
            else:
                self._current_level(card, track, state.current, mastery, naming)
            for i in range(min(state.unlocked, len(track.levels))):
                card.add_widget(self._done_row(track, i, naming))
            c.add_widget(card)

    def _current_level(self, card, track, index, mastery, naming):
        level = track.levels[index]
        card.add_widget(label(f"Niveau {index + 1} · {level.title}", size="16sp", bold=True))
        card.add_widget(label(level.tip, size="13sp", color=theme.MUTED))
        notes = sorted(level_notes(track, index), key=lambda k: (k[0] != "bass", Note(*k[1:]).midi))
        pairs = [(clef, Note(*note)) for clef, *note in notes]
        signs = displayed_accidentals(pairs, 0)
        fresh = set(new_notes(track, index))
        hs = ScrollView(do_scroll_y=False, size_hint_y=None, height=dp(176), bar_width=dp(3))
        sv = StaffView(size_hint=(None, None), height=dp(172),
                       pos_range=list(position_range(track.octaves)), max_space=dp(10),
                       min_width_spaces=10)
        sv.mode = "grand" if len(track.clefs) == 2 else track.clefs[0]
        sv.width = dp(10) * (2.6 * len(notes) + 7)
        hs.bind(width=lambda w, v: setattr(sv, "width", max(v, dp(10) * (2.6 * len(notes) + 7))))
        def place(*_):
            sv.items = [StaffItem(clef, staff_position(note, clef), sv.slot_x(i, len(notes)),
                                  color=mastery_colors(mastery.get(notes[i]), notes[i] in fresh),
                                  label=note.label(naming), accidental=signs[i])
                        for i, (clef, note) in enumerate(pairs)]

        sv.bind(size=place)
        place()
        hs.add_widget(sv)
        card.add_widget(hs)
        card.add_widget(DotRow(height=dp(30), dot_size=dp(12), dots=[
            (theme.ACCENT, theme.ACCENT, "nouvelle"), (theme.GOOD, theme.GOOD, "maîtrisée"),
            (theme.WARN, theme.WARN, "presque"), (theme.BAD, theme.BAD, "à revoir"),
        ]))
        progress = level_progress(track, index, mastery)
        card.add_widget(LevelBar(value=progress))
        mastered = round(progress * len(notes))
        card.add_widget(label(f"{mastered} note{'s' if mastered > 1 else ''} maîtrisée"
                              f"{'s' if mastered > 1 else ''} sur {len(notes)}",
                              size="13sp", color=theme.MUTED))
        card.add_widget(primary("S'entraîner", lambda: self._start(track.key, index), height=dp(50)))

    def _done_row(self, track, index, naming):
        level = track.levels[index]
        row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        news = ", ".join(Note(*note).label(naming) for _, *note in new_notes(track, index))
        text = f"{index + 1}. {level.title}" + (f" · {news}" if news else "")
        row.add_widget(label(text, size="13sp", height=dp(44), shorten=True))
        row.add_widget(secondary("Revoir", lambda: self._start(track.key, index),
                                 size_hint_x=None, width=dp(84), height=dp(40)))
        return row

    def _start(self, track_key, index):
        app().start_exercise(path_config(track_key, index, self.task, path_octaves(self.task)))

