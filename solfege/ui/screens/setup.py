"""Configuration d'un exercice : l'essentiel d'abord, le reste dans « Paramètres avancés ».

L'essentiel : la clé, l'étendue et le réglage propre au mode (durée, nombre de notes, tempo).
"""
from kivy.clock import Clock
from kivy.metrics import dp

from ...core.exercise import (
    CHORDS, COUNT, EAR, INTERVALS, MODE_TITLES, NOTES, READ, SCROLL, SCROLL_MAX_NPM, SCROLL_MIN_NPM,
    SCROLL_NPM_STEP, TEMPO, TIMED, WRITE, ExerciseConfig, changed_options,
)
from ...core.keys import MINOR, key_short_name
from ...core.library import READY
from ...core.score_drill import ORDER_TITLES, available_orders, extract
from ...core.notes import BASS, TREBLE, note_range, position_range, staff_position
from ...platform.note_input import SCREEN
from ..staff import StaffItem, StaffView
from .. import theme
from ..answer_input import TITLES as INPUT_TITLES, InputChoice
from ..widgets import (
    Card, FoldRow, RotateButton, Segmented, Stepper, SwitchRow, app, primary, secondary,
)
from .base import ScrollScreen, label, section

CLEF_OPTIONS = [("treble", "Sol"), ("bass", "Fa"), ("both", "Les deux")]
OCTAVE_OPTIONS = [(1, "1 octave"), (2, "2 octaves"), (3, "3 octaves")]
DURATIONS = [(60, "1 min"), (120, "2 min"), (300, "5 min"), (600, "10 min")]
PAGE_SIZES = [(4, "4"), (5, "5"), (8, "8"), (10, "10")]
COUNTS = [(10, "10"), (20, "20"), (30, "30"), (50, "50"), (100, "100")]
BEATS = [(1, "1 temps"), (2, "2 temps"), (4, "4 temps")]
LIVES = [(1, "1"), (3, "3"), (5, "5"), (10, "10")]
CONTENT_OPTIONS = [(NOTES, "Notes"), (INTERVALS, "Interv."), (CHORDS, "Accords"),
                   (EAR, "Oreille")]
CONTENT_HELP = {
    NOTES: "Une note à la fois, à jouer au clavier.",
    INTERVALS: "Deux notes superposées : nommez l'intervalle (de la seconde à l'octave), ou "
               "jouez-le sur votre piano.",
    CHORDS: "Trois notes superposées (tierces) : jouez-les toutes, dans n'importe quel ordre.",
    EAR: "La note est jouée sans être montrée : retrouvez-la au clavier. Elle s'affiche "
         "sur la portée une fois trouvée.",
}
ACCIDENTAL_RATES = [(0.0, "Aucune"), (0.15, "Quelques-unes"), (0.35, "Beaucoup")]
SOURCE_OPTIONS = [("random", "Au hasard"), ("score", "D'une partition")]
ORDER_HELP = {0: "Les notes du morceau dans le désordre, les plus fréquentes plus souvent.",
              1: "La ligne du haut de la portée de sol, dans l'ordre, comme un déchiffrage.",
              2: "La ligne du bas de la portée de fa, dans l'ordre, comme un déchiffrage."}
MIN_DRILL_NOTES = 4
ADVANCED_HELP = {READ: "Répondre au piano, partition, accords, armure…",
                 WRITE: "Notes par page, points faibles…"}


class SetupScreen(ScrollScreen):
    title = "Exercice"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.mode = TIMED
        self.topbar.add_widget(RotateButton())
        self.set_footer(primary("Commencer", self.start, height=dp(54)))

    def open(self, mode, task=READ):
        self.mode = mode
        self.task = task
        self.topbar.title = MODE_TITLES[mode] if task == READ else f"Écriture · {MODE_TITLES[mode]}"
        stored = app().storage.get(self._key())
        self.config = ExerciseConfig.from_dict(stored) if stored else ExerciseConfig(mode=mode)
        self.config.mode = mode
        self.config.task = task
        self.advanced = False  # paramètres avancés : repliés à chaque ouverture
        self._drills = {}  # score_id → ScoreDrill (None : illisible)
        if task != READ or not self._drill(self.config.score_id):
            self.config.score_id = 0  # partition supprimée entre-temps, ou écriture
        self.source = "score" if self.config.score_id else "random"
        self.build()
        self.scroll.scroll_y = 1

    def on_pre_enter(self, *_):
        # Retour d'un exercice où le tempo a été changé.
        if self.mode == SCROLL:
            stored = app().storage.get(self._key()) or {}
            self.scroll_tempo.value = stored.get("scroll_npm", self.scroll_tempo.value)

    # ----------------------------------------------------------- partitions
    def _drill(self, score_id):
        """Notes lisibles d'une partition de la bibliothèque (None si inutilisable)."""
        if not score_id:
            return None
        if score_id not in self._drills:
            drill = None
            lib = app().library
            row = lib.get(score_id)
            if row and row.get("status") == READY and lib.score_path(row):
                try:
                    drill = extract(lib.load(row))
                except Exception:  # fichier abîmé : la partition n'est simplement pas proposée
                    drill = None
            self._drills[score_id] = drill if drill and len(drill.notes) >= MIN_DRILL_NOTES else None
        return self._drills[score_id]

    def _ready_scores(self):
        """(titre, partitions) : celles de l'utilisateur, puis celles fournies avec l'appli."""
        lib = app().library
        mine, provided = ([r for r in rows if r["status"] == READY and lib.score_path(r)]
                          for rows in lib.split_scores())
        return [(title, rows) for title, rows in (("Mes partitions", mine),
                                                  ("Morceaux fournis", provided)) if rows]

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
        self.preview = None
        if self.source == "score":  # clé, étendue, armure : celles du morceau
            self._build_score_name(c)
        else:
            self._build_range(c)
        self._build_mode_card(c)
        self.fold = FoldRow("Paramètres avancés", "" if self.advanced else self._summary(),
                            opened=self.advanced, on_toggle=self._toggle_advanced)
        c.add_widget(self.fold)
        if self.advanced:
            self._build_advanced(c)

    def _rebuild(self):
        """Refait l'écran en laissant la ligne « Paramètres avancés » à la même place."""
        scroll = self.scroll
        above = self.content.top - self.fold.top
        offset = (1 - scroll.scroll_y) * max(0, self.content.height - scroll.height) - above
        self.build()

        def restore(*_):
            hidden = self.content.height - scroll.height
            top = max(0, offset + self.content.top - self.fold.top)
            scroll.scroll_y = 1 - min(1, top / hidden) if hidden > 0 else 1
        # Après la mise en page : les textes donnent leur hauteur à l'image suivante.
        Clock.schedule_once(restore, 0)
        Clock.schedule_once(lambda *_: Clock.schedule_once(restore, 0), 0)

    def _toggle_advanced(self):
        self.advanced = not self.advanced
        self._rebuild()

    def _summary(self):
        """Réglages avancés déjà changés, sinon ce qu'on y trouve."""
        changed = changed_options(self.config)
        source = app().settings_get("input", SCREEN)
        if self.task == READ and source != SCREEN:
            changed.insert(0, INPUT_TITLES[source])
        return " · ".join(changed) or ADVANCED_HELP[self.task]

    def _build_score_name(self, c):
        row = app().library.get(self.config.score_id) if self.config.score_id else None
        card = Card()
        card.add_widget(section("Notes de la partition"))
        card.add_widget(label(row["title"] if row else "Aucune partition choisie", bold=True))
        c.add_widget(card)

    def _build_range(self, c):
        cfg = self.config
        card = Card()
        card.add_widget(section("Clé"))
        clef_value = "both" if len(cfg.clefs) == 2 else cfg.clefs[0]
        card.add_widget(self._segmented(CLEF_OPTIONS, clef_value, self._set_clef))
        card.add_widget(section("Étendue"))
        card.add_widget(self._segmented(OCTAVE_OPTIONS, cfg.octaves, self._set_octaves))
        self.preview = StaffView(size_hint_y=None, height=dp(150), min_width_spaces=10, max_space=dp(11))
        if self.task == READ:
            self.preview.key_fifths = cfg.key
        self.preview.bind(size=lambda *_: self._refresh_preview())
        card.add_widget(self.preview)
        self.range_label = label("", size="13sp", color=theme.MUTED, halign="center")
        card.add_widget(self.range_label)
        c.add_widget(card)
        self._refresh_preview()

    def _build_advanced(self, c):
        cfg = self.config
        if self.task == READ:
            card = Card()
            card.add_widget(section("Répondre avec"))
            card.add_widget(InputChoice(NOTES if self.source == "score" else cfg.content))
            c.add_widget(card)

            card = Card()
            card.add_widget(section("Notes"))
            card.add_widget(self._segmented(SOURCE_OPTIONS, self.source, self._set_source))
            if self.source == "score":
                self._build_score_choice(card)
            c.add_widget(card)
            if self.source != "score":
                self._build_reading(c)
        self._build_details(c)

    def _build_reading(self, c):
        """Contenu, dièses et bémols : en lecture seulement."""
        cfg = self.config
        card = Card()
        card.add_widget(section("À lire"))
        card.add_widget(self._segmented(CONTENT_OPTIONS, cfg.content, self._set_content))
        card.add_widget(label(CONTENT_HELP[cfg.content], size="12sp", color=theme.MUTED))
        if cfg.content == EAR:
            ref = SwitchRow("Note de référence", "Le Do4 est joué avant chaque note",
                            active=cfg.reference)
            ref.bind(active=lambda _w, v: setattr(cfg, "reference", v))
            card.add_widget(ref)
        if cfg.content == NOTES:
            melodic = SwitchRow("Groupes de notes", "Chaque note suit la précédente de près, "
                                "comme une mélodie", active=cfg.melodic)
            melodic.bind(active=lambda _w, v: setattr(cfg, "melodic", v))
            card.add_widget(melodic)
        c.add_widget(card)

        card = Card()
        card.add_widget(section("Armure"))
        key = Stepper(value=cfg.key, minimum=-7, maximum=7, step=1,
                      fmt=lambda v: key_short_name(int(v)))
        key.bind(value=lambda _w, v: self._set_key(int(v)))
        card.add_widget(key)
        self.key_label = label("", size="13sp", color=theme.MUTED, halign="center")
        card.add_widget(self.key_label)
        if cfg.content in (NOTES, EAR):  # intervalles et accords : l'armure seulement
            card.add_widget(section("Altérations accidentelles"))
            card.add_widget(self._segmented(ACCIDENTAL_RATES, cfg.accidentals,
                                            lambda v: setattr(cfg, "accidentals", v)))
            card.add_widget(label("Une altération vaut pour toute la page (une mesure). Les "
                                  "touches noires du clavier servent aux dièses et aux bémols.",
                                  size="12sp", color=theme.MUTED))
        c.add_widget(card)
        self._set_key(cfg.key)

    def _build_score_choice(self, card):
        cfg = self.config
        groups = self._ready_scores()
        if not groups:
            card.add_widget(label("Aucune partition pour l'instant. Importez-en une ou ouvrez un "
                                  "morceau du catalogue depuis « Morceaux », sur l'accueil.",
                                  size="13sp", color=theme.MUTED))
            return
        for title, rows in groups:
            card.add_widget(section(title))
            for row in rows:
                chosen = row["id"] == cfg.score_id
                make = primary if chosen else secondary
                btn = make(row["title"], lambda sid=row["id"]: self._set_score(sid),
                           size_hint_y=None, height=dp(46), shorten=True, shorten_from="right",
                           halign="left", padding=(dp(14), 0))
                btn.bind(size=lambda b, sz: setattr(b, "text_size", (sz[0], None)))
                card.add_widget(btn)
        drill = self._drill(cfg.score_id)
        if not cfg.score_id:
            card.add_widget(label("Choisissez le morceau à travailler.", size="13sp", color=theme.MUTED))
            return
        if drill is None:
            card.add_widget(label("Pas assez de notes en clé de sol ou de fa dans cette partition.",
                                  size="13sp", color=theme.BAD))
            return
        orders = available_orders(drill)
        if cfg.score_order not in orders:
            cfg.score_order = 0
        card.add_widget(section("Ordre"))
        card.add_widget(self._segmented([(o, ORDER_TITLES[o]) for o in orders], cfg.score_order,
                                        self._set_order))
        self.order_label = label(ORDER_HELP[cfg.score_order], size="12sp", color=theme.MUTED)
        card.add_widget(self.order_label)
        clefs = " et ".join("sol" if c == TREBLE else "fa" for c in drill.clefs)
        card.add_widget(label(f"{len(drill.notes)} notes lisibles · clé de {clefs} · "
                              f"{key_short_name(drill.key)}", size="13sp", color=theme.MUTED))

    def _set_source(self, value):
        if value != self.source:
            self.source = value
            if value == "random":
                self.config.score_id = 0
            else:
                # Le dernier morceau travaillé, sinon le plus récent qui se lit,
                # en commençant par les partitions de l'utilisateur.
                last = app().storage.get("last_drill_score")
                ids = [r["id"] for _title, rows in self._ready_scores() for r in rows]
                for sid in ([last] if last in ids else []) + ids:
                    if self._drill(sid):
                        self.config.score_id = sid
                        break
            self._rebuild()

    def _set_score(self, score_id):
        if score_id != self.config.score_id:
            self.config.score_id = score_id
            self.config.score_order = 0
            self._rebuild()

    def _set_order(self, value):
        self.config.score_order = value
        self.order_label.text = ORDER_HELP[value]

    def _build_mode_card(self, c):
        """Le réglage principal de l'exercice."""
        cfg = self.config
        card = Card()
        m = self.mode
        if m in (TIMED, SCROLL):
            card.add_widget(section("Durée"))
            card.add_widget(self._segmented(DURATIONS, cfg.duration_s, lambda v: setattr(cfg, "duration_s", v)))
        if m == COUNT:
            card.add_widget(section("Nombre de notes à trouver"))
            card.add_widget(self._segmented(COUNTS, cfg.note_count, lambda v: setattr(cfg, "note_count", v)))
        if m == SCROLL:
            card.add_widget(section("Tempo"))
            self.scroll_tempo = Stepper(value=cfg.scroll_npm, minimum=SCROLL_MIN_NPM, maximum=SCROLL_MAX_NPM,
                                        step=SCROLL_NPM_STEP, fmt=lambda v: f"{int(v)} notes / min")
            self.scroll_tempo.bind(value=lambda _w, v: setattr(cfg, "scroll_npm", int(v)))
            card.add_widget(self.scroll_tempo)
            card.add_widget(label("Se règle aussi pendant l'exercice. Le dernier tempo est gardé pour "
                                  "la fois suivante.", size="12sp", color=theme.MUTED))
        if m == TEMPO:
            card.add_widget(section("Tempo"))
            st = Stepper(value=cfg.bpm, minimum=30, maximum=200, step=5, fmt=lambda v: f"{int(v)} bpm")
            st.bind(value=lambda _w, v: setattr(cfg, "bpm", int(v)))
            card.add_widget(st)
            best = app().storage.best_score(TEMPO, task=self.task)
            if best is not None:
                card.add_widget(label(f"Record actuel : {best} notes", size="13sp",
                                      color=theme.MUTED, halign="center"))
        c.add_widget(card)

    def _build_details(self, c):
        """Déroulement de l'exercice : page, vies, points faibles…"""
        cfg = self.config
        card = Card()
        m = self.mode
        if m in (TIMED, COUNT, TEMPO):
            card.add_widget(section("Notes par page"))
            card.add_widget(self._segmented(PAGE_SIZES, cfg.page_size, lambda v: setattr(cfg, "page_size", v)))
        if m == TEMPO:
            card.add_widget(section("Temps pour chaque note"))
            card.add_widget(self._segmented(BEATS, cfg.beats_per_note, lambda v: setattr(cfg, "beats_per_note", v)))
            card.add_widget(section("Nombre de vies"))
            card.add_widget(self._segmented(LIVES, cfg.max_errors, lambda v: setattr(cfg, "max_errors", v)))
            acc = SwitchRow("Accélération", "+4 battements/min à chaque page", active=cfg.accelerate)
            acc.bind(active=lambda _w, v: setattr(cfg, "accelerate", v))
            card.add_widget(acc)
        exact = app().settings_get(
            "write_exact_octave" if self.task == WRITE else "read_exact_octave", False)
        if self.task == WRITE or exact:
            card.add_widget(label(
                "Hauteur exacte exigée (ex. Sol4)." if exact else
                "Toute hauteur acceptée (Sol sur n'importe quelle octave).",
                size="13sp", color=theme.MUTED))
            card.add_widget(label("Modifiable dans Réglages.", size="12sp", color=theme.MUTED))
        if self.source != "score":  # un morceau : ses propres notes, pas les points faibles
            adaptive = SwitchRow("Insister sur mes points faibles",
                                 "Les notes souvent ratées reviennent plus souvent",
                                 active=cfg.adaptive)
            adaptive.bind(active=lambda _w, v: setattr(cfg, "adaptive", v))
            card.add_widget(adaptive)
        if card.children:
            c.add_widget(card)

    def _set_clef(self, value):
        self.config.clefs = (TREBLE, BASS) if value == "both" else (value,)
        self._refresh_preview()

    def _set_content(self, value):
        if value != self.config.content:
            self.config.content = value
            self._rebuild()

    def _set_key(self, value):
        self.config.key = value
        self.preview.key_fifths = value
        self.key_label.text = (f"Relative mineure : {MINOR[value]} mineur. Les notes de l'armure "
                               "sont altérées sans signe devant elles." if value else
                               "Relative mineure : La mineur.")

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
            texts.append(f"{'Sol' if clef == TREBLE else 'Fa'} : {notes[0].label(naming)} à "
                         f"{notes[-1].label(naming)} ({len(notes)} notes)")
        pv.items = items
        self.range_label.text = "   ·   ".join(texts)

    def start(self):
        if self.source == "score" and not self._drill(self.config.score_id):
            return  # pas de morceau utilisable choisi
        if self.source == "score":
            app().storage.set("last_drill_score", self.config.score_id)
        app().storage.set(self._key(), self.config.to_dict())
        app().start_exercise(ExerciseConfig.from_dict(self.config.to_dict()))
