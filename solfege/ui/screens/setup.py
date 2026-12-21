"""Configuration d'un exercice : clés, étendue et paramètres propres au mode."""
from kivy.metrics import dp

from ...core.exercise import COUNT, MODE_TITLES, READ, SCROLL, TEMPO, TIMED, WRITE, ExerciseConfig
from ...core.notes import BASS, TREBLE, note_range, position_range, staff_position
from ..staff import StaffItem, StaffView
from ..widgets import Card, Segmented, Stepper, SwitchRow, app, primary
from .base import ScrollScreen, label, section

CLEF_OPTIONS = [("treble", "Sol"), ("bass", "Fa"), ("both", "Les deux")]
OCTAVE_OPTIONS = [(1, "1 octave"), (2, "2 octaves"), (3, "3 octaves")]
DURATIONS = [(60, "1 min"), (120, "2 min"), (300, "5 min"), (600, "10 min")]
PAGE_SIZES = [(4, "4"), (5, "5"), (8, "8"), (10, "10")]
COUNTS = [(10, "10"), (20, "20"), (30, "30"), (50, "50"), (100, "100")]
SPEEDS = [(20, "Lente"), (30, "Moyenne"), (45, "Rapide"), (60, "Très rapide")]
BEATS = [(1, "1 temps"), (2, "2 temps"), (4, "4 temps")]
LIVES = [(1, "1"), (3, "3"), (5, "5"), (10, "10")]


class SetupScreen(ScrollScreen):
    title = "Exercice"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.mode = TIMED
        self.set_footer(primary("Commencer", self.start, height=dp(54)))

    def open(self, mode, task=READ):
        self.mode = mode
        self.task = task
        self.topbar.title = MODE_TITLES[mode] if task == READ else f"Écriture · {MODE_TITLES[mode]}"
        stored = app().storage.get(self._key())
        self.config = ExerciseConfig.from_dict(stored) if stored else ExerciseConfig(mode=mode)
        self.config.mode = mode
        self.config.task = task
        self.build()

    def _key(self):
        return f"config_{self.mode}" if self.task == READ else f"config_write_{self.mode}"

    # --------------------------------------------------------------- vue
    def _segmented(self, options, value, on_change):
        seg = Segmented(options=options, value=value)
        seg.bind(value=lambda _w, v: on_change(v))
        return seg

    def build(self):
        c = self.content
        c.clear_widgets()
        cfg = self.config

        card = Card()
        card.add_widget(section("Clé"))
        clef_value = "both" if len(cfg.clefs) == 2 else cfg.clefs[0]
        card.add_widget(self._segmented(CLEF_OPTIONS, clef_value, self._set_clef))
        card.add_widget(section("Étendue"))
        card.add_widget(self._segmented(OCTAVE_OPTIONS, cfg.octaves, self._set_octaves))
        self.preview = StaffView(size_hint_y=None, height=dp(150), min_width_spaces=10, max_space=dp(11))
        self.preview.bind(size=lambda *_: self._refresh_preview())
        card.add_widget(self.preview)
        self.range_label = label("", size="13sp", color=(0.43, 0.42, 0.41, 1), halign="center")
        card.add_widget(self.range_label)
        c.add_widget(card)

        card = Card()
        m = self.mode
        if m in (TIMED, SCROLL):
            card.add_widget(section("Durée"))
            card.add_widget(self._segmented(DURATIONS, cfg.duration_s, lambda v: setattr(cfg, "duration_s", v)))
        if m in (TIMED, COUNT, TEMPO):
            card.add_widget(section("Notes par page"))
            card.add_widget(self._segmented(PAGE_SIZES, cfg.page_size, lambda v: setattr(cfg, "page_size", v)))
        if m == COUNT:
            card.add_widget(section("Nombre de notes à trouver"))
            card.add_widget(self._segmented(COUNTS, cfg.note_count, lambda v: setattr(cfg, "note_count", v)))
        if m == SCROLL:
            card.add_widget(section("Vitesse de défilement"))
            card.add_widget(self._segmented(SPEEDS, cfg.scroll_npm, lambda v: setattr(cfg, "scroll_npm", v)))
        if m == TEMPO:
            card.add_widget(section("Tempo"))
            st = Stepper(value=cfg.bpm, minimum=30, maximum=200, step=5, fmt=lambda v: f"{int(v)} bpm")
            st.bind(value=lambda _w, v: setattr(cfg, "bpm", int(v)))
            card.add_widget(st)
            card.add_widget(section("Temps pour chaque note"))
            card.add_widget(self._segmented(BEATS, cfg.beats_per_note, lambda v: setattr(cfg, "beats_per_note", v)))
            card.add_widget(section("Erreurs avant game over"))
            card.add_widget(self._segmented(LIVES, cfg.max_errors, lambda v: setattr(cfg, "max_errors", v)))
            acc = SwitchRow("Accélération", "+4 battements/min à chaque page", active=cfg.accelerate)
            acc.bind(active=lambda _w, v: setattr(cfg, "accelerate", v))
            card.add_widget(acc)
        if self.task == WRITE:
            exact = app().settings_get("write_exact_octave", False)
            card.add_widget(label(
                "Hauteur exacte exigée (ex. Sol4)." if exact else
                "Toute hauteur acceptée (Sol sur n'importe quelle octave).",
                size="13sp", color=(0.43, 0.42, 0.41, 1)))
            card.add_widget(label("Modifiable dans Réglages.", size="12sp", color=(0.43, 0.42, 0.41, 1)))
        adaptive = SwitchRow("Insister sur mes points faibles",
                             "Les notes souvent ratées reviennent plus souvent", active=cfg.adaptive)
        adaptive.bind(active=lambda _w, v: setattr(cfg, "adaptive", v))
        card.add_widget(adaptive)
        c.add_widget(card)

        if m == TEMPO:
            best = app().storage.best_score(TEMPO, task=self.task)
            if best is not None:
                c.add_widget(label(f"Record actuel : {best} notes", size="13sp",
                                   color=(0.43, 0.42, 0.41, 1), halign="center"))
        self._refresh_preview()

    def _set_clef(self, value):
        self.config.clefs = (TREBLE, BASS) if value == "both" else (value,)
        self._refresh_preview()

    def _set_octaves(self, value):
        self.config.octaves = value
        self._refresh_preview()

    def _refresh_preview(self):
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
            texts.append(f"{'Sol' if clef == TREBLE else 'Fa'} : {notes[0].label(naming)} à "
                         f"{notes[-1].label(naming)} ({len(notes)} notes)")
        pv.items = items
        self.range_label.text = "   ·   ".join(texts)

    def start(self):
        app().storage.set(self._key(), self.config.to_dict())
        app().start_exercise(ExerciseConfig.from_dict(self.config.to_dict()))
