"""Aide-mémoire : les notes sur plusieurs octaves, dans chaque clé, et quelques repères."""
from kivy.metrics import dp
from kivy.uix.scrollview import ScrollView

from ...core.notes import BASS, TREBLE, Note, note_at, note_range, staff_position
from .. import theme
from ..staff import StaffItem, StaffView
from ..widgets import Card, Segmented, app
from .base import ScrollScreen, label, section

VIEWS = [(TREBLE, "Clé de sol"), (BASS, "Clé de fa"), ("grand", "Les deux")]
MIDDLE_C = Note.parse("C4")
NOTE_WIDTH = dp(42)  # largeur horizontale par note sur les portées défilantes


def _sequence(view):
    """Notes à afficher, dans l'ordre, sous forme ``(clé, note)``."""
    if view == "grand":
        low, high = Note.parse("C2").step, Note.parse("C6").step
        return [(BASS if step < MIDDLE_C.step else TREBLE, Note(step)) for step in range(low, high + 1)]
    return [(view, n) for n in note_range(view, 3)]


def _staff(mode, pairs, naming, height, highlight=None, scroll_width=None):
    """Portée remplie des notes ``pairs``, avec leur nom dessous."""
    sv = StaffView(mode=mode, size_hint=(None if scroll_width else 1, None), height=height,
                   max_space=dp(12), min_width_spaces=max(8, 2.2 * len(pairs)))
    if scroll_width:
        sv.width = scroll_width
    positions = [staff_position(n, c) for c, n in pairs]
    sv.pos_range = [min(positions + [0]), max(positions + [8])]

    def fill(*_):
        items = []
        for i, (clef, note) in enumerate(pairs):
            special = highlight is not None and note == highlight
            color = theme.BLUE if special else theme.INK
            items.append(StaffItem(clef, staff_position(note, clef), sv.slot_x(i, len(pairs)),
                                   color=color, label=note.label(naming),
                                   label_color=theme.BLUE if special else theme.MUTED))
        sv.items = items

    sv.bind(size=fill)
    fill()
    return sv


class HelpScreen(ScrollScreen):
    title = "Aide-mémoire"

    def on_pre_enter(self, *_):
        self.view = getattr(self, "view", TREBLE)
        self.build()

    def build(self):
        naming = app().naming
        c = self.content
        c.clear_widgets()

        choice = Segmented(options=VIEWS, value=self.view, above=True,
                           icons={TREBLE: "treble", BASS: "bass", "grand": "clefs"})
        choice.bind(value=lambda _w, v: self._switch(v))
        c.add_widget(choice)

        # Toutes les notes, sur une portée qui défile horizontalement.
        card = Card()
        card.add_widget(section("Toutes les notes sur 3 octaves" if self.view != "grand"
                                else "Système de piano, du Do2 au Do6"))
        pairs = _sequence(self.view)
        mode = self.view
        height = dp(330) if mode == "grand" else dp(210)
        scroller = ScrollView(do_scroll_y=False, size_hint_y=None, height=height + dp(6), bar_width=dp(3))
        scroller.add_widget(_staff(mode, pairs, naming, height, highlight=MIDDLE_C,
                                   scroll_width=NOTE_WIDTH * len(pairs) + dp(90)))
        card.add_widget(scroller)
        card.add_widget(label("Faites défiler la portée horizontalement. Le do central (Do4) est "
                              "en bleu.", size="12sp", color=theme.MUTED))
        c.add_widget(card)

        # Repères : lignes et interlignes de chaque clé affichée.
        for clef in ((TREBLE, BASS) if self.view == "grand" else (self.view,)):
            card = Card()
            title = "Clé de sol" if clef == TREBLE else "Clé de fa"
            card.add_widget(section(f"Repères · {title}"))
            lines = [(clef, note_at(clef, p)) for p in range(0, 9, 2)]
            spaces = [(clef, note_at(clef, p)) for p in range(1, 8, 2)]
            card.add_widget(label("Sur les lignes, de bas en haut : "
                                  + " · ".join(n.name(naming) for _, n in lines), size="14sp"))
            card.add_widget(_staff(clef, lines, naming, dp(130)))
            card.add_widget(label("Dans les interlignes : "
                                  + " · ".join(n.name(naming) for _, n in spaces), size="14sp"))
            card.add_widget(_staff(clef, spaces, naming, dp(130)))
            anchor = "Sol4, sur la 2e ligne" if clef == TREBLE else "Fa3, sur la 4e ligne"
            card.add_widget(label(f"La clé indique où se trouve le {anchor} : la clé de "
                                  f"{'sol' if clef == TREBLE else 'fa'} s'enroule autour de cette "
                                  "ligne.", size="13sp", color=theme.MUTED))
            c.add_widget(card)

        # Le do central et la numérotation des octaves.
        card = Card()
        card.add_widget(section("Le do central et les octaves"))
        card.add_widget(label("Le do central (Do4) se trouve sur une ligne supplémentaire, juste "
                              "sous la clé de sol et juste au-dessus de la clé de fa : c'est la "
                              "même note, écrite de deux façons.", size="14sp"))
        card.add_widget(_staff("grand", [(TREBLE, MIDDLE_C), (BASS, MIDDLE_C)], naming, dp(230),
                               highlight=MIDDLE_C))
        card.add_widget(label("Le chiffre après le nom est l'octave. Il augmente à chaque Do : "
                              "Si3 est juste sous Do4, Ré4 juste au-dessus. Le La4 est le la du "
                              "diapason (440 Hz).", size="14sp"))
        c.add_widget(card)
        self.scroll.scroll_y = 1

    def _switch(self, view):
        self.view = view
        self.build()

