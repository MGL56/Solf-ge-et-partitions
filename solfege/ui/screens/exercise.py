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
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.widget import Widget

from ...core.exercise import (
    CORRECT, COUNT, CURRENT, MISSED, MODE_TITLES, PENDING, SCROLL, SCROLL_MAX_NPM,
    SCROLL_MIN_NPM, SCROLL_NPM_STEP, TASK_TITLES, TEMPO, TIMED, WRITE, WRONG,
    READ, CHORDS, CONTENT_TITLES, EAR, REFERENCE_MIDI, INTERVAL_NAMES, INTERVAL_SHORT, INTERVALS, NOTES, Exercise, spell,
)
from ...core import course
from ...core.i18n import labelled, lower_first, tr, trn, upper_first
from ...core.notes import (
    Note, NoteGenerator, letter_names, note_at, position_range, staff_position,
)
from ...core.keys import displayed_accidentals
from ...core.mastery import focus_weights, mastery_weights, note_mastery
from ...core.score_drill import extract, generator_for
from ...platform.note_input import MIC, SCREEN, midi_to_key
from ...core.path import answers_task, landmark_hint, level_notes, practice_weights, track_for
from .. import theme
from ..keyboard import PianoKeyboard
from ..staff import NOTEHEAD_WIDTH, StaffItem, StaffView
from ..widgets import AppButton, DotRow, LevelBar, RotateButton, Stepper, app, confirm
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

        header = BoxLayout(size_hint_y=None, height=dp(60), padding=(dp(4), dp(4), dp(8), 0))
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
        header.add_widget(RotateButton())
        root.add_widget(header)
        self.header = header
        # Défilement : tempo réglable en jouant (voir ``_place_tempo``).
        self.tempo = Stepper(minimum=SCROLL_MIN_NPM, maximum=SCROLL_MAX_NPM, step=SCROLL_NPM_STEP, value=30,
                             size_hint_x=None, width=dp(232), height=dp(44), pos_hint={"center_x": 0.5, "center_y": 0.5},
                             fmt=lambda v: tr("{n} notes / min", n=int(v)))
        self.tempo.bind(value=self._on_tempo)
        self.tempo_row = AnchorLayout(size_hint_y=None, height=dp(48))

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
        self.feedback = Label(text="", color=theme.MUTED, font_size="15sp", halign="center",
                              valign="middle", size_hint=(1, None), height=dp(28),
                              pos_hint={"x": 0, "y": 0})
        self.feedback.bind(size=lambda w, s: setattr(w, "text_size", s))
        area.add_widget(self.feedback)
        # Oreille : réécouter la note à trouver.
        self.replay_btn = AppButton(text=tr("Réécouter"), font_size="15sp", bold=True,
                                    size_hint=(None, None), size=(dp(128), dp(42)),
                                    pos_hint={"right": 0.97, "top": 0.97},
                                    bg=theme.ACCENT_SOFT, fg=theme.ACCENT)
        self.replay_btn.bind(on_release=lambda *_: self._play_question(force=True))
        area.add_widget(self.replay_btn)
        root.add_widget(area)
        self.kb_box = BoxLayout(size_hint_y=0.38, padding=(dp(8), 0))
        self.keyboard = PianoKeyboard()
        self.keyboard.bind(on_key=lambda _w, step, alter: self.on_answer(step, alter))
        self.kb_box.add_widget(self.keyboard)
        root.add_widget(self.kb_box)
        # Intervalles : on répond par le nom de l'intervalle, sans clavier.
        self.interval_bar = GridLayout(cols=4, spacing=dp(8), padding=(0, dp(10)))
        self.interval_buttons = {}
        for size in range(2, 9):
            b = AppButton(text=INTERVAL_SHORT[size], font_size="20sp", bold=True,
                          bg=theme.ACCENT_SOFT, fg=theme.ACCENT)
            b.bind(on_release=lambda _b, size=size: self.on_interval(size))
            self.interval_bar.add_widget(b)
            self.interval_buttons[size] = b
        # Écriture : réglage fin et confirmation de la note en attente.
        self.write_bar = BoxLayout(size_hint_y=None, height=dp(64), spacing=dp(10), padding=(dp(16), dp(6)))
        down = AppButton(text="\u25BC", font_size="22sp", size_hint_x=None, width=dp(72),
                         bg=theme.ACCENT_SOFT, fg=theme.ACCENT)
        down.bind(on_release=lambda *_: self.nudge(-1))
        self.validate_btn = AppButton(text=tr("Valider"), font_size="18sp", bold=True)
        self.validate_btn.bind(on_release=lambda *_: self.validate())
        up = AppButton(text="\u25B2", font_size="22sp", size_hint_x=None, width=dp(72),
                       bg=theme.ACCENT_SOFT, fg=theme.ACCENT)
        up.bind(on_release=lambda *_: self.nudge(1))
        for w in (down, self.validate_btn, up):
            self.write_bar.add_widget(w)
        # Ajoutée seulement quand elle sert (voir ``_show_write_bar``).
        self.root_box = root
        self.add_widget(root)
        Window.bind(size=self._fit_keyboard)

    def _fit_keyboard(self, *_):
        """Part de hauteur du clavier : plus grande en paysage, nulle en écriture."""
        if self.writing:
            self.kb_box.size_hint_y = 0.001
        else:
            self.kb_box.size_hint_y = 0.75 if Window.width > Window.height else 0.42

        self._place_tempo()

    def _place_tempo(self):
        """Réglage du tempo (défilement seulement) : dans l'en-tête en paysage, où la hauteur
        manque ; sinon sur sa propre ligne, sous la barre de temps."""
        for box, child in ((self.tempo.parent, self.tempo), (self.tempo_row.parent, self.tempo_row)):
            if box is not None:
                box.remove_widget(child)
        if self.exercise is None or self.config.mode != SCROLL:
            return
        if Window.width > Window.height:
            self.header.add_widget(self.tempo, index=2)  # avant le score et la rotation
        else:
            self.tempo_row.add_widget(self.tempo)
            self.root_box.add_widget(self.tempo_row, index=self.root_box.children.index(self.lives_box))

    def _on_tempo(self, _w, value):
        ex = self.exercise
        if ex is None or int(value) == self.config.scroll_npm:
            return
        ex.set_scroll_npm(int(value))
        if not self.config.goal:  # le parcours retient son tempo avec la séance
            storage = app().storage
            storage.set("config_scroll", {**(storage.get("config_scroll") or {}),
                                          "scroll_npm": self.config.scroll_npm})

    def _show_write_bar(self, visible):
        """Retire la barre de l'écran au lieu de la réduire à une hauteur nulle : ses boutons
        gardaient leur taille et, invisibles, avalaient les appuis sur le bas du clavier."""
        shown = self.write_bar.parent is not None
        if visible and not shown:
            self.root_box.add_widget(self.write_bar)
        elif not visible and shown:
            self.root_box.remove_widget(self.write_bar)

    # ------------------------------------------------------------- démarrage
    def start(self, config):
        a = app()
        self.writing = config.task == WRITE
        if config.task == WRITE:  # altérations, intervalles et accords : en lecture seulement
            config.key, config.accidentals = 0, 0.0
            config.content, config.melodic = NOTES, False
        if config.content in (INTERVALS, CHORDS):  # armure seulement, sans altération accidentelle
            config.accidentals, config.melodic = 0.0, False
        key = "write_exact_octave" if config.task == WRITE else "read_exact_octave"
        config.exact_octave = bool(a.settings_get(key, False))
        weights, pool = None, None
        if config.path:
            track = track_for(config.path, config.octaves)
            mastery = note_mastery(a.storage.answer_rows(task=answers_task(config.to_dict())))
            weights = practice_weights(track, config.level, mastery)
            pool = level_notes(track, config.level)
        elif config.focus:
            weights = focus_weights(config.focus, config.octaves)
            pool = list(weights)
        elif config.adaptive:
            weights = mastery_weights(a.storage.answer_rows(task=answers_task(config.to_dict())))
        if config.score_id:  # notes de la partition (armure et étendue du morceau)
            drill = extract(a.library.load(a.library.get(config.score_id)))
            config.clefs = drill.clefs or config.clefs
            config.octaves, config.key, config.task = drill.octaves, drill.key, READ
            config.content, config.accidentals, config.melodic = NOTES, 0.0, False
            gen = generator_for(drill, config.score_order)
            used = {c for c, _ in gen.pool}  # une main dans l'ordre : sa portée seulement
            config.clefs = tuple(c for c in config.clefs if c in used) or config.clefs
        else:
            gen = NoteGenerator(config.clefs, config.octaves, weights=weights, pool=pool,
                                melodic=config.melodic)
        self.exercise = Exercise(config, gen)
        self.config = config
        self.tempo.value = config.scroll_npm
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
        self._show_write_bar(self.confirm_write)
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
        chromatic = self.exercise.uses_alterations and not self.writing
        midis = [n.midi + d for _, n in gen.pool for d in ((-1, 0, 1) if chromatic else (0,))]
        if config.content == EAR and config.reference:
            midis.append(REFERENCE_MIDI)
        threading.Thread(target=a.prepare_sounds, args=(midis,),
                         daemon=True).start()

        self.staff.mode = "grand" if len(config.clefs) == 2 else config.clefs[0]
        self.staff.pos_range = list(position_range(config.octaves))
        if self.writing:
            # On peut écrire (et se tromper) hors de la portée : au moins 2 lignes
            # supplémentaires de chaque côté, plus si l'étendue choisie l'exige.
            self.staff.pos_range = list(position_range(max(2, config.octaves)))
        self.staff.final_barline = config.mode != SCROLL
        self.staff.key_fifths = config.key if not self.writing else 0
        ear = config.content == EAR
        self.replay_btn.opacity = 1 if ear else 0
        self.replay_btn.disabled = not ear
        self._heard = None  # oreille : dernière question jouée
        self.staff.accidental_room = bool(config.accidentals) and not self.writing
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
        self.keyboard.labels = list(letter_names(a.naming))
        self.keyboard.chromatic = chromatic  # touches noires actives (dièses et bémols)
        # Intervalles : boutons à la place du clavier.
        answer_widget = self.interval_bar if config.content == INTERVALS else self.keyboard
        if answer_widget.parent is not self.kb_box:
            self.kb_box.clear_widgets()
            self.kb_box.add_widget(answer_widget)
        for b in self.interval_buttons.values():
            b.disabled = False
        if config.exact_octave and not self.writing:  # le clavier couvre toute l'étendue
            low, high = self._step_range
            if chromatic:  # une touche de plus de chaque côté : mi♭ le plus grave, sol♯ le plus aigu
                low, high = low - 1, high + 1
            self.keyboard.set_range(low, high)
        else:
            self.keyboard.set_range(28, 34)  # une octave Do–Si : seule la lettre compte
        self.keyboard.show_labels = a.settings_get("key_labels", True)
        self.keyboard.enabled = False
        self.feedback.text = ""
        # Parcours : l'erreur est suivie d'un indice sur une 2e ligne.
        self.feedback.height = dp(48) if config.path or config.content == INTERVALS else dp(28)
        self.sub_label.text = f"{TASK_TITLES[config.task]} · {MODE_TITLES[config.mode]}"
        if config.score_id:
            row = a.library.get(config.score_id) or {}
            how = {0: tr("au hasard"), 1: tr("main droite"), 2: tr("main gauche")}[config.score_order]
            self.sub_label.text = f"{row.get('title', tr('Partition'))} · {how}"
        elif config.content != NOTES or config.melodic:
            what = CONTENT_TITLES[config.content] if config.content != NOTES else tr("Groupes de notes")
            self.sub_label.text = f"{what} · {MODE_TITLES[config.mode]}"
        if config.path:
            track = track_for(config.path, config.octaves)
            prefix = tr("Écriture") + " · " if self.writing else ""
            self.sub_label.text = prefix + tr("Parcours {name} · étape {level}", name=lower_first(track.title), level=config.level + 1)
        self.sub_label.text = course.label(config.goal) or self.sub_label.text
        self.lives.dots = []
        self.bar.color = theme.ACCENT
        self._update_header()
        # Répondre sur un vrai instrument (en lecture ; pas de micro pour l'oreille, il
        # entendrait la note jouée par l'appli).
        source = a.settings_get("input", SCREEN)
        if self.writing:
            source = SCREEN
        elif source == MIC and config.content == EAR:
            source = SCREEN
            self._say(tr("Pas de micro à l'oreille : répondez à l'écran."))
        self._wanted = None  # accord ou intervalle guetté au micro
        Window.allow_screensaver = source == SCREEN  # mains sur le piano, pas sur l'écran
        a.note_input.start(source, on_status=self._input_status)
        self._listen_for_chord()
        self._countdown(3)

    def _countdown(self, n):
        if self.exercise is None:
            return  # abandonné pendant le décompte
        if n == 0:
            app().note_input.poll()  # notes jouées pendant le décompte : ignorées
            self.overlay.text = ""
            self.keyboard.enabled = True
            self.exercise.start()
            self._event = Clock.schedule_interval(self.tick, 1 / 60)
            self.render(force=True)
            return
        self.overlay.text = str(n)
        Clock.schedule_once(lambda *_: self._countdown(n - 1), 0.7)

    def _input_status(self, message):
        if app().note_input.source == MIC and self.config.content in (INTERVALS, CHORDS):
            message = tr("Micro : jouez les notes ensemble ou une par une.")
        self._say(message)

    def _listen_for_chord(self):
        """Micro : plusieurs notes ensemble ne se reconnaissent que si on sait lesquelles
        guetter ; on lui donne celles de la question."""
        inp, ex = app().note_input, self.exercise
        if inp.source != MIC or ex is None or self.config.content not in (INTERVALS, CHORDS):
            return
        wanted = [n.midi for n in ex.current.notes] if ex.current else []
        if wanted != self._wanted:
            self._wanted = wanted
            inp.listen_for(wanted)

    def on_leave(self, *_):
        Window.allow_screensaver = True
        self._stop_clock()
        app().note_input.stop()

    def _stop_clock(self):
        if self._event is not None:
            self._event.cancel()
            self._event = None

    # ----------------------------------------------------------------- jeu
    def on_answer(self, step, alter=0, external=False):
        """Touche appuyée : ``(step, 0)`` blanche, ``(step, 1)`` noire (dièse de ``step``).

        ``external`` : note jouée sur un vrai instrument (il sonne déjà : l'appli se tait)."""
        ex = self.exercise
        if ex is None or ex.finished:
            return
        exact = self.config.exact_octave
        target = ex.current.note if ex.current else None
        ev = ex.answer_key(step, alter)
        Logger.info(f"Clavier: réponse {step}/{alter} → {ev.kind if ev else 'ignorée'} "
                    f"(courante={target}, pause={ex.paused})")
        if ev is None:
            return
        a = app()
        naming = a.naming
        target = ev.question.note
        interval = ev.question.interval
        if ev.kind == "repeat":
            return
        key = (step, alter)
        if external and not self.keyboard.multi_octave:  # clavier d'une octave à l'écran
            key = (self.keyboard.first_step + step % 7, alter)
        if ev.kind == "partial":  # accord : une note de plus, il en reste à trouver
            self.keyboard.flash(key, theme.GOOD)
            self._sound(external, Note(step, alter).midi)
            self.feedback.text = ""
            self.render(force=True)
            return
        if ev.kind == "correct":
            self.keyboard.flash(key, theme.GOOD)
            if ev.question.others:
                for n in ev.question.notes:
                    self._sound(external, n.midi)
            else:
                self._sound(external, target.midi)
            self.feedback.text = ""
            if interval:  # joué au piano : on dit lequel c'était
                self._say(labelled(upper_first(INTERVAL_NAMES[interval]),
                                   "-".join(n.name(naming) for n in ev.question.notes)), theme.GOOD)
        else:
            self.keyboard.flash(key, theme.BAD)
            # Comme sur un vrai piano : on entend la touche appuyée ; l'erreur se voit en rouge.
            pressed = spell(Note(step, alter), target)
            if not exact:
                pressed = self._pressed_note(pressed, target)
            self._sound(external, pressed.midi)
            given = pressed.label(naming) if exact else pressed.name(naming)
            expected = target.label(naming) if exact else target.name(naming)
            detail = ""
            if pressed.letter == target.letter:
                detail = " " + (tr("(bonne note, mauvaise octave)") if pressed.alter == target.alter
                          else tr("(attention à l'altération)"))
            if ev.question.others:  # accord
                expected = "-".join(n.name(naming) for n in ev.question.notes)
                self._say((tr("{note} n'est pas dans l'intervalle", note=given) if interval
                           else tr("{note} n'est pas dans l'accord", note=given)) + (
                    f" ({expected})" if self.config.mode == TEMPO else ""), theme.BAD)
            elif self.config.mode == TEMPO:
                self._say(tr("C'était un {expected}, pas un {given}", expected=expected,
                             given=given) + detail, theme.BAD)
            else:
                self._say(tr("Ce n'est pas un {note}", note=given) + detail + self._hint(ev.question, pressed),
                          theme.BAD)
        self.render()
        self._check_end()

    def _sound(self, external, midi):
        # Au micro, l'appli se tait toujours : il prendrait sa note pour une réponse.
        if not external and app().note_input.source != MIC:
            app().play_note(midi)

    def on_interval(self, size):
        ex = self.exercise
        if ex is None or ex.finished:
            return
        ev = ex.answer_interval(size)
        if ev is None:
            return
        a = app()
        q = ev.question
        if ev.kind == "correct":
            for n in q.notes:
                self._sound(False, n.midi)
            self.feedback.text = ""
        else:
            a.play_error()
            if self.config.mode == TEMPO:
                self._say(tr("C'était une {interval}, pas une "
                             "{given}", interval=INTERVAL_NAMES[q.interval],
                             given=INTERVAL_NAMES[size]), theme.BAD)
            else:
                self._say(tr("Ce n'est pas une {interval}", interval=INTERVAL_NAMES[size]) + "\n"
                          + tr("Comptez lignes et interlignes, les deux notes comprises"), theme.BAD)
        self.render()
        self._check_end()

    def _pressed_note(self, pressed, target):
        """Touche appuyée (clavier d'une octave), ramenée à l'octave la plus proche de la
        note attendue, sans sortir de l'étendue de l'exercice (sons préchargés)."""
        letter = pressed.letter
        low, high = self._step_range
        candidates = [s for s in range(low, high + 1) if s % 7 == letter]
        best = min(candidates, key=lambda s: abs(s - target.step), default=None)
        return Note(best if best is not None else target.octave * 7 + letter, pressed.alter)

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
                self._say(tr("Vous avez écrit un {written} : il fallait un {target}", written=written, target=self._target(q)), theme.BAD)
            else:
                self._say(tr("Ceci est un {written}, pas un {target}", written=written, target=self._target(q)) + self._hint(q), theme.BAD)
        self.render(force=True)
        self._check_end()

    def _hint(self, q, pressed=None):
        """Parcours : indice par la note repère la plus proche (sans donner la réponse)."""
        if not self.config.path:
            return ""
        if self.config.content == EAR:  # la note est cachée : pas d'indice sur la portée
            if pressed is None:
                return ""
            return "\n" + (tr("La note à trouver est plus haute.") if q.note.midi > pressed.midi
                           else tr("La note à trouver est plus basse."))
        return "\n" + landmark_hint(q.clef, q.note, app().naming, self.config.octaves,
                                    writing=self.writing)

    def _target(self, q):
        naming = app().naming
        return q.note.label(naming) if self.config.exact_octave else q.note.name(naming)

    def _say(self, text, color=None):
        self.feedback.text = text
        self.feedback.color = color or theme.MUTED

    def tick(self, dt):
        ex = self.exercise
        played = app().note_input.poll()  # clavier MIDI ou micro ; ignoré pendant une pause
        if ex is None or ex.paused:
            return
        self._listen_for_chord()
        for midi in played:
            if self.exercise is not None and not self.exercise.finished:
                self.on_answer(*midi_to_key(midi), external=True)
        for ev in ex.update():
            app().play_error()
            name = ev.question.note.name(app().naming)
            self._say((tr("Trop tard") if ev.kind == "timeout" else tr("Note manquée")) + " : " + tr("c'était un {note}", note=name),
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
            if app().note_input.source != MIC:  # le micro l'entendrait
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
            if ex.finishing():
                self.sub_label.text = tr("Finissez la portée")
            self.bar.value = remaining / cfg.duration_s
            self.side_label.text = self._score_text(found, errors)
        elif cfg.mode == COUNT:
            self.main_label.text = f"{found} / {cfg.note_count}"
            self.bar.value = found / cfg.note_count
            self.side_label.text = fmt_clock(ex.t()) + "\n" + trn("{n} erreur", "{n} erreurs", errors)
        else:
            self.main_label.text = trn("{n} note", "{n} notes", found)
            left = ex.note_time_left()
            self.bar.value = left if left is not None else 0
            self.bar.color = theme.BAD if (left or 0) < 0.3 else theme.ACCENT
            self.side_label.text = f"{ex.bpm} bpm\n" + tr("{n} temps / note", n=cfg.beats_per_note)
            self.lives.dots = [
                ((theme.BAD if i < ex.lives else theme.PAPER), theme.BAD, "")
                for i in range(cfg.max_errors)
            ]

    @staticmethod
    def _score_text(found, errors):
        good = f"[color={theme.markup(theme.GOOD)}]" + trn("{n} juste", "{n} justes", found) + "[/color]"
        bad = f"[color={theme.markup(theme.BAD)}]" + trn("{n} erreur", "{n} erreurs", errors) + "[/color]"
        return f"{good}\n{bad}"

    def _item(self, q, x, alpha=1.0, accidental=None):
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
        if self.config.content == EAR and q.status in (PENDING, CURRENT):
            # Oreille : la note reste cachée tant qu'elle n'est pas trouvée.
            hidden = q.status == PENDING
            return StaffItem(q.clef, 0, x, label="" if hidden else "?", show_head=False,
                             label_color=theme.BAD if q.errors else theme.ACCENT, alpha=alpha)
        chord = tuple(staff_position(n, q.clef) for n in q.others)
        heads = ()
        if q.others:
            if label:
                label = (INTERVAL_SHORT[q.interval] if q.interval
                         else "-".join(n.name(naming) for n in q.notes))
            if q.status == CURRENT and q.found:  # accord : notes déjà jouées en vert
                heads = tuple(theme.GOOD if i in q.found else color for i in range(len(q.notes)))
        return StaffItem(q.clef, staff_position(q.note, q.clef), x, color=color,
                         label=label, label_color=label_color, alpha=alpha, accidental=accidental,
                         chord=chord, head_colors=heads)

    def _accidentals(self, questions, measure):
        """Signes à dessiner : une page est une mesure (l'altération vaut jusqu'au bout)."""
        if not self.exercise.uses_alterations:
            return [None] * len(questions)
        return displayed_accidentals([(q.clef, q.note) for q in questions], self.config.key, measure)

    def _play_question(self, force=False):
        """Oreille : joue la note à trouver (précédée du Do de référence) à chaque nouvelle note."""
        ex = self.exercise
        if ex is None or self.config.content != EAR or ex.current is None or ex.paused:
            return
        q = ex.current
        if q.id == self._heard and not force:
            return
        self._heard = q.id
        a = app()
        if self.config.reference:
            a.play_note(REFERENCE_MIDI)
            Clock.schedule_once(lambda *_: a.play_note(q.note.midi), 0.75)
        else:
            a.play_note(q.note.midi)

    def render(self, force=False):
        ex = self.exercise
        if ex is None:
            return
        self._play_question()
        if self.config.mode == SCROLL:
            self._render_scroll()
            return
        if self.writing:
            self._render_write(force)
            return
        sig = tuple((q.id, q.status, q.errors, q.found) for q in ex.page)
        if sig == self._signature and not force:
            return
        self._signature = sig
        n = self.config.page_size
        signs = self._accidentals(ex.page, measure=True)
        self.staff.items = [self._item(q, self.staff.slot_x(i, n), accidental=signs[i])
                            for i, q in enumerate(ex.page)]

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
        recent = ex.questions[-14:]
        signs = self._accidentals(recent, measure=False)  # pas de mesure : signe à chaque note
        for q, sign in zip(recent, signs):
            x = hit + (1 - ex.scroll_progress(q)) * travel
            if x > st.content_left + st.content_width + 1:
                continue
            items.append(self._item(q, x, accidental=sign))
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
        confirm(tr("Pause"), tr("L'exercice est en pause."), [
            (tr("Reprendre"), self._resume, True, "play"),
            (tr("Terminer et enregistrer"), self._end_now, False, "check"),
            (tr("Abandonner sans enregistrer"), self._abandon, False, "leave"),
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
        app().leave_exercise()
