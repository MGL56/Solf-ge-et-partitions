"""Réglages communs aux exercices de notes, ouverts depuis la liste des exercices.

Chaque choix est enregistré tout de suite et vaut pour les quatre exercices.
"""
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from ...core import common_options
from ...core.exercise import CHORDS, EAR, INTERVALS, NOTES, ExerciseConfig
from ...core.i18n import Options, Table, note_names, tr
from ...core.keys import key_short_name, minor_name
from ...core.library import READY
from ...core.notes import TREBLE
from ...core.score_drill import ORDER_TITLES, available_orders, extract
from .. import theme
from ..answer_input import InputChoice
from ..widgets import Card, Segmented, Stepper, SwitchRow, app, keep_place, primary, secondary
from .base import ScrollScreen, label, section

PAGE_SIZES = [(4, "4"), (5, "5"), (8, "8"), (10, "10")]
CONTENT_OPTIONS = Options([(NOTES, "Notes"), (INTERVALS, "Interv."), (CHORDS, "Accords"),
                   (EAR, "Oreille")])
CONTENT_ICONS = {NOTES: "note", INTERVALS: "interval", CHORDS: "chord", EAR: "ear"}
CONTENT_HELP = Table({
    NOTES: "Une note à la fois, à jouer au clavier.",
    INTERVALS: "Deux notes superposées : nommez l'intervalle (de la seconde à l'octave), ou "
               "jouez-le sur votre piano.",
    CHORDS: "Trois notes superposées (tierces) : jouez-les toutes, dans n'importe quel ordre.",
    EAR: "La note est jouée sans être montrée : retrouvez-la au clavier. Elle s'affiche "
         "sur la portée une fois trouvée.",
})
ACCIDENTAL_RATES = Options([(0.0, "Aucune"), (0.15, "Quelques-unes"), (0.35, "Beaucoup")])
SOURCE_OPTIONS = Options([("random", "Au hasard"), ("score", "D'une partition")])
SOURCE_ICONS = {"random": "random", "score": "score"}
ORDER_HELP = Table({0: "Les notes du morceau dans le désordre, les plus fréquentes plus souvent.",
              1: "La ligne du haut de la portée de sol, dans l'ordre, comme un déchiffrage.",
              2: "La ligne du bas de la portée de fa, dans l'ordre, comme un déchiffrage."})
MIN_DRILL_NOTES = 4


def load_drill(score_id):
    """Notes lisibles d'une partition de la bibliothèque (``None`` si inutilisable)."""
    lib = app().library
    row = lib.get(score_id) if score_id else None
    if not row or row.get("status") != READY or not lib.score_path(row):
        return None
    try:
        drill = extract(lib.load(row))
    except Exception:  # fichier abîmé : la partition n'est simplement pas proposée
        return None
    return drill if len(drill.notes) >= MIN_DRILL_NOTES else None


def _column():
    box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(12))
    box.bind(minimum_height=box.setter("height"))
    return box


class ExerciseOptionsScreen(ScrollScreen):
    title = "Réglages des exercices"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.input_box, self.reading_box, self.shared_box = _column(), _column(), _column()
        c = self.content
        c.add_widget(label(tr("Ils valent pour Chrono, Notes qui défilent, Série de notes et Survie."),
                           size="13sp", color=theme.MUTED))
        c.add_widget(section(tr("Lecture")))
        c.add_widget(self.input_box)
        c.add_widget(self.reading_box)
        c.add_widget(section(tr("Lecture et écriture")))
        c.add_widget(self.shared_box)

    def on_pre_enter(self, *_):
        a = app()
        self._drills = {}  # score_id → ScoreDrill (None : illisible)
        self.options = common_options.load(a.storage)
        self.config = common_options.apply(ExerciseConfig(), self.options)
        if self.config.score_id and not self._drill(self.config.score_id):
            self._set("score_id", 0)  # partition supprimée entre-temps
        self.source = "score" if self.config.score_id else "random"
        self.build()
        self.scroll.scroll_y = 1

    def _set(self, name, value):
        setattr(self.config, name, value)
        self.options[name] = value
        common_options.save(app().storage, self.options)

    def _drill(self, score_id):
        if score_id not in self._drills:
            self._drills[score_id] = load_drill(score_id)
        return self._drills[score_id]

    # --------------------------------------------------------------- vue
    def _segmented(self, options, value, on_change, icons=None):
        seg = Segmented(options=options, value=value, icons=icons or {}, above=bool(icons))
        seg.bind(value=lambda _w, v: on_change(v))
        return seg

    def _refresh(self):
        """Refait l'écran après un choix qui change les autres options, sans le faire bouger."""
        keep_place(self.scroll, self.reading_box, self.build)

    def build(self):
        cfg = self.config
        for box in (self.input_box, self.reading_box, self.shared_box):
            box.clear_widgets()
        card = Card()
        card.add_widget(section(tr("Répondre avec"), "piano"))
        card.add_widget(InputChoice(NOTES if self.source == "score" else cfg.content))
        self.input_box.add_widget(card)

        card = Card()
        card.add_widget(section(tr("Notes"), "note"))
        card.add_widget(self._segmented(SOURCE_OPTIONS, self.source, self._set_source,
                                        SOURCE_ICONS))
        if self.source == "score":
            self._build_score_choice(card)
        self.reading_box.add_widget(card)
        if self.source != "score":
            self._build_reading(self.reading_box)

        card = Card()
        card.add_widget(section(tr("Notes par page"), "book"))
        card.add_widget(self._segmented(PAGE_SIZES, cfg.page_size, lambda v: self._set("page_size", v)))
        card.add_widget(label(tr("Sans effet sur les notes qui défilent."), size="12sp", color=theme.MUTED))
        adaptive = SwitchRow(tr("Insister sur mes points faibles"),
                             tr("Les notes souvent ratées reviennent plus souvent"), active=cfg.adaptive,
                             icon="count")
        adaptive.bind(active=lambda _w, v: self._set("adaptive", v))
        card.add_widget(adaptive)
        card.add_widget(label(note_names(tr("Pour exiger la hauteur exacte ({G4}, pas n'importe quel {G}) : Réglages, "
                                            "sur l'accueil.")), size="12sp", color=theme.MUTED))
        self.shared_box.add_widget(card)

    def _build_reading(self, c):
        """Contenu, dièses et bémols : en lecture seulement."""
        cfg = self.config
        card = Card()
        card.add_widget(section(tr("À lire"), "eye"))
        card.add_widget(self._segmented(CONTENT_OPTIONS, cfg.content, self._set_content,
                                        CONTENT_ICONS))
        card.add_widget(label(CONTENT_HELP[cfg.content], size="12sp", color=theme.MUTED))
        if cfg.content == EAR:
            ref = SwitchRow(tr("Note de référence"), note_names(tr("Le {C4} est joué avant chaque note")),
                            active=cfg.reference, icon="sound")
            ref.bind(active=lambda _w, v: self._set("reference", v))
            card.add_widget(ref)
        if cfg.content == NOTES:
            melodic = SwitchRow(tr("Groupes de notes"), tr("Chaque note suit la précédente de près, "
                                   "comme une mélodie"), active=cfg.melodic, icon="notes")
            melodic.bind(active=lambda _w, v: self._set("melodic", v))
            card.add_widget(melodic)
        c.add_widget(card)

        card = Card()
        card.add_widget(section(tr("Armure"), "sharp"))
        key = Stepper(value=cfg.key, minimum=-7, maximum=7, step=1,
                      fmt=lambda v: key_short_name(int(v)))
        key.bind(value=lambda _w, v: self._set_key(int(v)))
        card.add_widget(key)
        self.key_label = label("", size="13sp", color=theme.MUTED, halign="center")
        card.add_widget(self.key_label)
        if cfg.content in (NOTES, EAR):  # intervalles et accords : l'armure seulement
            card.add_widget(section(tr("Altérations accidentelles"), "flat"))
            card.add_widget(self._segmented(ACCIDENTAL_RATES, cfg.accidentals,
                                            lambda v: self._set("accidentals", v)))
            card.add_widget(label(tr("Une altération vaut pour toute la page (une mesure). Les "
                                     "touches noires du clavier servent aux dièses et aux bémols."),
                                  size="12sp", color=theme.MUTED))
        c.add_widget(card)
        self._set_key(cfg.key)

    def _build_score_choice(self, card):
        cfg = self.config
        groups = self._ready_scores()
        if not groups:
            card.add_widget(label(tr("Aucune partition pour l'instant. Importez-en une ou ouvrez un "
                                     "morceau du catalogue depuis « Morceaux », sur l'accueil."),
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
            card.add_widget(label(tr("Choisissez le morceau à travailler."), size="13sp", color=theme.MUTED))
            return
        if drill is None:
            card.add_widget(label(tr("Pas assez de notes en clé de sol ou de fa dans cette partition."),
                                  size="13sp", color=theme.BAD))
            return
        orders = available_orders(drill)
        if cfg.score_order not in orders:
            self._set("score_order", 0)
        card.add_widget(section(tr("Ordre"), "list"))
        card.add_widget(self._segmented([(o, ORDER_TITLES[o]) for o in orders], cfg.score_order,
                                        self._set_order))
        self.order_label = label(ORDER_HELP[cfg.score_order], size="12sp", color=theme.MUTED)
        card.add_widget(self.order_label)
        clefs = " + ".join(tr("Sol") if c == TREBLE else tr("Fa") for c in drill.clefs)
        card.add_widget(label(tr("{n} notes lisibles", n=len(drill.notes)) + f" · {clefs} · "
                              + key_short_name(drill.key), size="13sp", color=theme.MUTED))

    def _set_source(self, value):
        if value != self.source:
            self.source = value
            if value == "random":
                self._set("score_id", 0)
            else:
                # Le dernier morceau travaillé, sinon le plus récent qui se lit,
                # en commençant par les partitions de l'utilisateur.
                last = app().storage.get("last_drill_score")
                ids = [r["id"] for _title, rows in self._ready_scores() for r in rows]
                for sid in ([last] if last in ids else []) + ids:
                    if self._drill(sid):
                        self._set("score_id", sid)
                        break
            self._refresh()

    def _set_score(self, score_id):
        if score_id != self.config.score_id:
            self._set("score_id", score_id)
            self._set("score_order", 0)
            self._refresh()

    def _set_order(self, value):
        self._set("score_order", value)
        self.order_label.text = ORDER_HELP[value]

    def _set_content(self, value):
        if value != self.config.content:
            self._set("content", value)
            self._refresh()

    def _set_key(self, value):
        self._set("key", value)
        self.key_label.text = (tr("Relative mineure : {key}. Les notes de l'armure "
                                  "sont altérées sans signe devant elles.", key=minor_name(value)) if value else
                               tr("Relative mineure : {key}.", key=minor_name(0)))

    # --------------------------------------------------------- partitions
    def _ready_scores(self):
        """(titre, partitions) : celles de l'utilisateur, puis celles fournies avec l'appli."""
        lib = app().library
        mine, provided = ([r for r in rows if r["status"] == READY and lib.score_path(r)]
                          for rows in lib.split_scores())
        return [(title, rows) for title, rows in ((tr("Mes partitions"), mine),
                                                  (tr("Morceaux fournis"), provided)) if rows]
