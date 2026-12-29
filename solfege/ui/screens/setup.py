"""Configuration d'un exercice : la clé, l'étendue et le réglage propre au mode (durée, nombre de
notes, tempo). Survie a aussi des « Paramètres avancés ».

Ce qui vaut pour tous les exercices se règle à part (``exercise_options``) : ici, un rappel de ce
qui a été changé.
"""
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from ...core import common_options
from ...core.exercise import (
    COUNT, MODE_TITLES, READ, SCROLL, SCROLL_MAX_NPM, SCROLL_MIN_NPM, SCROLL_NPM_STEP, TEMPO, TIMED,
    ExerciseConfig, changed_options,
)
from ...core.i18n import Options, tr
from ...core.notes import BASS, TREBLE, note_range, position_range, staff_position
from ...platform.note_input import SCREEN
from ..staff import StaffItem, StaffView
from .. import theme
from ..answer_input import TITLES as INPUT_TITLES
from ..widgets import Card, FoldPanel, RotateButton, Segmented, Stepper, SwitchRow, app, primary
from .base import ScrollScreen, label, section
from .exercise_options import load_drill
from .exercises import link_card

CLEF_OPTIONS = Options([("treble", "Sol"), ("bass", "Fa"), ("both", "Les deux")])
CLEF_ICONS = {"treble": "treble", "bass": "bass", "both": "clefs"}
OCTAVE_OPTIONS = Options([(1, "1 octave"), (2, "2 octaves"), (3, "3 octaves")])
DURATIONS = [(60, "1 min"), (120, "2 min"), (300, "5 min"), (600, "10 min")]
COUNTS = [(10, "10"), (20, "20"), (30, "30"), (50, "50"), (100, "100")]
BEATS = Options([(1, "1 temps"), (2, "2 temps"), (4, "4 temps")])
LIVES = [(1, "1"), (3, "3"), (5, "5"), (10, "10")]


class SetupScreen(ScrollScreen):
    title = "Exercice"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.mode = TIMED
        self.topbar.add_widget(RotateButton())
        self.set_footer(primary(tr("Commencer"), self.start, height=dp(54), icon="play"))
        self.basics = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(12))
        self.basics.bind(minimum_height=self.basics.setter("height"))
        self.content.add_widget(self.basics)
        self.common_box = BoxLayout(orientation="vertical", size_hint_y=None)
        self.common_box.bind(minimum_height=self.common_box.setter("height"))
        self.advanced = FoldPanel(tr("Paramètres avancés"), self.scroll, self._build_advanced,
                                  self._summary, icon="options")

    def open(self, mode, task=READ):
        self.mode = mode
        self.task = task
        self.topbar.title = MODE_TITLES[mode] if task == READ else tr("Écriture · {mode}", mode=MODE_TITLES[mode])
        stored = app().storage.get(self._key())
        self.config = ExerciseConfig.from_dict(stored) if stored else ExerciseConfig(mode=mode)
        self.config.mode = mode
        self.config.task = task
        self._apply_common()
        self.content.clear_widgets([self.advanced, self.common_box])
        self.advanced.fold()  # à chaque ouverture
        if mode == TEMPO:
            self.content.add_widget(self.advanced)
        self.content.add_widget(self.common_box)
        self.scroll.scroll_y = 1

    def _apply_common(self):
        common_options.apply(self.config, common_options.load(app().storage))
        if self.config.score_id and not load_drill(self.config.score_id):
            self.config.score_id = 0  # partition supprimée entre-temps
        self.build()
        self._show_common()

    def on_pre_enter(self, *_):
        self._apply_common()  # retour des réglages communs
        # Retour d'un exercice où le tempo a été changé.
        if self.mode == SCROLL:
            stored = app().storage.get(self._key()) or {}
            self.scroll_tempo.value = stored.get("scroll_npm", self.scroll_tempo.value)

    def _key(self):
        return f"config_{self.mode}" if self.task == READ else f"config_write_{self.mode}"

    # --------------------------------------------------------------- vue
    def _segmented(self, options, value, on_change, icons=None):
        seg = Segmented(options=options, value=value, icons=icons or {}, above=bool(icons))
        seg.bind(value=lambda _w, v: on_change(v))
        return seg

    def build(self):
        """L'essentiel, au-dessus des paramètres avancés."""
        c = self.basics
        c.clear_widgets()
        self.preview = None
        if self.config.score_id:  # clé, étendue, armure : celles du morceau
            self._build_score_name(c)
        else:
            self._build_range(c)
        self._build_mode_card(c)

    def _show_common(self):
        """Rappel des réglages communs qui ne sont plus ceux du départ."""
        changed = common_options.changed(self.config)
        source = app().settings_get("input", SCREEN)
        if self.task == READ and source != SCREEN:
            changed.insert(0, INPUT_TITLES[source])
        self.common_box.clear_widgets()
        if changed:
            self.common_box.add_widget(link_card(
                "settings", tr("Réglages des exercices"), " · ".join(changed),
                self._open_common))

    def _open_common(self):
        app().storage.set(self._key(), self.config.to_dict())  # tempo, durée… déjà choisis
        app().go("exercise_options")

    def _summary(self):
        """Réglages avancés déjà changés, sinon ce qu'on y trouve."""
        return " · ".join(changed_options(self.config)) or tr("Temps par note, vies, accélération")

    def _build_score_name(self, c):
        row = app().library.get(self.config.score_id)
        card = Card()
        card.add_widget(section(tr("Notes de la partition"), "score"))
        card.add_widget(label(row["title"], bold=True))
        c.add_widget(card)

    def _build_range(self, c):
        cfg = self.config
        card = Card()
        card.add_widget(section(tr("Clé")))
        clef_value = "both" if len(cfg.clefs) == 2 else cfg.clefs[0]
        card.add_widget(self._segmented(CLEF_OPTIONS, clef_value, self._set_clef, CLEF_ICONS))
        card.add_widget(section(tr("Étendue"), "height"))
        card.add_widget(self._segmented(OCTAVE_OPTIONS, cfg.octaves, self._set_octaves))
        self.preview = StaffView(size_hint_y=None, height=dp(150), min_width_spaces=10, max_space=dp(11))
        self.preview.key_fifths = cfg.key
        self.preview.bind(size=lambda *_: self._refresh_preview())
        card.add_widget(self.preview)
        self.range_label = label("", size="13sp", color=theme.MUTED, halign="center")
        card.add_widget(self.range_label)
        c.add_widget(card)
        self._refresh_preview()

    def _build_advanced(self, c):
        """Réglages propres à Survie, le seul exercice qui en ait d'autres."""
        cfg = self.config
        card = Card()
        card.add_widget(section(tr("Temps pour chaque note"), "wait"))
        card.add_widget(self._segmented(BEATS, cfg.beats_per_note, lambda v: setattr(cfg, "beats_per_note", v)))
        card.add_widget(section(tr("Nombre de vies"), "tempo"))
        card.add_widget(self._segmented(LIVES, cfg.max_errors, lambda v: setattr(cfg, "max_errors", v)))
        acc = SwitchRow(tr("Accélération"), tr("+4 battements/min à chaque page"), active=cfg.accelerate,
                        icon="faster")
        acc.bind(active=lambda _w, v: setattr(cfg, "accelerate", v))
        card.add_widget(acc)
        c.add_widget(card)

    def _build_mode_card(self, c):
        """Le réglage principal de l'exercice."""
        cfg = self.config
        card = Card()
        m = self.mode
        if m in (TIMED, SCROLL):
            card.add_widget(section(tr("Durée"), "clock"))
            card.add_widget(self._segmented(DURATIONS, cfg.duration_s, lambda v: setattr(cfg, "duration_s", v)))
        if m == COUNT:
            card.add_widget(section(tr("Nombre de notes à trouver"), "count"))
            card.add_widget(self._segmented(COUNTS, cfg.note_count, lambda v: setattr(cfg, "note_count", v)))
        if m == SCROLL:
            card.add_widget(section(tr("Tempo"), "speed"))
            self.scroll_tempo = Stepper(value=cfg.scroll_npm, minimum=SCROLL_MIN_NPM, maximum=SCROLL_MAX_NPM,
                                        step=SCROLL_NPM_STEP, fmt=lambda v: tr("{n} notes / min", n=int(v)))
            self.scroll_tempo.bind(value=lambda _w, v: setattr(cfg, "scroll_npm", int(v)))
            card.add_widget(self.scroll_tempo)
            card.add_widget(label(tr("Se règle aussi pendant l'exercice. Le dernier tempo est gardé pour "
                                     "la fois suivante."), size="12sp", color=theme.MUTED))
        if m == TEMPO:
            card.add_widget(section(tr("Tempo"), "speed"))
            st = Stepper(value=cfg.bpm, minimum=30, maximum=200, step=5, fmt=lambda v: f"{int(v)} bpm")
            st.bind(value=lambda _w, v: setattr(cfg, "bpm", int(v)))
            card.add_widget(st)
            best = app().storage.best_score(TEMPO, task=self.task)
            if best is not None:
                card.add_widget(label(tr("Record actuel : {n} notes", n=best), size="13sp",
                                      color=theme.MUTED, halign="center"))
        c.add_widget(card)

    def _set_clef(self, value):
        self.config.clefs = (TREBLE, BASS) if value == "both" else (value,)
        self._refresh_preview()

    def _set_octaves(self, value):
        self.config.octaves = value
        self._refresh_preview()

    def _refresh_preview(self):
        if self.preview is None:
            return
        cfg = self.config
        clefs = cfg.clefs
        pv = self.preview
        pv.mode = "grand" if len(clefs) == 2 else clefs[0]
        pv.pos_range = list(position_range(cfg.octaves))
        naming = app().naming
        items, texts = [], []
        slots = 2 * len(clefs)
        for k, clef in enumerate(clefs):
            notes = note_range(clef, cfg.octaves)
            for j, note in enumerate((notes[0], notes[-1])):
                items.append(StaffItem(clef, staff_position(note, clef), pv.slot_x(2 * k + j, slots),
                                       label=note.label(naming)))
            texts.append(tr("{clef} : {low} à {high} ({n} notes)",
                            clef=tr("Sol") if clef == TREBLE else tr("Fa"), n=len(notes),
                            low=notes[0].label(naming), high=notes[-1].label(naming)))
        pv.items = items
        self.range_label.text = "   ·   ".join(texts)

    def start(self):
        if self.config.score_id:
            app().storage.set("last_drill_score", self.config.score_id)
        app().storage.set(self._key(), self.config.to_dict())
        app().start_exercise(ExerciseConfig.from_dict(self.config.to_dict()))
