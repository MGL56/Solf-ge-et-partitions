"""Écrire une partition : réglages de départ, puis saisie des notes avec un clavier de piano.

Le retour et « Terminer » enregistrent : rien de ce qui est écrit n'est perdu en quittant.
"""
from __future__ import annotations

import threading
import time
from copy import deepcopy

from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, InstructionGroup, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput

from ...core import composer
from ...core.composer import LEFT, RIGHT, Composer, Composition
from ...core.engrave import Glyph
from ...core.i18n import tr
from ...core.keys import MINOR, tonic
from ...core.musicxml import ScoreError
from ...core.notes import letter_names, note_name
from ...core.pieces import Notebook, hand_measures
from ...core.playback import build_timeline
from .. import theme
from ..keyboard import PianoKeyboard, PianoOverview
from ..score_view import ScoreView
from ..widgets import (
    NAME_HINT, RequiredNote, Segmented, Stepper, TopBar, app, confirm, fit_words,
    primary, required_star, secondary,
)
from .base import ScrollScreen, section
from .score import IconButton

LENGTH_ICONS = ((16, "whole"), (8, "half"), (4, "quarter"), (2, "eighth"), (1, "16th"))
FIRST_KEYS = {RIGHT: 28, LEFT: 21}  # Do4 et Do3
ROW = dp(42)


def key_choice(key):
    """Tonalité majeure et sa relative mineure, l'une sous l'autre."""
    return f"{tonic(key)}\n{tonic(key, MINOR)} m"


class ComposeSetupScreen(ScrollScreen):
    """Titre, portées, mesure, tonalité et tempo ; modifiables ensuite en touchant le titre."""

    title = "Nouvelle partition"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.comp = None
        self.writing = False  # réglages d'une partition déjà commencée

    def open(self, comp: Composition, writing=False):
        self.comp, self.writing = comp, writing
        self.topbar.title = tr("Réglages de la partition") if writing else tr(self.title)
        self.scroll.scroll_y = 1
        c = self.content
        c.clear_widgets()
        head = section(tr("Titre"), "write")
        head.markup = True
        head.text += required_star()
        c.add_widget(head)
        self.field = TextInput(text=comp.title, hint_text=tr(NAME_HINT),
                               hint_text_color=theme.FAINT, multiline=False, write_tab=False,
                               size_hint_y=None, height=dp(46), font_size="16sp",
                               padding=(dp(10), dp(12)), background_color=theme.CARD,
                               background_normal="", background_active="", foreground_color=theme.INK,
                               cursor_color=theme.ACCENT)
        c.add_widget(self.field)
        self.note = RequiredNote(self.field, tr("Donnez un titre à votre partition."))
        c.add_widget(self.note)
        self.hands = None
        if not comp.voices[LEFT]:  # sinon des notes disparaîtraient
            c.add_widget(section(tr("Portées"), "clefs"))
            self.hands = Segmented(options=[(2, tr("Deux mains")), (1, tr("Main droite seule"))],
                                   value=comp.hands)
            c.add_widget(self.hands)
        c.add_widget(section(tr("Mesure"), "rhythm"))
        self.time = Segmented(options=[(t, f"{t[0]}/{t[1]}") for t in composer.TIMES],
                              value=comp.time)
        c.add_widget(self.time)
        c.add_widget(section(tr("Tonalité"), "sharp"))
        self.key = Segmented(options=[(k, key_choice(k)) for k in composer.KEYS],
                             value=comp.key, height=dp(54))
        c.add_widget(self.key)
        c.add_widget(section(tr("Tempo"), "speed"))
        self.tempo = Stepper(minimum=composer.MIN_TEMPO, maximum=composer.MAX_TEMPO, step=5,
                             value=comp.tempo, fmt=lambda v: tr("{n} noires par minute", n=int(v)))
        c.add_widget(self.tempo)
        self.set_footer(primary(tr("Reprendre") if writing else tr("Commencer à écrire"), self._submit,
                                height=dp(54), icon="write"))

    def _submit(self):
        if self.note.check():
            self._start()
        else:
            self.scroll.scroll_y = 1

    def _apply(self):
        comp = self.comp
        comp.title = self.field.text.strip()[:200] or comp.title
        comp.hands = self.hands.value if self.hands else 2
        comp.time, comp.key, comp.tempo = self.time.value, self.key.value, int(self.tempo.value)

    def _start(self):
        self.field.focus = False
        self._apply()
        a = app()
        if not self.writing:
            a.sm.get_screen("compose").open(self.comp)
        a.go("compose", history=False)

    def ask_leave(self) -> bool:
        if not self.writing:
            return False
        self._start()  # titre effacé : l'ancien est gardé
        return True

    def app_paused(self):
        if self.writing:
            self._apply()
            app().sm.get_screen("compose").save()


class ComposeView(ScoreView):
    """Partition en cours d'écriture, avec l'endroit où la prochaine note s'écrira."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.picking = True
        self.filler = set()  # silences de remplissage, pas dessinés
        self.caret = None  # (mesure, position, portée)

    def engrave(self, width):
        page = super().engrave(width)
        for system in page.systems:
            system.items = [i for i in system.items
                            if not (isinstance(i, Glyph) and i.note_id in self.filler)]
        return page

    def _caret_place(self):
        if self.page is None or self.caret is None:
            return None
        measure, onset, staff = self.caret
        found = self.page.locate(measure, onset)
        return found and (self.page.systems[found[0]], found[1], staff)

    def _draw_overlay(self):
        super()._draw_overlay()
        place = self._caret_place()
        if place is None:
            return
        system, x, staff = place
        s, bottom = self.space, system.staves[staff].y
        left, low = self._xy(x - 1.0, bottom + 1.2)
        group = InstructionGroup()
        group.add(Color(*theme.with_alpha(theme.ACCENT, 0.3)))
        group.add(RoundedRectangle(pos=(left, low), size=(2.0 * s, 6.4 * s), radius=[0.4 * s]))
        self.canvas.after.add(group)

    def staff_at(self, y):
        """Portée (0 = la première) la plus proche d'une hauteur en pixels."""
        y = (self.top - y) / self.space
        index = self.page.system_at(y) if self.page else None
        if index is None:
            return 0
        staves = self.page.systems[index].staves
        return min(range(len(staves)), key=lambda i: abs(staves[i].y - 2 - y))

    def focus_bounds(self, note_id):
        """(bas, haut), depuis le bas de la page, du système à garder visible."""
        if self.page is None:
            return None
        heads = self.page.heads.get(note_id)
        place = self._caret_place()
        system = self.page.systems[heads[0][0]] if heads else place and place[0]
        return system and (self.height - system.bottom * self.space,
                           self.height - system.top * self.space)


class ComposeScreen(Screen):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.composer = None
        self.score_id = None
        self._saved = None  # dernière version enregistrée
        self._rendering = None
        self._first = dict(FIRST_KEYS)  # première touche affichée, par main
        self._playing = None  # (chronologie, instant de départ, prochaine note)
        self._play_event = None

        root = BoxLayout(orientation="vertical")
        self.topbar = TopBar(title_size="16sp", title_tap=self._settings)
        square = dict(size_hint=(None, None), size=(dp(44), dp(42)), pos_hint={"center_y": 0.5})
        self.undo_button = IconButton("undo", self._undo, **square)
        self.play_button = IconButton("play", self._toggle_play, **square)
        self.topbar.add_widget(self.undo_button)
        self.topbar.add_widget(self.play_button)
        finish = primary(tr("Terminer"), lambda: app().go_back(), height=dp(42), size_hint_x=None,
                         width=dp(94), pos_hint={"center_y": 0.5})
        self.topbar.add_widget(finish)
        self.finish_buttons = [self.undo_button, self.play_button, finish]
        root.add_widget(self.topbar)

        self.scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        self.view = ComposeView()
        self.view.bind(on_pick=self._on_pick, page=lambda *_: Clock.schedule_once(self._follow, 0))
        self.scroll.add_widget(self.view)
        root.add_widget(self.scroll)

        self.panel = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6),
                               padding=(dp(8), dp(4), dp(8), dp(6)))
        self.panel.bind(minimum_height=self.panel.setter("height"))
        root.add_widget(self.panel)
        self._build_tools()
        self.keyboard = PianoKeyboard(chromatic=True, size_hint_y=None)
        self.keyboard.bind(on_key=self._on_key)
        root.add_widget(self.keyboard)
        self.add_widget(root)
        Window.bind(size=self._layout)
        self._layout()

    # ------------------------------------------------------------- boutons
    def _build_tools(self):
        self.info = Label(color=theme.INK, font_size="14sp", halign="left", valign="middle",
                          shorten=True, shorten_from="right")
        self.info.bind(size=lambda w, s: setattr(w, "text_size", s))
        small = dict(height=dp(36), font_size="13sp", size_hint_x=None)
        self.before_button = secondary(tr("Insérer avant"), self._insert_before, width=dp(110), **small)
        self.end_button = secondary(tr("Fini"), self._to_end, width=dp(56), **small)
        self.info_row = BoxLayout(size_hint_y=None, height=dp(36), spacing=dp(6))

        self.length_buttons = {
            base: IconButton(icon, lambda base=base: self._change("set_base", base), height=ROW)
            for base, icon in LENGTH_ICONS}
        text = dict(height=ROW, font_size="13sp")
        self.dot_button = fit_words(secondary(tr("pointée"), lambda: self._change("toggle_dot"),
                                              size_hint_x=1.25, **text), margin=dp(12))
        self.rest_button = IconButton("rest", lambda: self._change("rest"), height=ROW)
        self.chord_button = secondary(tr("Accord"), self._toggle_chord, **text)
        self.spell_button = secondary("# / b", self._respell, **text)
        self.erase_button = secondary(tr("Effacer"), lambda: self._change("erase"), **text)
        self.lengths = [*self.length_buttons.values(), self.dot_button]
        self.actions = [self.rest_button, self.chord_button, self.spell_button, self.erase_button]

        side = dict(height=dp(36), size_hint_x=None, width=dp(78), font_size="13sp")
        self.lower = secondary("\u2039 " + tr("Grave"), lambda: self._shift(-7), **side)
        self.higher = secondary(tr("Aigu") + " \u203A", lambda: self._shift(7), **side)
        self.overview = PianoOverview(size_hint_y=None, height=dp(36))
        self.overview.bind(on_move=lambda _w, first: self._show_from(first))
        self.hands = Segmented(options=[(LEFT, tr("Main gauche")), (RIGHT, tr("Main droite"))],
                               value=RIGHT, height=ROW)
        self.hands.bind(value=self._on_hand)
        self.one_hand = Label(text=tr("Main droite"), color=theme.MUTED, font_size="14sp")

    def _layout(self, *_):
        """En portrait, une ligne par groupe de boutons ; en paysage, deux lignes en tout
        (le piano miniature y suffit, sans « Grave » ni « Aigu »)."""
        wide = Window.width > Window.height
        for w in (*self.lengths, *self.actions, self.lower, self.higher, self.overview,
                  self.hands, self.one_hand, self.info, self.info_row):
            if w.parent:
                w.parent.remove_widget(w)
        self.panel.clear_widgets()
        two = self.composer is None or self.composer.comp.hands == 2
        hands = self.hands if two else self.one_hand
        octaves = [self.lower, self.overview, self.higher]
        self.info_row.size_hint_x = 1.5 if wide else 1
        groups = ([[self.info_row, hands, self.overview], self.lengths + self.actions] if wide
                  else [[self.info_row], self.lengths, self.actions, *([[hands]] if two else []), octaves])
        for widgets in groups:
            row = BoxLayout(size_hint_y=None, height=ROW, spacing=dp(6))
            for w in widgets:
                row.add_widget(w)
            if widgets in ([self.info_row], octaves):
                row.height = dp(36)
            self.panel.add_widget(row)
        self.keyboard.height = min(dp(160), Window.height * (0.27 if wide else 0.19))
        self.keyboard.white_count = 15 if wide else 8
        if self.composer:
            self._show_keys()

    # ------------------------------------------------------------ ouverture
    def open(self, comp: Composition, score_id=None):
        self._stop()
        self.composer = Composer(comp)
        self.score_id = score_id
        self._saved = deepcopy(comp) if score_id else None
        self._first = dict(FIRST_KEYS)
        for hand, voice in enumerate(comp.voices):
            last = next((e for e in reversed(voice) if e.notes), None)
            if last:
                self._reveal(hand, last.notes[0][0])
        self.scroll.scroll_y = 1

    def on_pre_enter(self, *_):
        if self.composer is None:
            return
        self.topbar.title = self.composer.comp.title
        self.keyboard.labels = letter_names(app().naming)
        self.view.zoom = app().settings_get("score_zoom", 1.0)
        self._layout()
        self._refresh()
        self._load_sounds()

    def _load_sounds(self, then=lambda: None):
        """Prépare les sons de la partition et des touches affichées : sur Android, un son pas
        encore chargé ne s'entend pas."""
        a, first = app(), int(self.keyboard.first_step)
        midis = {composer.midi(n) for v in self.composer.comp.voices for e in v for n in e.notes}
        low, high = (composer.midi((first + k, 0)) for k in (0, self.keyboard.white_count - 1))
        midis.update(range(low, high + 1))

        def prepare():
            a.prepare_sounds(midis)
            Clock.schedule_once(lambda *_: then(), 0.2)

        threading.Thread(target=prepare, daemon=True).start()

    def tour_targets(self):
        return {"lengths": self.lengths, "keyboard": [self.overview, self.keyboard],
                "page": self.scroll, "finish": self.finish_buttons}

    def on_leave(self, *_):
        self._stop()

    def _settings(self):
        """Titre touché : mesure, tonalité et tempo restent modifiables."""
        self._stop()
        app().sm.get_screen("compose_setup").open(self.composer.comp, writing=True)
        app().go("compose_setup", history=False)

    # ------------------------------------------------------------ affichage
    def _refresh(self):
        c = self.composer
        r = self._rendering = c.render()
        r.score.title = ""  # déjà dans le bandeau
        self.view.filler = r.filler
        self.view.caret = (*r.caret, c.hand) if r.caret else None
        self.view.select(self._selected_id(), redraw=False)
        if r.score == self.view.score:  # seul l'endroit où l'on écrit a changé
            self.view._draw_overlay()
            self._follow()
        else:
            self.view.score = r.score
        self._refresh_buttons()
        self._show_keys()

    def _selected_id(self):
        wanted = (self.composer.hand, self.composer.selected)
        return next((i for i, owner in self._rendering.owners.items() if owner == wanted), None)

    @staticmethod
    def _mark(button, on):
        button.bg = theme.ACCENT if on else theme.CARD
        button.fg = theme.ON_ACCENT if on else theme.INK
        button.border_color = (0, 0, 0, 0) if on else theme.BORDER

    @staticmethod
    def _enable(button, enabled):
        button.disabled = not enabled
        button.disabled_color = theme.INK
        button.opacity = 1 if enabled else 0.4

    def _refresh_buttons(self):
        c = self.composer
        for base, button in self.length_buttons.items():
            self._mark(button, base == c.base)
        self._mark(self.dot_button, c.dotted)
        self._mark(self.chord_button, c.chord)
        self._enable(self.dot_button, c.base > 1)
        self._enable(self.undo_button, c.can_undo)
        self._enable(self.play_button, not c.comp.empty)
        self.play_button.icon = "stop" if self._playing else "play"
        self.hands.value = c.hand

        buttons = []
        if c.chord:
            text, buttons = tr("Accord : touchez les notes à ajouter"), [self.end_button]
            self.end_button.text = tr("Fini")
        elif c.current:
            names = " ".join(self._name(n) for n in c.current.notes) or tr("Silence")
            text = tr("{names} : à remplacer", names=names)
            buttons = [self.before_button, self.end_button]
            self.end_button.text = tr("Fini")
        elif c.insert_at is not None:
            text, buttons = tr("Insertion au milieu"), [self.end_button]
            self.end_button.text = tr("Aller à la fin")
        elif any(c.comp.voices):
            text = tr("Touchez une note pour la corriger")
        else:
            text = tr("Choisissez une durée, puis touchez le clavier")
        self.end_button.width = dp(110) if len(self.end_button.text) > 4 else dp(56)
        self.info.text = text
        self.info_row.clear_widgets()
        for w in (self.info, *buttons):
            self.info_row.add_widget(w)

    @staticmethod
    def _name(note):
        octave, letter = divmod(note[0], 7)
        return f"{note_name(letter, note[1], app().naming)}{octave}"

    def _follow(self, *_):
        """Garde visible la ligne où l'on écrit."""
        if self.composer is None:
            return
        bounds = self.view.focus_bounds(self._selected_id())
        hidden = self.view.height - self.scroll.height
        if bounds is None or hidden <= 0:
            self.scroll.scroll_y = 1
            return
        bottom, top = bounds
        seen = hidden * self.scroll.scroll_y
        if bottom < seen or top > seen + self.scroll.height:
            # Ligne plus haute que l'écran (paysage) : on montre la portée de la main.
            low = self.composer.hand == LEFT or top - bottom <= self.scroll.height
            target = bottom if low else top - self.scroll.height
            self.scroll.scroll_y = max(0.0, min(1.0, target / hidden))

    # -------------------------------------------------------------- clavier
    def _show_keys(self):
        """Octave affichée, sans dépasser le dernier do du piano."""
        highest = composer.MAX_STEP - self.keyboard.white_count + 1
        first = min(self._first[self.composer.hand], highest)
        self.keyboard.first_step = self.overview.first_step = first
        self.overview.white_count = self.keyboard.white_count
        self._enable(self.lower, first > 7)
        self._enable(self.higher, first < highest)

    def _shift(self, steps):
        self._show_from(self.keyboard.first_step + steps)

    def _show_from(self, first):
        self._first[self.composer.hand] = int(max(7, min(49, first)))
        self._show_keys()
        self._load_sounds()

    def _reveal(self, hand, step):
        """Affiche l'octave d'une note si elle est hors du clavier."""
        first = self._first[hand]
        if not first <= step < first + self.keyboard.white_count:
            self._first[hand] = max(7, min(49, step - step % 7))

    def _on_key(self, _keyboard, step, black):
        if self.composer is None:
            return
        self._stop()
        self.keyboard.flash((step, black), theme.ACCENT)
        for midi in self.composer.press(int(step), bool(black)):
            app().play_note(midi)
        self._refresh()

    # -------------------------------------------------------------- actions
    def _change(self, operation, *args):
        self._stop()
        if getattr(self.composer, operation)(*args):
            self._refresh()
        else:  # seulement la durée de la prochaine note
            self._refresh_buttons()

    def _toggle_chord(self):
        self._stop()
        self.composer.chord = not self.composer.chord
        self._refresh_buttons()

    def _respell(self):
        self._change("respell")

    def _undo(self):
        self._change("undo")

    def _insert_before(self):
        self.composer.insert_before()
        self._refresh()

    def _to_end(self):
        if self.composer.chord:
            self.composer.chord = False
            self._refresh_buttons()
        else:
            self.composer.go_to_end()
            self._refresh()

    def _on_hand(self, _w, hand):
        if self.composer is not None and hand != self.composer.hand:
            self._stop()
            self.composer.go_to_end(hand)
            self._refresh()
            self._load_sounds()

    def _on_pick(self, view, note_id):
        self._stop()
        owner = self._rendering.owners.get(note_id)
        if owner is None:
            self.composer.go_to_end(view.staff_at(view.picked_y))
        else:
            self.composer.pick(*owner)
            notes = self.composer.current.notes
            for note in notes:
                app().play_note(composer.midi(note))
            if notes:
                self._reveal(owner[0], notes[0][0])
        self._refresh()
        self._load_sounds()

    # --------------------------------------------------------------- écoute
    def _toggle_play(self):
        if self._playing:
            self._stop()
            return
        self.composer.go_to_end()
        self._refresh()
        timeline = build_timeline(composer.render(self.composer.comp).score)
        request = self._playing = [timeline, None, 0]
        self._refresh_buttons()
        self._load_sounds(lambda: self._start(request))

    def _start(self, request):
        if self._playing is not request:
            return  # arrêtée ou relancée entre-temps
        request[1] = time.monotonic()
        self.view.caret = None
        self._play_event = Clock.schedule_interval(self._tick, 1 / 60)

    def _tick(self, _dt):
        timeline, started, index = self._playing
        now = time.monotonic() - started
        while index < len(timeline.events) and timeline.events[index].start <= now:
            app().play_note(timeline.events[index].midi)
            index += 1
        self._playing[2] = index
        if now >= timeline.duration:
            self._stop()
            return
        place = timeline.slice_at(now)
        self.view.set_playhead(place.measure, place.onset, timeline.sounding(now))
        bounds = self.view.cursor_bounds()
        hidden = self.view.height - self.scroll.height
        if bounds and hidden > 0:
            top = bounds[1] - self.view.y
            seen = hidden * self.scroll.scroll_y
            if bounds[0] - self.view.y < seen or top > seen + self.scroll.height:
                self.scroll.scroll_y = max(0.0, min(1.0, (top - self.scroll.height) / hidden))

    def _stop(self):
        if self._playing is None:
            return
        self._playing = None
        if self._play_event is not None:
            self._play_event.cancel()
            self._play_event = None
        r = self._rendering
        self.view.caret = (*r.caret, self.composer.hand) if r.caret else None
        self.view.set_playhead(None, None, ())
        self._refresh_buttons()
        self._follow()

    # -------------------------------------------------------- enregistrement
    def save(self):
        """Enregistre si quelque chose a changé. Lève ``OSError`` ou ``ScoreError``."""
        comp = self.composer.comp
        if comp.empty or comp == self._saved:
            return
        a = app()
        before = a.library.get(self.score_id) if self.score_id else None
        self.score_id = a.library.save_composition(comp, self.score_id)
        self._saved = deepcopy(comp)
        book = Notebook(a.storage)
        if before and book.piece(self.score_id):  # morceau déjà en cours d'apprentissage
            row = a.library.get(self.score_id)
            book.resize(self.score_id, before["measures"], row["measures"])
            book.set_hands(self.score_id, hand_measures(a.library.load(row)))

    def app_paused(self):
        self._stop()
        if self.composer is not None:
            try:
                self.save()
            except (OSError, ScoreError):
                pass  # signalé en quittant l'écran

    def ask_leave(self) -> bool:
        """« Terminer » et bouton retour."""
        self._stop()
        a = app()
        if self.composer is None:
            return False
        if self.composer.comp.empty and self.score_id is not None:
            confirm(tr("La partition est vide"), tr("Voulez-vous la supprimer ?"), [
                (tr("Continuer à écrire"), None, True, "write"),
                (tr("Supprimer la partition"), self._delete, False, "delete")])
            return True
        try:
            self.save()
        except (OSError, ScoreError) as exc:
            confirm(tr("Enregistrement impossible"), str(exc), [
                (tr("Continuer à écrire"), None, True, "write"),
                (tr("Quitter sans enregistrer"), self._quit, False, "leave")])
            return True
        if self.score_id is not None and a.history and a.history[-1] == "score":
            a.sm.get_screen("score").open(self.score_id)
        self.composer = None
        return False

    def _quit(self):
        self.composer = None
        app().go_back()

    def _delete(self):
        a = app()
        a.library.delete(self.score_id)
        a.history = [s for s in a.history if s != "score"]
        self._quit()
