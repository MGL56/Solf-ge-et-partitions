"""Gammes et arpèges : choix (gamme du jour, niveaux) et écran de travail."""
import threading
from datetime import date

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from ...core import practice
from ...core.i18n import tr
from ...core.keys import displayed_accidentals, key_short_name
from ...core.notes import staff_position
from ...core.scales import (
    BOTH, BY_KEY, CLEF_OF, HAND_TITLES, ITEMS, LEFT, LEVEL_COUNT, RIGHT, SCALE, ScaleLog, key_of,
    level_items, pick_of_the_day, up_and_down,
)
from .. import theme
from ..practice import COUNT_IN, PracticeScreen
from ..scale_view import FingerKeyboard
from ..staff import StaffItem, StaffView
from ..widgets import Card, Segmented, SwitchRow, app, confirm, primary, secondary
from .base import ScrollScreen, label, section
from .pieces import RATING_ICONS

RATING_COLORS = {practice.HARD: "BAD", practice.GOOD: "WARN", practice.EASY: "GOOD"}


class ScalesScreen(ScrollScreen):
    title = "Gammes et arpèges"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.level = None

    def on_pre_enter(self, *_):
        self.refresh()

    def refresh(self):
        a = app()
        c = self.content
        c.clear_widgets()
        today = date.today()
        states = ScaleLog(a.storage).states()
        item = pick_of_the_day(states, today)
        if self.level is None:
            self.level = item.level
        done = [BY_KEY[k] for k, s in states.items() if s["day"] == today.isoformat() and k in BY_KEY]

        card = Card()
        card.add_widget(section(tr("À suivre") if done else tr("Gamme du jour"), "scales"))
        if done:
            names = ", ".join(i.title(a.naming) for i in done)
            card.add_widget(label(tr("Travaillé aujourd'hui : {names}", names=names), size="13sp", color=theme.GOOD))
        card.add_widget(label(item.title(a.naming), size="20sp", bold=True))
        state = states.get(item.key)
        card.add_widget(label(self._describe(item, state, today), size="13sp", color=theme.MUTED))
        card.add_widget(primary(tr("Travailler"), lambda: a.open_scale(item.key), height=dp(50),
                                icon="play"))
        c.add_widget(card)

        c.add_widget(section(tr("Difficulté"), "stats"))
        seg = Segmented(options=[(i, str(i + 1)) for i in range(LEVEL_COUNT)], value=self.level)
        seg.bind(value=self._set_level)
        c.add_widget(seg)
        seen = sum(1 for i in ITEMS if i.key in states)
        for kind, title in ((SCALE, tr("Gammes")), ("arpeggio", tr("Arpèges"))):
            card = Card()
            card.add_widget(section(title, "notes"))
            for i in level_items(self.level):
                if i.kind == kind:
                    card.add_widget(self._row(i, states.get(i.key), today))
            c.add_widget(card)
        c.add_widget(label(tr("{n} sur {total} déjà travaillés. Les gammes mineures sont "
                              "harmoniques. Les doigtés sont les plus courants : votre professeur "
                              "peut en préférer d'autres.", n=seen, total=len(ITEMS)), size="12sp", color=theme.MUTED))

    def _set_level(self, _w, value):
        self.level = value
        self.refresh()

    @staticmethod
    def _describe(item, state, today):
        parts = [key_short_name(item.fifths).split(" · ")[1]]
        if state:
            parts += [f"{state['bpm']} bpm", practice.due_text(state["due"], today)]
        else:
            parts.append(tr("jamais travaillé"))
        return " · ".join(parts)

    def _row(self, item, state, today):
        row = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(8))
        texts = BoxLayout(orientation="vertical")
        texts.add_widget(label(item.title(app().naming), size="15sp", bold=True, height=dp(26)))
        color = theme.named(RATING_COLORS[state["rating"]]) if state else theme.MUTED
        texts.add_widget(label(self._describe(item, state, today), size="12sp", color=color,
                               height=dp(20), shorten=True))
        row.add_widget(texts)
        row.add_widget(secondary(tr("Jouer"), lambda: app().open_scale(item.key), size_hint_x=None,
                                 width=dp(98), height=dp(42), pos_hint={"center_y": 0.5},
                                 icon="play"))
        return row


class ScalePlayScreen(PracticeScreen):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.item = ITEMS[0]
        self.hands, self.octaves = RIGHT, 1
        self.parts = []  # (notes, portée, clavier) par main
        self.info = label("", size="14sp", color=theme.MUTED, halign="center", height=dp(24))
        self.music = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8))
        self.music.bind(minimum_height=self.music.setter("height"))
        options = Card()
        self.hand_choice = Segmented(options=list(HAND_TITLES.items()), value=RIGHT)
        self.octave_choice = Segmented(options=[(1, tr("1 octave")), (2, tr("2 octaves"))], value=1)
        self.division = Segmented(options=[(1, tr("1 note par temps")), (2, tr("2 notes par temps"))], value=1)
        self.sound = SwitchRow(tr("Faire entendre les notes"), tr("Pour écouter le modèle avant de jouer"),
                               icon="sound")
        self.hand_choice.bind(value=self._changed)
        self.octave_choice.bind(value=self._changed)
        self.division.bind(value=lambda *_: self.stop_run())
        for w in (self.hand_choice, self.octave_choice, self.division, self.sound):
            options.add_widget(w)
        for w in (self.info, self.music, options):
            self.content.add_widget(w)

    def open(self, key, minutes=0):
        self.item = BY_KEY[key]
        self.begin(self.item.title(app().naming), minutes)
        state = ScaleLog(app().storage).state(key)
        self.tempo.value = state["bpm"] if state else 60
        self.hand_choice.value = state["hands"] if state else RIGHT
        self.octave_choice.value = state["octaves"] if state else 1
        self.build()

    def _changed(self, *_):
        self.stop_run()
        self.build()

    def build(self):
        self.hands, self.octaves = self.hand_choice.value, self.octave_choice.value
        self.music.clear_widgets()
        self.parts = []
        fifths = self.item.fifths
        for hand in ((RIGHT, LEFT) if self.hands == BOTH else (self.hands,)):
            notes = self.item.notes(hand, self.octaves)
            clef = CLEF_OF[hand]
            positions = [staff_position(n.note, clef) for n in notes]
            staff = StaffView(mode=clef, size_hint_y=None, height=dp(150), max_space=dp(11),
                              min_width_spaces=len(notes) * 1.75 + abs(fifths),
                              pos_range=[min(0, *positions), max(8, *positions)], key_fifths=fifths)
            keyboard = FingerKeyboard(size_hint_y=None, height=dp(104))
            keyboard.show({key_of(n.note): n.finger for n in notes})
            part = (notes, staff, keyboard)
            staff.bind(size=lambda *_a, p=part: self._draw_notes(p))
            if self.hands == BOTH:
                self.music.add_widget(section(HAND_TITLES[hand]))
            self.music.add_widget(staff)
            self.music.add_widget(keyboard)
            self.parts.append(part)
            self._draw_notes(part)
        self._show_info()
        midis = [n.note.midi for notes, _, _ in self.parts for n in notes]
        threading.Thread(target=app().prepare_sounds, args=(midis,), daemon=True).start()

    def _show_info(self):
        self.info.text = tr("Les chiffres sont les doigts : 1 = pouce, 5 = petit doigt")
        self.info.color = theme.MUTED

    def _draw_notes(self, part, current=None):
        notes, staff, keyboard = part
        clef = staff.mode
        signs = displayed_accidentals([(clef, n.note) for n in notes], self.item.fifths)
        staff.items = [
            StaffItem(clef, staff_position(n.note, clef), staff.slot_x(i, len(notes)),
                      color=theme.ACCENT if i == current else theme.INK, label=str(n.finger),
                      label_color=theme.ACCENT if i == current else theme.MUTED, accidental=sign)
            for i, (n, sign) in enumerate(zip(notes, signs))]
        keyboard.current = key_of(notes[current].note) if current is not None else None

    # ----------------------------------------------------------- métronome
    def toggle_run(self):
        self.metronome.division = self.division.value
        super().toggle_run()

    def stop_run(self):
        super().stop_run()
        for part in getattr(self, "parts", ()):
            self._draw_notes(part)
        if getattr(self, "parts", None):
            self._show_info()

    def on_tick(self, tick):
        tick -= COUNT_IN * self.metronome.division
        if tick < 0:
            if tick % self.metronome.division == 0:
                self.countdown.number = -tick // self.metronome.division
            return
        self.countdown.go()
        self.played = True
        self.info.color = theme.ACCENT
        index = up_and_down(len(self.parts[0][0]), tick)
        for part in self.parts:
            self._draw_notes(part, index)
            if self.sound.active:
                app().play_note(part[0][index].note.midi)
        self.info.text = " · ".join(tr("{note}, doigt {n}", note=p[0][index].note.name(app().naming),
                                       n=p[0][index].finger)
                                    for p in self.parts)

    # ----------------------------------------------------------------- fin
    def ask_finish(self):
        self.stop_run()
        confirm(tr("Comment était-ce ?"), (f"{self.topbar.title} · {int(self.tempo.value)} bpm. "
                   + tr("Votre réponse fixe la prochaine révision.")),
                [(title, lambda r=rating: self._finish(r), rating == practice.GOOD,
                  RATING_ICONS[rating])
                 for rating, title in practice.RATING_TITLES.items()]
                + [(tr("Continuer"), None, False, "play")])

    def _finish(self, rating):
        ScaleLog(app().storage).add(self.item.key, self.hands, self.octaves,
                                    int(self.tempo.value), rating, self.elapsed)
        self.save(practice.SCALE, self.topbar.title)
