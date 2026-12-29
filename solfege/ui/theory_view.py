"""Figures des leçons de théorie : à toucher pour entendre une note, à écouter en entier."""
from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.graphics import Color, Line, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.properties import DictProperty, ListProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget

from ..core import theory
from ..core.i18n import tr
from ..core.notes import Note, staff_position
from ..core.scales import key_of
from . import theme
from .keyboard import PianoKeyboard
from .rhythm_view import RhythmView
from .screens.base import label
from .staff import NOTEHEAD_WIDTH, StaffItem, StaffView, glyph, text_texture
from .widgets import app, secondary

NOTE_S = 0.55  # écart entre deux notes jouées à la suite
CHORD_S = 1.0
RHYTHM_BPM = 72


class Sequence:
    """Joue une suite d'événements ``(instant, action)``. Une seule suite sonne à la fois."""

    current = None

    def __init__(self, events, on_end=None):
        Sequence.stop_current()
        Sequence.current = self
        self.on_end = on_end
        self.clocks = [Clock.schedule_once(lambda _dt, act=act: act(), at) for at, act in events]
        last = max((at for at, _ in events), default=0)
        self.clocks.append(Clock.schedule_once(lambda _dt: self.stop(), last + 0.05))

    def stop(self):
        for ev in self.clocks:
            ev.cancel()
        if Sequence.current is self:
            Sequence.current = None
        if self.on_end:
            self.on_end()

    @classmethod
    def stop_current(cls):
        if cls.current:
            cls.current.stop()


def play_midis(midis):
    for m in midis:
        app().play_note(m)


def play_sounds(sounds, on_step=lambda i: None, on_end=None):
    """Joue les groupes de notes l'un après l'autre ; ``on_step(i)`` suit la lecture."""
    step = CHORD_S if any(len(s) > 1 for s in sounds) else NOTE_S

    def act(i):
        on_step(i)
        play_midis(sounds[i])

    events = [(i * step, lambda i=i: act(i)) for i in range(len(sounds))]
    events.append((len(sounds) * step, lambda: None))
    return Sequence(events, on_end)


class LessonStaff(StaffView):
    """Portée d'une leçon : toucher une colonne la fait entendre."""

    def __init__(self, figure, naming, **kw):
        self.figure = figure
        self.columns = figure.columns()
        self.active = None
        count = len(self.columns)
        signs = any(a is not None for a in figure.accidentals())
        kw.setdefault("height", dp(230) if figure.mode == "grand" else dp(132))
        super().__init__(mode=figure.mode, size_hint_y=None, max_space=dp(12),
                         min_width_spaces=max(8, (3.0 if signs else 2.6) * count), key_fifths=figure.key, **kw)
        positions = [staff_position(n, c) for c, notes in self.columns for n in notes]
        self.pos_range = [min(positions + [0]), max(positions + [8])]
        self.accidental_room = signs
        self.names = ([theory.fill(t, naming) for t in figure.labels] if figure.labels is not None
                      else [notes[0].label(naming) if count < 7 else notes[0].name(naming)
                            for _, notes in self.columns])
        self.show_labels = any(self.names)
        self.bind(size=self.fill)
        self.fill()

    def fill(self, *_):
        items = []
        signs = self.figure.accidentals()
        for i, (clef, notes) in enumerate(self.columns):
            on = i == self.active
            first, *others = [staff_position(n, clef) for n in notes]
            items.append(StaffItem(
                clef, first, self.slot_x(i, len(self.columns)), chord=tuple(others),
                color=theme.ACCENT if on else theme.INK, label=self.names[i],
                label_color=theme.ACCENT if on else theme.MUTED, accidental=signs[i]))
        self.items = items

    def light(self, i):
        self.active = i
        self.fill()

    def on_touch_down(self, touch):
        if self.disabled or not self.collide_point(*touch.pos) or not self.items:
            return super().on_touch_down(touch)
        xs = [self.x_px(it.x + NOTEHEAD_WIDTH / 2) for it in self.items]
        i = min(range(len(xs)), key=lambda k: abs(xs[k] - touch.x))
        if abs(xs[i] - touch.x) <= max(dp(24), 1.5 * self.space):
            play_sounds([self.figure.sounds()[i]], lambda _i: self.light(i),
                        lambda: self.light(None))
        return True


class LessonKeyboard(PianoKeyboard):
    """Clavier d'une leçon : pastilles sur les touches à regarder, chaque touche sonne."""

    marks = DictProperty({})  # (degré, altération) → texte
    lit = ListProperty([])

    def __init__(self, figure, naming, **kw):
        self.figure = figure
        self.on_answer = None  # question : reçoit la touche au lieu de seulement la jouer
        kw.setdefault("height", dp(118))
        super().__init__(size_hint_y=None, show_labels=False, chromatic=True, **kw)
        self.set_range(Note.parse(figure.low).step, Note.parse(figure.high).step)
        self.keys = [key_of(n) for n in figure.notes()]
        self.marks = {key_of(n): n.name(naming) if text is None else text
                      for n, (_, text) in zip(figure.notes(), figure.marks)}
        self.bind(marks=self._trigger, lit=self._trigger)

    def light(self, i):
        self.lit = [] if i is None else self.keys if self.figure.chord else [self.keys[i]]

    def on_key(self, step, alter):
        if self.on_answer:
            self.on_answer(step, alter)
            return
        self.flash((step, alter), theme.ACCENT)
        app().play_note(Note(step, alter).midi)

    def on_touch_down(self, touch):
        return False if self.disabled else super().on_touch_down(touch)

    def _key_text(self, step):
        return ""

    def _draw(self, *_):
        super()._draw()
        kw = self._key_width()
        black = {(step, 1): (bx + bw / 2, by, bw) for step, bx, by, bw, _ in self._black_rects()}
        with self.canvas:
            for key, text in self.marks.items():
                on = key in self.lit
                if key[1]:
                    cx, y, w = black[key]
                    y, w = y + dp(4), kw * 0.95  # déborde de la touche, pour rester lisible
                else:
                    cx, y, w = self.x + (key[0] - self.first_step + 0.5) * kw, self.y + dp(8), kw
                h = dp(24)
                w = min(w - dp(3), dp(34))
                size = min(dp(14), w / max(1.0, 0.62 * len(text)))
                cache = ("mark", text, round(size))
                if cache not in self._label_cache:
                    cl = CoreLabel(text=text, font_size=size, bold=True)
                    cl.refresh()
                    self._label_cache[cache] = cl.texture
                tex = self._label_cache[cache]
                Color(*(theme.ACCENT if on else theme.ACCENT_SOFT))
                RoundedRectangle(pos=(cx - w / 2, y), size=(w, h), radius=[min(w, h) / 2])
                Color(*(theme.ON_ACCENT if on else theme.ACCENT))
                Rectangle(texture=tex, size=tex.size,
                          pos=(cx - tex.width / 2, y + (h - tex.height) / 2))


class LessonRhythm(RhythmView):
    """Mesures d'une leçon, avec les temps comptés dessous et les liaisons."""

    def __init__(self, figure, **kw):
        self.figure = figure
        half = any(f.duration.denominator > 1 for m in figure.measures() for f in m)
        # Largeur nécessaire en interlignes : les croches demandent plus de place par temps.
        count = len(figure.measures())
        self.needed = 4.6 + count * (2.6 + figure.beats * (5.0 if half else 2.0))
        super().__init__(size_hint_y=None, height=dp(112), **kw)
        self.beats = figure.beats
        self.signature = figure.signature
        self.measures = figure.measures()

    @property
    def space(self):
        return max(1.0, min(self.height / 9, dp(13), self.width / self.needed))

    def redraw(self, *_):
        super().redraw()
        s = self.space
        y = self.center_y + s
        with self.canvas:
            for m, i in self.figure.ties():
                start = m * self.beats + sum(f.duration for f in self.measures[m][:i])
                x0 = self.beat_x(float(start)) + 0.6 * s
                x1 = self.beat_x(float(start + self.measures[m][i].duration)) + 0.6 * s
                Color(*theme.INK)
                Line(bezier=(x0, y - 0.9 * s, x0 + s, y - 2 * s, x1 - s, y - 2 * s, x1, y - 0.9 * s),
                     width=max(1, 0.09 * s))
            if self.figure.counts:
                for pos, text in self.figure.count_marks():
                    strong = text == "1"
                    tex = text_texture(text, dp(13), bold=strong)
                    x = self.beat_x(float(pos)) + 0.6 * s
                    if text == "et":
                        Color(*theme.FAINT)
                    else:
                        Color(*(theme.ACCENT if strong else theme.MUTED))
                    Rectangle(texture=tex, size=tex.size, pos=(x - tex.width / 2, y - 4.6 * s))

    def light(self, cursor):
        self.cursor = cursor

    def play(self, on_end):
        """Métronome sur chaque temps ; les notes sonnent par-dessus."""
        beat = 60 / RHYTHM_BPM
        total = self.beats * len(self.measures)
        events = [(b * beat, lambda b=b: app().play_click(b % self.beats == 0))
                  for b in range(int(total))]
        for pos, _, _ in self.figure.onsets():
            events.append((float(pos) * beat, lambda: app().play_note(72)))
        # Le curseur passe sur chaque figure, silences et notes tenues compris.
        for m, measure in enumerate(self.measures):
            pos = m * self.beats
            for f in measure:
                events.append((float(pos) * beat, lambda p=float(pos): self.light(p)))
                pos += f.duration
        events.append((total * beat, lambda: None))
        return Sequence(events, on_end)


class SignGlyph(Widget):
    """Signe de la police Bravura, centré ; plusieurs chiffres sont superposés (chiffrage)."""

    def __init__(self, chars, space=dp(10), **kw):
        super().__init__(**kw)
        self.chars, self.space = chars, space
        self._trigger = Clock.create_trigger(self._draw, -1)
        self.bind(pos=self._trigger, size=self._trigger)

    def _draw(self, *_):
        self.canvas.clear()
        stacked = self.chars.startswith(" ")
        chars = self.chars.strip()
        s = self.space
        with self.canvas:
            Color(*theme.INK)
            if chars in (theory.REST_4, theory.REST_2):  # leur ligne fait la différence
                Rectangle(pos=(self.center_x - 1.6 * s, self.center_y - dp(0.6)),
                          size=(3.2 * s, dp(1.2)))
            for i, char in enumerate(chars):
                tex, base = glyph(char, 4 * s)
                top, bottom = ink(char, 4 * s)
                y = self.center_y - (top + bottom) / 2
                if chars in (theory.REST_4, theory.REST_2):
                    y = self.center_y
                if stacked and len(chars) == 2:
                    y = self.center_y + (s if i == 0 else -s)
                Rectangle(texture=tex, size=tex.size, pos=(self.center_x - tex.width / 2, y - base))


_ink_cache = {}


def ink(char, px):
    """Haut et bas de l'encre d'un signe, par rapport à sa ligne de base."""
    key = (char, round(px))
    if key not in _ink_cache:
        tex, base = glyph(char, px)
        data, (w, h) = tex.pixels, tex.size
        rows = [r for r in range(h) if any(data[r * w * 4 + 3:(r + 1) * w * 4:4])]
        # ``pixels`` commence par la ligne du haut.
        top, bottom = (h - rows[0], h - 1 - rows[-1]) if rows else (0, 0)
        _ink_cache[key] = (top - base, bottom - base)
    return _ink_cache[key]


def signs_table(figure, naming):
    box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6))
    box.bind(minimum_height=box.setter("height"))
    for chars, name, text in figure.rows:
        if not name:  # question : le signe seul, en grand
            box.add_widget(SignGlyph(chars, dp(15), size_hint_y=None, height=dp(96)))
            continue
        row = BoxLayout(size_hint_y=None, height=dp(54), spacing=dp(12))
        row.add_widget(SignGlyph(chars, dp(9), size_hint_x=None, width=dp(58)))
        texts = BoxLayout(orientation="vertical", size_hint_y=None, pos_hint={"center_y": 0.5})
        texts.bind(minimum_height=texts.setter("height"))
        texts.bind(height=lambda _w, h, row=row: setattr(row, "height", max(dp(54), h)))
        texts.add_widget(label(name, size="15sp", bold=True))
        texts.add_widget(label(theory.fill(text, naming), size="13sp", color=theme.MUTED))
        row.add_widget(texts)
        box.add_widget(row)
    return box


class TipBox(BoxLayout):
    def __init__(self, text, **kw):
        super().__init__(size_hint_y=None, padding=(dp(12), dp(10)), **kw)
        self.bind(minimum_height=self.setter("height"), pos=self._draw, size=self._draw)
        self.add_widget(label(text, size="14sp"))

    def _draw(self, *_):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*theme.OCHRE_SOFT)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])


class ListenButton(BoxLayout):
    """« Écouter » : joue la figure, ou l'arrête."""

    def __init__(self, start, **kw):
        super().__init__(size_hint_y=None, height=dp(44), **kw)
        self.start = start
        self.sequence = None
        self.button = secondary(tr("Écouter"), self.toggle, height=dp(44), fg=theme.ACCENT,
                                icon="sound")
        self.add_widget(self.button)

    def toggle(self):
        if self.sequence:
            self.sequence.stop()
            return
        self.sequence = self.start(self._ended)
        self.button.text, self.button.icon = tr("Arrêter"), "stop"

    def _ended(self):
        self.sequence = None
        self.button.text, self.button.icon = tr("Écouter"), "sound"


def block_widgets(block, naming, sound=True, listen=True):
    """Widgets d'un élément de leçon, dans l'ordre. ``listen`` : avec un bouton Écouter."""
    if isinstance(block, theory.Text):
        return [label(theory.fill(block.text, naming), size="15sp")]
    if isinstance(block, theory.Tip):
        return [TipBox(theory.fill(block.text, naming))]
    if isinstance(block, theory.Signs):
        return [signs_table(block, naming)]
    if isinstance(block, theory.Rhythm):
        view = LessonRhythm(block)

        def start(done):
            return view.play(lambda: (view.light(None), done()))
        return [view, ListenButton(start)] if sound and listen else [view]
    if isinstance(block, theory.Keys):
        view = LessonKeyboard(block, naming)
        several = block.listen and len(block.marks) > 1
    else:
        view = LessonStaff(block, naming)
        several = len(block.notes) > 1

    def start(done):
        return play_sounds(block.sounds(), view.light, lambda: (view.light(None), done()))
    return [view, ListenButton(start)] if sound and listen and several else [view]
