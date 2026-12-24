"""Écran de jeu, piloté par le moteur ``Exercise``.

Lecture : on lit la note sur la portée et on répond au clavier.
Écriture : on lit le nom sous la portée et on touche la portée pour placer la
note. Un aperçu suit le doigt ; au relâchement, la note reste en attente le
temps du réglage ``write_delay`` (un anneau se vide autour d'elle) puis est
validée d'elle-même. Retoucher la portée suspend le délai pour l'ajuster
(glisser, ▲ ▼) ; toucher la note sans glisser la valide aussitôt, comme
« Valider ». Si la note en attente est juste, toucher la portée ailleurs la valide
et commence aussitôt la note suivante, sans attendre la fin du délai. Délai 0 : jugée dès le relâchement ; « manual » : seulement à la main.
"""
import threading
from datetime import datetime

from kivy.clock import Clock
from kivy.logger import Logger
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.widget import Widget

from ...core.exercise import (
    CORRECT, COUNT, CURRENT, MISSED, MODE_TITLES, PENDING, SCROLL, TASK_TITLES, TEMPO, TIMED, WRITE, WRONG,
    Exercise,
)
from ...core.notes import (
    NAMINGS, Note, NoteGenerator, adaptive_weights, note_at, position_range, staff_position,
)
from .. import theme
from ..keyboard import PianoKeyboard
from ..staff import NOTEHEAD_WIDTH, StaffItem, StaffView
from ..widgets import AppButton, DotRow, LevelBar, app, confirm
from .base import fmt_clock

SCROLL_HIT_OFFSET = 1.2  # ligne de lecture, en interlignes après la clé
# Écriture : marge de l'aperçu avant de changer de ligne/interligne, en fraction
# de demi-interligne (0,5 = aucune hystérésis).
WRITE_HYSTERESIS = 0.8
# Un toucher à plus de ce nombre de positions de la note en attente la déplace
# directement ; plus près, le glissement est relatif (le doigt ne cache pas la note).
WRITE_JUMP_STEPS = 3
# Un toucher sans glisser à moins de ce nombre de positions de la note en attente
# la valide aussitôt.
WRITE_TAP_STEPS = 1.0
# Délai de validation automatique (secondes) ; MANUAL : seulement à la main.
WRITE_DELAY_DEFAULT = 0.8
MANUAL = "manual"


def write_delay_setting(a):
    """Délai de validation en écriture (secondes, 0 = immédiat, ou ``MANUAL``)."""
    delay = a.settings_get("write_delay")
    if delay is None:  # ancien réglage : interrupteur « bouton Valider »
        return WRITE_DELAY_DEFAULT if a.settings_get("write_confirm", True) else 0
    return delay


class WriteSurface(Widget):
    """Capte le toucher sur la portée en mode écriture."""

    def __init__(self, screen, **kw):
        super().__init__(**kw)
        self.screen = screen

    def on_touch_down(self, touch):
        if not (self.screen.writing and self.collide_point(*touch.pos)):
            return False
        touch.grab(self)
        self.screen.write_down(*touch.pos)
        return True

    def on_touch_move(self, touch):
        if touch.grab_current is self:
            self.screen.write_move(touch.y)
            return True
        return False

    def on_touch_up(self, touch):
        if touch.grab_current is self:
            touch.ungrab(self)
            self.screen.write_up()
            return True
        return False


class ExerciseScreen(Screen):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.exercise = None
        self._event = None
        self.writing = False
        self._step_range = (0, 0)  # degrés extrêmes des notes de l'exercice
        self.confirm_write = False  # la note attend avant d'être jugée (délai ou manuel)
        self.write_delay = WRITE_DELAY_DEFAULT
        self._auto_left = None  # secondes avant la validation automatique
        self._tap = None  # y du toucher qui validera la note s'il ne glisse pas
        self._ghost = None  # (id de question, clef, position) : note en cours d'écriture
        self._drag = None  # glissement relatif : (y de départ, clef, position de départ)
        self._placed = {}  # id de question → (clef, position) de la note écrite
        root = BoxLayout(orientation="vertical", padding=(0, 0, 0, dp(8)))

        header = BoxLayout(size_hint_y=None, height=dp(60), padding=(dp(4), dp(4), dp(16), 0))
        quit_btn = AppButton(text="\u00D7", font_size="30sp", size_hint=(None, None), size=(dp(48), dp(48)),
                             bg=(0, 0, 0, 0), fg=theme.INK, pos_hint={"center_y": 0.5})
        quit_btn.bind(on_release=lambda *_: self.ask_pause())
        header.add_widget(quit_btn)
        titles = BoxLayout(orientation="vertical")
        self.main_label = Label(color=theme.INK, font_size="26sp", bold=True, halign="left", valign="bottom")
        self.main_label.bind(size=lambda w, s: setattr(w, "text_size", s))
        self.sub_label = Label(color=theme.MUTED, font_size="12sp", halign="left", valign="top")
        self.sub_label.bind(size=lambda w, s: setattr(w, "text_size", s))
        titles.add_widget(self.main_label)
        titles.add_widget(self.sub_label)
        header.add_widget(titles)
        self.side_label = Label(color=theme.INK, font_size="14sp", halign="right", valign="middle",
                                size_hint_x=0.9, markup=True)
        self.side_label.bind(size=lambda w, s: setattr(w, "text_size", s))
        header.add_widget(self.side_label)
        root.add_widget(header)

        bar_box = BoxLayout(size_hint_y=None, height=dp(14), padding=(dp(16), dp(4)))
        self.bar = LevelBar(height=dp(6))
        bar_box.add_widget(self.bar)
        root.add_widget(bar_box)
        self.lives = DotRow(height=dp(22), size_hint_x=None, width=dp(160))
        self.lives_box = BoxLayout(size_hint_y=None, height=dp(22), padding=(dp(16), 0))
        self.lives_box.add_widget(self.lives)
        root.add_widget(self.lives_box)

        area = FloatLayout()
        self.staff = StaffView(size_hint=(1, 1), pos_hint={"x": 0, "y": 0}, max_space=dp(20))
        self.staff.bind(size=lambda *_: self.render(force=True))
        area.add_widget(self.staff)
        area.add_widget(WriteSurface(self, size_hint=(1, 1), pos_hint={"x": 0, "y": 0}))
        self.overlay = Label(text="", color=theme.ACCENT, font_size="72sp", bold=True,
                             size_hint=(1, 1), pos_hint={"x": 0, "y": 0})
        area.add_widget(self.overlay)
        # Message (erreur, note manquée) par-dessus le bas de la zone de portée.
        self.feedback = Label(text="", color=theme.MUTED, font_size="15sp",
                              size_hint=(1, None), height=dp(28), pos_hint={"x": 0, "y": 0})
        area.add_widget(self.feedback)
        root.add_widget(area)
        self.kb_box = BoxLayout(size_hint_y=0.38, padding=(dp(8), 0))
        self.keyboard = PianoKeyboard()
        self.keyboard.bind(on_key=lambda _w, letter: self.on_answer(letter))
        self.kb_box.add_widget(self.keyboard)
        root.add_widget(self.kb_box)
        # Écriture : réglage fin et confirmation de la note en attente.
        self.write_bar = BoxLayout(size_hint_y=None, height=0, spacing=dp(10), padding=(dp(16), dp(6)))
        down = AppButton(text="\u25BC", font_size="22sp", size_hint_x=None, width=dp(72),
                         bg=theme.ACCENT_SOFT, fg=theme.ACCENT)
        down.bind(on_release=lambda *_: self.nudge(-1))
        self.validate_btn = AppButton(text="Valider", font_size="18sp", bold=True)
        self.validate_btn.bind(on_release=lambda *_: self.validate())
        up = AppButton(text="\u25B2", font_size="22sp", size_hint_x=None, width=dp(72),
                       bg=theme.ACCENT_SOFT, fg=theme.ACCENT)
        up.bind(on_release=lambda *_: self.nudge(1))
        for w in (down, self.validate_btn, up):
            self.write_bar.add_widget(w)
        root.add_widget(self.write_bar)
        self.add_widget(root)
        Window.bind(size=lambda *_: self._fit_keyboard())

    def _fit_keyboard(self):
        """Part de hauteur du clavier : plus grande en paysage, nulle en écriture."""
        if self.writing:
            self.kb_box.size_hint_y = 0.001
        else:
            self.kb_box.size_hint_y = 0.75 if Window.width > Window.height else 0.42

    # ------------------------------------------------------------- démarrage
    def start(self, config):
        a = app()
        self.writing = config.task == WRITE
        if self.writing:
            config.exact_octave = bool(a.settings_get("write_exact_octave", False))
        weights = None
        if config.adaptive:
            weights = adaptive_weights(
                (c, s, n, acc) for c, s, n, acc, _ in a.storage.note_stats(task=config.task))
        gen = NoteGenerator(config.clefs, config.octaves, weights=weights)
        self.exercise = Exercise(config, gen)
        self.config = config
        self.started_at = datetime.now()
        self._signature = None
        self._last_beat = None
        self._ghost = None
        self._drag = None
        self._placed = {}
        self.write_delay = write_delay_setting(a)
        self.confirm_write = self.writing and self.write_delay != 0
        self._cancel_auto()
        self._tap = None
        self.write_bar.height = dp(64) if self.confirm_write else 0
        self.write_bar.opacity = 1 if self.confirm_write else 0
        self.write_bar.disabled = not self.confirm_write
        self._update_validate()
        # En écriture, le clavier laisse toute la place à la portée.
        self._fit_keyboard()
        # Message : en bas de la portée en lecture, en haut en écriture (les noms
        # des notes à écrire occupent le bas).
        self.feedback.pos_hint = {"x": 0, "top": 1} if self.writing else {"x": 0, "y": 0}
        self.lives_box.height = dp(22) if config.mode == TEMPO else 0
        self.lives_box.opacity = 1 if config.mode == TEMPO else 0
        self.kb_box.opacity = 0 if self.writing else 1
        self.kb_box.disabled = self.writing

        self._step_range = (min(n.step for _, n in gen.pool), max(n.step for _, n in gen.pool))
        threading.Thread(target=a.prepare_sounds, args=([n.midi for _, n in gen.pool],),
                         daemon=True).start()

        self.staff.mode = "grand" if len(config.clefs) == 2 else config.clefs[0]
        self.staff.pos_range = list(position_range(config.octaves))
        if self.writing:
            # On peut écrire (et se tromper) hors de la portée : au moins 2 lignes
            # supplémentaires de chaque côté, plus si l'étendue choisie l'exige.
            self.staff.pos_range = list(position_range(max(2, config.octaves)))
        self.staff.final_barline = config.mode != SCROLL
        # Interligne le plus grand possible pour la page (≈ 2,4 interlignes par note).
        self.staff.min_width_spaces = 16 if config.mode == SCROLL else max(10, config.page_size * 2.4)
        if self.writing:  # viser au doigt : portée aussi grande que possible
            self.staff.min_width_spaces = max(9, config.page_size * 2.0)
        self.staff.max_space = dp(28) if self.writing else dp(20)
        self.staff.clip_left = config.mode == SCROLL
        self.staff.hit_line = None
        self.staff.highlight = None
        self.staff.show_labels = True
        self.staff.items = []
        self.keyboard.labels = list(NAMINGS[a.naming])
        self.keyboard.show_labels = a.settings_get("key_labels", True)
        self.keyboard.enabled = False
        self.feedback.text = ""
        self.sub_label.text = f"{TASK_TITLES[config.task]} · {MODE_TITLES[config.mode]}"
        self.lives.dots = []
        self.bar.color = theme.ACCENT
        self._update_header()
        self._countdown(3)

    def _countdown(self, n):
        if self.exercise is None:
            return  # abandonné pendant le décompte
        if n == 0:
            self.overlay.text = ""
            self.keyboard.enabled = True
            self.exercise.start()
            self._event = Clock.schedule_interval(self.tick, 1 / 60)
            self.render(force=True)
            return
        self.overlay.text = str(n)
        Clock.schedule_once(lambda *_: self._countdown(n - 1), 0.7)

    def on_leave(self, *_):
        self._stop_clock()

    def _stop_clock(self):
        if self._event is not None:
            self._event.cancel()
            self._event = None

    # ----------------------------------------------------------------- jeu
    def on_answer(self, letter):
        ex = self.exercise
        if ex is None or ex.finished:
            return
        ev = ex.answer(letter)
        Logger.info(f"Clavier: réponse {letter} → {ev.kind if ev else 'ignorée'} "
                    f"(courante={ex.current.note.letter if ex.current else None}, pause={ex.paused})")
        if ev is None:
            return
        a = app()
        naming = a.naming
        if ev.kind == "correct":
            self.keyboard.flash(letter, theme.GOOD)
            a.play_note(ev.question.note.midi)
            self.feedback.text = ""
        else:
            self.keyboard.flash(letter, theme.BAD)
            # Comme sur un vrai piano : on entend la touche appuyée ; l'erreur se voit en rouge.
            a.play_note(self._pressed_note(letter, ev.question.note).midi)
            given = NAMINGS[naming][letter]
            if self.config.mode == TEMPO:
                self._say(f"C'était un {ev.question.note.name(naming)}, pas un {given}", theme.BAD)
            else:
                self._say(f"Ce n'est pas un {given}", theme.BAD)
        self.render()
        self._check_end()

    def _pressed_note(self, letter, target):
        """Note de la touche appuyée, à la hauteur la plus proche de la note
        attendue, sans sortir de l'étendue de l'exercice (sons préchargés)."""
        low, high = self._step_range
        candidates = [s for s in range(low, high + 1) if s % 7 == letter]
        best = min(candidates, key=lambda s: abs(s - target.step), default=None)
        return Note(best if best is not None else target.octave * 7 + letter)

    # ------------------------------------------------------------ écriture
    def _can_write(self):
        ex = self.exercise
        return ex is not None and ex.current is not None and not ex.finished and not ex.paused

    def _current_ghost(self):
        """(clef, position) de la note en attente pour la question courante."""
        ex = self.exercise
        g = self._ghost
        if g is None or ex is None or ex.current is None or g[0] != ex.current.id:
            return None
        return g[1], g[2]

    def _set_ghost(self, clef, pos):
        low, high = self.staff.pos_range
        pos = max(low, min(high, pos))
        self._ghost = (self.exercise.current.id, clef, pos)
        self._update_validate()
        self.render(force=True)

    def _update_validate(self):
        self.validate_btn.disabled = self._current_ghost() is None
        self.validate_btn.opacity = 0.4 if self.validate_btn.disabled else 1

    def _step_px(self):
        self.staff.compute_layout()
        return self.staff.space / 2

    def _start_auto(self):
        """(Re)lance le délai de validation de la note en attente."""
        if self.writing and self.write_delay not in (0, MANUAL) and self._current_ghost() is not None:
            self._auto_left = float(self.write_delay)
            self._update_ring()
        else:
            self._cancel_auto()

    def _cancel_auto(self):
        self._auto_left = None
        self.staff.ring = None

    def _update_ring(self):
        ex = self.exercise
        ghost = self._current_ghost()
        if self._auto_left is None or ghost is None:
            self.staff.ring = None
            return
        i = next((i for i, q in enumerate(ex.page) if q is ex.current), None)
        if i is None:
            self.staff.ring = None
            return
        x = self.staff.slot_x(i, self.config.page_size)
        self.staff.ring = (ghost[0], ghost[1], x, self._auto_left / float(self.write_delay))

    def _on_ghost(self, x, y):
        """Le toucher vise-t-il la note en attente (sa colonne, près de sa hauteur) ?"""
        ex, st = self.exercise, self.staff
        clef, pos = self._current_ghost()
        n = self.config.page_size
        i = next(i for i, q in enumerate(ex.page) if q is ex.current)
        center = st.x_px(st.slot_x(i, n) + NOTEHEAD_WIDTH / 2)
        half_column = (st.slot_x(1, n) - st.slot_x(0, n)) / 2 * st.space
        ghost_y = st.staff_bottom[clef] + pos * self._step_px()
        return abs(x - center) <= half_column and abs(y - ghost_y) <= WRITE_JUMP_STEPS * self._step_px()

    def _writes_next(self, x, y):
        """Pendant le délai, toucher ailleurs qu'une note juste passe à la suivante.
        Une note fausse reste ajustable jusqu'au bout du délai."""
        ghost = self._current_ghost()
        return (self._auto_left is not None and ghost is not None
                and self.exercise.accepts(note_at(*ghost)) and not self._on_ghost(x, y))

    def write_down(self, x, y):
        self._tap = None
        if not self._can_write():
            return
        if self._writes_next(x, y):
            self.validate()
            if not self._can_write():  # exercice fini, ou attente de la pulsation
                return
        self._cancel_auto()  # le doigt est sur la portée : on ajuste, on ne valide pas
        ghost = self._current_ghost()
        if ghost is not None and self.confirm_write:
            clef, pos = ghost
            ghost_y = self.staff.staff_bottom[clef] + pos * self._step_px()
            if abs(y - ghost_y) <= WRITE_JUMP_STEPS * self._step_px():
                # Près de la note : on la fait glisser sans la cacher sous le doigt.
                self._drag = (y, clef, pos)
                if abs(y - ghost_y) <= WRITE_TAP_STEPS * self._step_px():
                    self._tap = y  # sur la note : un simple toucher la valide
                return
        self._drag = None
        self._set_ghost(*self.staff.position_at(y))

    def write_move(self, y):
        if not self._can_write():
            return
        if self._tap is not None and abs(y - self._tap) > 0.5 * self._step_px():
            self._tap = None  # le doigt glisse : ce n'est plus un toucher
        if self._drag is not None:
            y0, clef, pos0 = self._drag
            self._set_ghost(clef, pos0 + int(round((y - y0) / self._step_px())))
            return
        ghost = self._current_ghost()
        if ghost is not None:
            # Hystérésis : on ne change de position qu'une fois franchement
            # entré dans la suivante (évite les sauts à la frontière).
            clef, pos = ghost
            ghost_y = self.staff.staff_bottom[clef] + pos * self._step_px()
            if abs(y - ghost_y) < WRITE_HYSTERESIS * self._step_px():
                return
        self._set_ghost(*self.staff.position_at(y))

    def write_up(self):
        self._drag = None
        tap, self._tap = self._tap, None
        if not self._can_write():
            return
        if not self.confirm_write or tap is not None:
            self.validate()
        else:
            self._start_auto()

    def nudge(self, delta):
        ghost = self._current_ghost()
        if ghost is None or not self._can_write():
            return
        self._set_ghost(ghost[0], ghost[1] + delta)
        self._start_auto()

    def validate(self):
        ghost = self._current_ghost()
        self._cancel_auto()
        self._ghost = None
        self._update_validate()
        if ghost is None or not self._can_write():
            self.render(force=True)
            return
        self.place(*ghost)

    def place(self, clef, pos):
        ex = self.exercise
        q = ex.current
        note = note_at(clef, pos)
        ev = ex.answer_note(note)
        if ev is None:
            return
        self._placed[q.id] = (clef, pos)
        a = app()
        naming = a.naming
        if ev.kind == "correct":
            a.play_note(note.midi)
            self.feedback.text = ""
        else:
            a.play_error()
            written = note.label(naming) if self.config.exact_octave else note.name(naming)
            if self.config.mode == TEMPO:
                self._say(f"Vous avez écrit un {written} : il fallait un {self._target(q)}", theme.BAD)
            else:
                self._say(f"Ceci est un {written}, pas un {self._target(q)}", theme.BAD)
        self.render(force=True)
        self._check_end()

    def _target(self, q):
        naming = app().naming
        return q.note.label(naming) if self.config.exact_octave else q.note.name(naming)

    def _say(self, text, color=theme.MUTED):
        self.feedback.text = text
        self.feedback.color = color

    def tick(self, dt):
        ex = self.exercise
        if ex is None or ex.paused:
            return
        for ev in ex.update():
            app().play_error()
            name = ev.question.note.name(app().naming)
            self._say(("Trop tard" if ev.kind == "timeout" else "Note manquée") + f" : c'était un {name}",
                      theme.BAD)
        if self.config.mode == TEMPO and not ex.finished:
            self._metronome()
        if self.confirm_write:
            self._update_validate()  # la question a pu changer (temps écoulé)
        if self._auto_left is not None:
            if self._current_ghost() is None or not self._can_write():
                self._cancel_auto()
            else:
                self._auto_left -= dt
                if self._auto_left <= 0:
                    self.validate()
                else:
                    self._update_ring()
        self._update_header()
        self.render()
        self._check_end()

    def _metronome(self):
        ex = self.exercise
        beat = 60.0 / ex.bpm
        j = int((ex.t() - ex.slot_start) / beat)
        key = (round(ex.slot_start, 4), j)
        if key != self._last_beat and j < self.config.beats_per_note:
            self._last_beat = key
            app().play_click(accent=(j == 0))

    def _check_end(self):
        ex = self.exercise
        if ex is not None and ex.finished:
            self._stop_clock()
            self.keyboard.enabled = False
            summary = ex.summary()
            self.exercise = None
            Clock.schedule_once(lambda *_: app().finish_exercise(summary, self.started_at), 0.6)

    # ---------------------------------------------------------------- vue
    def _update_header(self):
        ex = self.exercise
        if ex is None:
            return
        cfg = self.config
        found, errors = ex.found_count, ex.error_count
        if cfg.mode in (TIMED, SCROLL):
            remaining = ex.remaining_time()
            self.main_label.text = fmt_clock(remaining)
            self.bar.value = remaining / cfg.duration_s
            self.side_label.text = self._score_text(found, errors)
        elif cfg.mode == COUNT:
            self.main_label.text = f"{found} / {cfg.note_count}"
            self.bar.value = found / cfg.note_count
            self.side_label.text = f"{fmt_clock(ex.t())}\n{errors} erreur{'s' if errors > 1 else ''}"
        else:
            self.main_label.text = f"{found} note{'s' if found > 1 else ''}"
            left = ex.note_time_left()
            self.bar.value = left if left is not None else 0
            self.bar.color = theme.BAD if (left or 0) < 0.3 else theme.ACCENT
            self.side_label.text = f"{ex.bpm} bpm\n{cfg.beats_per_note} temps / note"
            self.lives.dots = [
                ((theme.BAD if i < ex.lives else theme.PAPER), theme.BAD, "")
                for i in range(cfg.max_errors)
            ]

    @staticmethod
    def _score_text(found, errors):
        good = "[color=2E8B57]" + str(found) + " juste" + ("s" if found > 1 else "") + "[/color]"
        bad = "[color=C8463C]" + str(errors) + " erreur" + ("s" if errors > 1 else "") + "[/color]"
        return f"{good}\n{bad}"

    def _item(self, q, x, alpha=1.0):
        naming = app().naming
        color, label, label_color = theme.INK, None, theme.MUTED
        if q.status == CURRENT:
            color = theme.BAD if q.errors else theme.ACCENT
        elif q.status == CORRECT:
            color = label_color = theme.GOOD
            label = q.note.name(naming)
        elif q.status in (WRONG, MISSED):
            color = label_color = theme.BAD
            label = q.note.name(naming)
        return StaffItem(q.clef, staff_position(q.note, q.clef), x, color=color,
                         label=label, label_color=label_color, alpha=alpha)

    def render(self, force=False):
        ex = self.exercise
        if ex is None:
            return
        if self.config.mode == SCROLL:
            self._render_scroll()
            return
        if self.writing:
            self._render_write(force)
            return
        sig = tuple((q.id, q.status, q.errors) for q in ex.page)
        if sig == self._signature and not force:
            return
        self._signature = sig
        n = self.config.page_size
        self.staff.items = [self._item(q, self.staff.slot_x(i, n)) for i, q in enumerate(ex.page)]

    def _render_write(self, force):
        ex = self.exercise
        ghost = self._current_ghost()
        sig = (tuple((q.id, q.status, q.errors) for q in ex.page), ghost)
        if sig == self._signature and not force:
            return
        self._signature = sig
        st = self.staff
        n = self.config.page_size
        items = []
        st.highlight = None
        for i, q in enumerate(ex.page):
            x = st.slot_x(i, n)
            name = self._target(q)
            placed = self._placed.get(q.id)
            answer_pos = (q.clef, staff_position(q.note, q.clef))
            if q.status == PENDING:
                items.append(StaffItem(q.clef, 0, x, label=name, label_color=theme.FAINT, show_head=False))
            elif q.status == CURRENT:
                st.highlight = x
                if placed:  # dernière tentative, fausse
                    items.append(StaffItem(placed[0], placed[1], x, color=theme.BAD, alpha=0.85))
                if ghost:
                    items.append(StaffItem(ghost[0], ghost[1], x, color=theme.ACCENT, alpha=0.75))
                items.append(StaffItem(q.clef, 0, x, label=name, label_color=theme.ACCENT, show_head=False))
            elif q.status == CORRECT:
                clef, pos = placed or answer_pos
                items.append(StaffItem(clef, pos, x, color=theme.GOOD, label=name, label_color=theme.GOOD))
            else:  # WRONG ou MISSED (contre-la-montre) : on montre la bonne place
                if placed:
                    items.append(StaffItem(placed[0], placed[1], x, color=theme.BAD))
                items.append(StaffItem(*answer_pos, x, color=theme.GOOD, alpha=0.45,
                                       label=name, label_color=theme.BAD))
        st.items = items

    def _render_scroll(self):
        ex = self.exercise
        st = self.staff
        hit = st.content_left + SCROLL_HIT_OFFSET
        travel = st.content_width - SCROLL_HIT_OFFSET - 1
        st.hit_line = hit
        items = []
        for q in ex.questions[-14:]:
            x = hit + (1 - ex.scroll_progress(q)) * travel
            if x > st.content_left + st.content_width + 1:
                continue
            items.append(self._item(q, x))
        st.items = items

    # -------------------------------------------------------------- pause
    def ask_pause(self):
        ex = self.exercise
        if ex is None:
            app().go_back()
            return
        if ex.paused:
            return
        if ex._start is None:  # pendant le décompte
            self._abandon()
            return
        ex.pause()
        confirm("Pause", "L'exercice est en pause.", [
            ("Reprendre", self._resume, True),
            ("Terminer et enregistrer", self._end_now, False),
            ("Abandonner sans enregistrer", self._abandon, False),
        ])

    def _resume(self):
        if self.exercise is not None:
            self.exercise.resume()

    def _end_now(self):
        ex = self.exercise
        if ex is not None:
            ex.resume()
            ex.quit()
            self._check_end()

    def _abandon(self):
        self._stop_clock()
        self.exercise = None
        app().go("home", history=False)
