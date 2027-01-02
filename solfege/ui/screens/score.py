"""Lecture d'une partition : affichage gravé, curseur qui suit la musique,
export MuseScore / MusicXML.

Le son est fabriqué sur l'appareil. Si un serveur est utilisé, il rend aussi l'audio
avec MuseScore, préféré dès qu'il est prêt. Changer le tempo étire tout de suite le son
en cours, puis fait préparer une version exacte ; la lecture bascule dessus à la pause
suivante, pour ne pas couper le son.

« Commencer » fait jouer au piano tout le morceau, reprises comprises (``PlayAlong``). Rien n'est
noté dans un carnet : seul le temps joué compte, et il est enregistré en quittant la partition.

La barre se déplace avec le doigt, ou en touchant une note, à l'arrêt comme pendant la lecture :
« Écouter » et « Commencer » partent de là. En mode correction, toucher une note la
choisit pour changer sa hauteur ou son altération, ou la supprimer.
"""
from __future__ import annotations

import os
import threading
import time
from bisect import bisect_right
from datetime import datetime

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.core.window import Window
from kivy.graphics import Color, Line, Rectangle, Triangle
from kivy.metrics import dp
from kivy.properties import StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen

from ...core import library as lib
from ...core import pedal as damper
from ...core.audio_sync import parse_mpos
from ...core.exercise import COUNT, ExerciseConfig
from ...core.i18n import lower_first, tr, trn
from ...core.musicxml import ScoreError
from ...core.notes import note_name
from ...core.pieces import PassageClock
from ...core.playback import build_timeline, measure_order
from ...core.practice import PIECE, PracticeTimer
from ...core.score_drill import extract
from ...core.score_edit import ScoreEditor
from ...platform import files
from ...platform.note_input import MIC
from .. import theme
from ..countdown import with_countdown
from ..play_along import PlayAlong
from ..player import AudioTrackPlayer, phone_player, phone_renderer
from ..score_view import ScoreScroll, ScoreView, glyph_texture
from ..widgets import (
    AppButton, ChevronButton, FullscreenButton, PencilButton, RunButton, SeekBar, Segmented, Stepper,
    TopBar, app, confirm, draw_mode_icon, primary, secondary,
)
from .base import fmt_clock
from ..practice import MIN_SAVED, modal
from .pieces import ask_delete, ask_source, print_score

ALTERS = {-2: "bb", -1: "b", 0: "", 1: "#", 2: "##"}  # la police n'a pas les signes ♯ et ♭
MAX_PER_LINE = 8


def _icon_button(text, size, on_release):
    b = AppButton(text=text, font_size=size, size_hint=(None, None), size=(dp(44), dp(40)),
                  pos_hint={"center_y": 0.5}, bg=(0, 0, 0, 0), fg=theme.INK)
    b.bind(on_release=lambda *_: on_release())
    return b


class IconButton(AppButton):
    """Bouton dessiné. ``icon`` : ``play``, ``pause``, ``stop`` ou ``restart`` (lecteur audio),
    ``metronome``, ``undo``, ``up`` ou ``down`` (note et flèche), ou un signe de la police de gravure :
    altération, figure de note, silence ou pédale (``SIGNS``)."""

    icon = StringProperty("")

    # signe SMuFL, décalage vertical (en corps) pour centrer le dessin
    SIGNS = {"flat": ("\ue260", -0.13), "natural": ("\ue261", 0), "sharp": ("\ue262", 0),
             "whole": ("\ue1d2", 0), "half": ("\ue1d3", -0.33), "quarter": ("\ue1d5", -0.33),
             "eighth": ("\ue1d7", -0.33), "16th": ("\ue1d9", -0.33), "rest": ("\ue4e5", 0),
             "pedal": ("\ue650", -0.25)}
    NOTEHEAD = "\ue0a4"

    def __init__(self, icon, on_release, **kw):
        kw.setdefault("bg", theme.CARD)
        kw.setdefault("fg", theme.INK)
        kw.setdefault("border_color", theme.BORDER)
        if "size" in kw:  # le style des boutons impose sa hauteur si elle n'est pas nommée
            kw["width"], kw["height"] = kw.pop("size")
        super().__init__(**kw)
        self.icon = icon
        self.bind(on_release=lambda *_: on_release())
        self.bind(pos=self._draw_icon, size=self._draw_icon, fg=self._draw_icon,
                  icon=self._draw_icon)
        self._draw_icon()

    def _glyph(self, char, cx, cy, px):
        tex, base = glyph_texture(char, px)
        Rectangle(texture=tex, pos=(cx - tex.width / 2, cy - base), size=tex.size)

    def _draw_icon(self, *_):
        cx, cy = self.center
        self.canvas.after.clear()
        with self.canvas.after:
            Color(*self.fg)
            if self.icon in self.SIGNS:
                char, shift = self.SIGNS[self.icon]
                px = dp(26) if self.icon == "pedal" else dp(34)
                self._glyph(char, cx, cy + shift * px, px)
                return
            if self.icon == "metronome":
                draw_mode_icon("rhythm", cx, cy, dp(28), self.fg)
                return
            h = dp(9)
            if self.icon == "play":  # un peu à droite : le triangle paraît centré
                Triangle(points=[cx - dp(6), cy - h, cx - dp(6), cy + h, cx + dp(10), cy])
                return
            if self.icon == "pause":
                for x in (cx - dp(7), cx + dp(2)):
                    Rectangle(pos=(x, cy - h), size=(dp(5), 2 * h))
                return
            if self.icon == "stop":
                Rectangle(pos=(cx - dp(7), cy - dp(7)), size=(dp(14), dp(14)))
                return
            if self.icon == "undo":  # flèche vers la gauche qui revient sur elle-même
                Line(points=[cx - dp(8), cy + dp(4), cx + dp(3), cy + dp(4)], width=dp(1.1))
                Line(circle=(cx + dp(3), cy - dp(1), dp(5), 0, 180), width=dp(1.1))
                Line(points=[cx + dp(3), cy - dp(6), cx - dp(4), cy - dp(6)], width=dp(1.1),
                     cap="round")
                Line(points=[cx - dp(4), cy + dp(8), cx - dp(8), cy + dp(4), cx - dp(4), cy],
                     width=dp(1.1), cap="round", joint="round")
                return
            if self.icon == "restart":
                Rectangle(pos=(cx - dp(9), cy - h), size=(dp(3), 2 * h))
                Triangle(points=[cx + dp(9), cy - h, cx + dp(9), cy + h, cx - dp(5), cy])
                return
            self._glyph(self.NOTEHEAD, cx - dp(11), cy, dp(38))
            way = 1 if self.icon == "up" else -1
            x, tip = cx + dp(11), cy + way * dp(10)
            Line(points=[x, cy - way * dp(10), x, tip], width=dp(1.2), cap="round")
            Line(points=[x - dp(6), tip - way * dp(6), x, tip, x + dp(6), tip - way * dp(6)],
                 width=dp(1.2), cap="round", joint="round")


class PerLineControl(BoxLayout):
    """« − 3 mesures + » : mesures par ligne. Toucher le nombre ouvre tous les choix."""

    def __init__(self, on_step, on_choose, **kw):
        super().__init__(size_hint=(None, None), size=(dp(124), dp(40)),
                         pos_hint={"center_y": 0.5}, **kw)
        self.label = _icon_button("", dp(13), on_choose)  # dp : ne passe pas à la ligne
        self.label.width, self.label.padding = dp(56), 0
        self.label.markup, self.label.halign = True, "center"
        self.buttons = [_icon_button("\u2212", "20sp", lambda: on_step(-1)),
                        _icon_button("+", "20sp", lambda: on_step(1))]
        for b in self.buttons:
            b.width = dp(34)
        for w in (self.buttons[0], self.label, self.buttons[1]):
            self.add_widget(w)
        self.show(0, 1)

    def show(self, per_line, usual):
        """Nombre choisi (0 : automatique), et celui qu'on voit le plus souvent."""
        number = per_line or tr("Auto")
        unit = trn("mesure", "mesures", per_line or 2)
        size, room = int(dp(11)), self.label.width - dp(12)
        while size > dp(8) and CoreLabel(font_size=size).get_extents(unit)[0] > room:
            size -= 1  # un mot plus long que « mesures » reste sur une ligne
        self.label.text = f"[b]{number}[/b]\n[size={size}]{unit}[/size]"
        now = per_line or usual
        for b, possible in zip(self.buttons, (now > 1, now < MAX_PER_LINE)):
            b.opacity = 1 if possible else 0.35


class ScoreScreen(PlayAlong, Screen):
    FOLLOW_TOP = True

    def __init__(self, **kw):
        super().__init__(**kw)
        self.row = None
        self.score = None
        self.timeline = None
        self.player = None
        self._place = 0.0  # place de la barre (s de la chronologie) tant qu'il n'y a pas de son
        self._follow_system = None
        self._ui_event = None
        self._tempo_event = None
        self._message_event = None
        self._tempo_lock = False
        self._swap_on_pause = False  # une version plus proche du tempo attend la pause
        self._tempo_waits = False  # tempo changé en jouant : son demandé à l'arrêt
        self._replay = False  # déjà joué : « Commencer » devient « rejouer »
        self.timer = PracticeTimer()  # temps joué au piano
        self.started_at = datetime.now()
        self.fullscreen = False
        self._fullscreen_buttons = []

        root = BoxLayout(orientation="vertical")
        self.topbar = TopBar(title=tr("Partition"), title_size="15sp", title_tap=self._title_tapped)
        self.pencil = PencilButton()
        self.pencil.bind(on_release=lambda *_: self._toggle_edit())
        self.topbar.add_widget(self.pencil)
        self.per_line = PerLineControl(self._step_per_line, self._choose_per_line)
        self.topbar.add_widget(self.per_line)
        self.menu_button = _icon_button("\u2022\u2022\u2022", "13sp", self._menu)
        self.topbar.add_widget(self.menu_button)
        root.add_widget(self.topbar)
        self._topbar_height = self.topbar.height
        # Léger délai : changer de version audio coupe la lecture un instant.
        self._topbar_trigger = Clock.create_trigger(self._update_topbar, 0.2)

        self.view = self.content = ScoreView(movable=True)
        self.view.bind(loading=self._show_loading)
        self.view.bind(on_seek=self._on_seek, on_drop=self._on_drop, on_pick=self._on_pick,
                       page=lambda *_: self.per_line.show(self.view.per_line, self.view.usual_count))
        self.scroll = ScoreScroll(self.view, do_scroll_x=False, bar_width=dp(3))
        area, self.countdown = with_countdown(self.scroll)
        root.add_widget(area)

        self.message = Label(text="", color=theme.MUTED, font_size="14sp", size_hint_y=None,
                             height=0, halign="center", valign="middle")
        self.message.bind(size=lambda w, s: setattr(w, "text_size", (s[0] - dp(24), None)))
        root.add_widget(self.message)

        # Barre de lecture, repliable en une seule ligne (Lecture + temps).
        self.bar = BoxLayout(orientation="vertical", size_hint_y=None,
                             padding=(dp(12), dp(4), dp(12), dp(10)), spacing=dp(6))
        self.progress_row = BoxLayout(size_hint_y=None, height=dp(36), spacing=dp(8))
        self.progress = SeekBar()
        self.progress.bind(on_seek=self._on_seek_bar)
        self.time_label = self._time_label()
        self.progress_row.add_widget(self.progress)
        self.progress_row.add_widget(self.time_label)
        self.progress_row.add_widget(self._fullscreen_button())
        collapse = ChevronButton(up=False)
        collapse.bind(on_release=lambda *_: self._set_collapsed(True))
        self.progress_row.add_widget(collapse)
        self.controls = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(8))
        self.controls.add_widget(IconButton("restart", self._restart, size_hint=(None, None),
                                            size=(dp(52), dp(52)), radius=dp(26)))
        self.tempo = Stepper(minimum=20, maximum=240, step=5, value=90, height=dp(52),
                             fmt=lambda v: tr("Tempo {n}", n=int(v)))
        self.tempo.bind(value=self._on_tempo)
        self.controls.add_widget(self.tempo)
        self.pedal = False  # la pédale est-elle appliquée à ce morceau ?
        self.pedal_button = IconButton("pedal", self._toggle_pedal, size_hint=(None, None),
                                       size=(dp(52), dp(52)), radius=dp(26))
        self.controls.add_widget(self.pedal_button)
        self.controls.add_widget(IconButton("metronome", self._play_settings, size_hint=(None, None),
                                            size=(dp(52), dp(52)), radius=dp(26)))
        self.controls.bind(width=self._fit_controls)
        # L'appli joue, ou c'est à vous : mêmes boutons que pour un passage.
        self.actions = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        self.listen_button = secondary(tr("Écouter"), self._toggle, size_hint_x=0.75, icon="sound")
        self.actions.add_widget(self.listen_button)
        self.start_button = RunButton(self.toggle_run)
        self.actions.add_widget(self.start_button)
        # Version repliée
        self.compact = BoxLayout(size_hint_y=None, height=dp(36), spacing=dp(4))
        self.compact_play = IconButton("play", self._toggle, size_hint=(None, None),
                                       size=(dp(44), dp(36)), bg=(0, 0, 0, 0),
                                       border_color=(0, 0, 0, 0), fg=theme.ACCENT)
        self.compact.add_widget(self.compact_play)
        self.compact_run = secondary("", self.toggle_run, icon="piano", size_hint=(None, None),
                                     width=dp(44), height=dp(36), bg=(0, 0, 0, 0),
                                     border_color=(0, 0, 0, 0), fg=theme.ACCENT)
        self.compact.add_widget(self.compact_run)
        self.compact_progress = SeekBar()
        self.compact_progress.bind(on_seek=self._on_seek_bar)
        self.compact.add_widget(self.compact_progress)
        self.compact_time = self._time_label(dp(34))
        self.compact.add_widget(self.compact_time)
        # Sans lui, on ne trouvait pas où changer le tempo : il déplie la barre.
        self.compact_tempo = secondary("", lambda: self._set_collapsed(False), size_hint=(None, None),
                                       width=dp(66), height=dp(32), font_size="13sp",
                                       pos_hint={"center_y": 0.5})
        self.tempo.bind(value=self._show_tempo)
        self._show_tempo(None, self.tempo.value)
        self.compact.add_widget(self.compact_tempo)
        self.compact.add_widget(self._fullscreen_button())
        expand = ChevronButton(up=True)
        expand.bind(on_release=lambda *_: self._set_collapsed(False))
        self.compact.add_widget(expand)
        # Remplace les commandes quand le son n'a pas pu être fabriqué.
        self.audio_action = primary(tr("Réessayer"), self._request_audio, height=dp(52), icon="again")
        self._build_edit_bar()
        self._bar_mode = "controls"  # controls | silent (pas de son) | action | edit | none
        self.collapsed = bool(app().settings_get("score_bar_collapsed", False))
        root.add_widget(self.bar)
        self._layout_bar()
        self.add_widget(root)

    @staticmethod
    def _fit_controls(row, width):
        """Écran étroit : boutons ronds plus petits, pour lire le tempo en entier."""
        side = dp(52) if width >= dp(360) else dp(42)
        for button in row.children:
            if isinstance(button, IconButton):
                button.size, button.radius = (side, side), side / 2
                button.pos_hint = {"center_y": 0.5}

    def _show_tempo(self, _w, value):
        self.compact_tempo.text = f"{int(value)} bpm"

    def tour_targets(self):
        if self.score is None:  # partition illisible
            return {}
        return {"page": self.scroll, "player": self.bar if self._bar_mode in ("controls", "silent") else None,
                "per_line": self.per_line, "edit": self.pencil, "menu": self.menu_button}

    # ----------------------------------------------------------- correction
    def _build_edit_bar(self):
        self.editor = None
        self._picked = None
        height = dp(46)

        self.edit_label = Label(text="", color=theme.INK, font_size="14sp", halign="left",
                                valign="middle")
        self.edit_label.bind(size=lambda w, s: setattr(w, "text_size", s))
        self.undo_button = secondary(tr("Annuler"), self._undo_edit, height=height,
                                     size_hint_x=None, width=dp(92))
        done = primary(tr("Terminer"), self._finish_edit, height=height, size_hint_x=None,
                       width=dp(100))
        self.note_buttons = [
            IconButton("down", lambda: self._edit("move", -1), height=height),
            IconButton("up", lambda: self._edit("move", 1), height=height)]
        self.alter_buttons = {
            alter: IconButton(icon, lambda alter=alter: self._edit("set_alter", alter),
                                  height=height)
            for alter, icon in ((-1, "flat"), (0, "natural"), (1, "sharp"))}
        self.add_button = secondary(tr("Ajouter une note"), self._add_note, height=height, icon="add")
        self.delete_button = secondary(tr("Supprimer"), lambda: self._edit("delete"), height=height,
                                       icon="delete")
        self.edit_groups = [[self.edit_label, self.undo_button, done], self.note_buttons,
                            list(self.alter_buttons.values()),
                            [self.add_button, self.delete_button]]
        self.edit_rows = []
        Window.bind(size=self._resized)

    def _resized(self, *_):
        if self._bar_mode == "edit":
            self._layout_bar()

    def _layout_edit_rows(self):
        """Quatre lignes en portrait, deux en paysage pour laisser voir la partition."""
        for box in self.edit_rows:
            box.clear_widgets()
        groups = self.edit_groups
        if Window.width > Window.height:
            groups = [groups[0], groups[1] + groups[2] + groups[3]]
        self.edit_rows = []
        for widgets in groups:
            box = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
            for w in widgets:
                box.add_widget(w)
            self.edit_rows.append(box)
            self.bar.add_widget(box)

    def _toggle_edit(self):
        if self.editor is not None:
            self._finish_edit()
        elif self.score is not None:
            self._start_edit()

    def _start_edit(self):
        if app().library.is_composed(self.row["id"]):
            app().continue_composition(self.row["id"])
            return
        try:
            with open(app().library.score_path(self.row), "rb") as f:
                self.editor = ScoreEditor(f.read())
        except (ScoreError, OSError) as exc:
            self._show_message(tr("Correction impossible : {exc}", exc=exc))
            return
        self.stop_run()
        if self._tempo_event is not None:
            self._tempo_event.cancel()
        self._release()
        self.view.set_playhead(None, None, ())
        self.view.picking = self.pencil.active = True
        self._show_message("")
        self._set_fullscreen(False)
        self._bar_mode = "edit"
        self._layout_bar()
        self._pick(None)

    def _on_pick(self, _view, note_id):
        if self.editor is None:
            return
        self._pick(note_id)
        self._play_picked()

    def _pick(self, note_id, redraw=True):
        note = self.editor.note(note_id)
        self._picked = note_id if note else None
        self.view.select(self._picked, redraw)
        if note is None:
            text = tr("Touchez une note ou un silence à corriger.")
        elif note.rest:
            text = tr("Silence, mesure {n}", n=self._measure_number(note))
        else:
            octave, letter = divmod(note.step, 7)
            text = tr("{note}, mesure {n}", n=self._measure_number(note),
                      note=f"{note_name(letter, note.alter or 0, app().naming)}{octave}")
        self.edit_label.text = text
        pitched = note is not None and not note.rest
        for b in (*self.note_buttons, self.delete_button):
            self._enable(b, pitched)
        for alter, b in self.alter_buttons.items():
            self._enable(b, pitched)
            active = pitched and note.alter == alter
            b.bg = theme.ACCENT if active else theme.CARD
            b.fg = theme.ON_ACCENT if active else theme.INK
        self.add_button.text = tr("Mettre une note") if note and note.rest else tr("Ajouter une note")
        self._enable(self.add_button, note is not None)
        self._enable(self.undo_button, self.editor.can_undo)

    @staticmethod
    def _enable(button, enabled):
        button.disabled = not enabled
        button.disabled_color = theme.INK  # blanc par défaut : illisible sur fond clair
        button.opacity = 1 if enabled else 0.4

    def _measure_number(self, note):
        for part in self.editor.score.parts:
            if note.measure < len(part.measures) and note in part.measures[note.measure].notes:
                return part.measures[note.measure].number
        return note.measure + 1

    def _play_picked(self):
        note = self.editor.note(self._picked)
        if note is not None and note.midi is not None:
            app().play_note(note.midi)

    def _edit(self, operation, *args):
        if self.editor is None or self._picked is None:
            return
        picked = getattr(self.editor, operation)(self._picked, *args)
        if picked is None:  # rien à changer (bord du clavier, signe déjà en place…)
            return
        self.view.score = self.editor.score
        self._pick(picked, redraw=False)
        if operation != "delete":
            self._play_picked()

    def _add_note(self):
        note = self.editor.note(self._picked) if self.editor else None
        if note is not None:
            self._edit("rest_to_note" if note.rest else "add_to_chord")

    def _undo_edit(self):
        if self.editor is not None and self.editor.undo():
            self.view.score = self.editor.score
            self._pick(None, redraw=False)

    def ask_leave(self) -> bool:
        """Bouton retour : quitte le plein écran ; en correction, propose d'enregistrer."""
        if self.fullscreen:
            self._set_fullscreen(False)
            return True
        if self.editor is None:
            return False
        self._finish_edit()
        return True

    def _finish_edit(self):
        if not self.editor.can_undo:
            self._close_edit(self.row["id"])
            return
        confirm(tr("Enregistrer les corrections ?"),
                tr("Le son sera refait. La version d'origine est "
                   "conservée : le menu permet d'y revenir."),
                [(tr("Enregistrer"), self._save_edit, True, "save"),
                 (tr("Enregistrer dans une copie"), lambda: self._save_edit(True), False, "copy"),
                 (tr("Abandonner les corrections"), lambda: self._close_edit(self.row["id"]), False,
                  "delete"),
                 (tr("Continuer à corriger"), None, False, "write")])

    def _save_edit(self, as_copy=False):
        library = app().library
        score_id = self.row["id"]
        try:
            if as_copy:
                score_id = library.duplicate(score_id)
            library.save_edit(score_id, self.editor.to_mxl())
        except (ScoreError, OSError) as exc:
            if as_copy and score_id != self.row["id"]:
                library.delete(score_id)
            self._show_message(tr("Enregistrement impossible : {exc}", exc=exc))
            return
        self._close_edit(score_id)

    def _stop_edit(self):
        self.editor = None
        self._picked = None
        self.view.picking = self.pencil.active = False
        self.view.select(None)

    def _close_edit(self, score_id):
        """Revient à la lecture, au même endroit de la page."""
        scroll_y, timer, started = self.scroll.scroll_y, self.timer, self.started_at
        self.open(score_id)
        self.timer, self.started_at = timer, started
        Clock.schedule_once(lambda *_: setattr(self.scroll, "scroll_y", scroll_y), 0.15)

    def _duplicate(self):
        try:
            copy_id = app().library.duplicate(self.row["id"])
        except OSError as exc:
            self._show_message(tr("Copie impossible : {exc}", exc=exc))
            return
        self.open(copy_id)
        confirm(tr("Copie créée"), tr("Vous êtes maintenant dans « {title} ».", title=self.row['title']),
                [(tr("Corriger les notes"), self._start_edit, True, "write"), ("OK", None, False)])

    def _restore(self):
        def do():
            try:
                app().library.restore_original(self.row["id"])
            except (ScoreError, OSError, StopIteration) as exc:
                self._show_message(tr("Retour impossible : {exc}", exc=exc))
                return
            self.open(self.row["id"])

        confirm(tr("Revenir à la version d'origine ?"),
                tr("Toutes les corrections enregistrées dans cette partition seront perdues."),
                [(tr("Revenir à l'origine"), do, True, "history"), (tr("Annuler"), None, False)])

    # ------------------------------------------------------------ ouverture
    def open(self, score_id: int):
        a = app()
        self._reset()
        self.row = a.library.get(score_id)
        self.topbar.title = self.row["title"] if self.row else tr("Partition")
        try:
            # Déjà lue pour la carte de « Morceaux » ; sinon, l'erreur dit ce qui ne va pas.
            score = (a.load_score(score_id) if self.row else None) or a.library.load(self.row)
        except (ScoreError, OSError) as exc:
            self.view.clear()
            self._show_message(tr("Partition illisible : {exc}", exc=exc))
            return
        self._show_score(score)

    def _reset(self):
        """Quitte la partition précédente."""
        self._save_time()  # autre partition ouverte d'ici, comme une copie
        self._set_fullscreen(False)
        self._stop_edit()
        self._release()
        self._place = self._start_q = 0.0
        self._replay = False
        self.show_stopped()
        self.view.set_marks({})
        self.score = self.timeline = None

    def _show_score(self, score):
        self.score = score
        self._set_pedal(self._pedal_on())
        self.view.per_line = self.row["per_line"] or 0
        self.view.show(score)
        self.clock = self._make_clock()
        self.scroll.scroll_y = 1
        self._follow_system = None
        self._start_sound()

    # Redéfinis pour un passage.
    def _pedal_on(self):
        return damper.is_on(self.row["pedal"], self.score)

    def _make_timeline(self, pedal):
        return build_timeline(self.score, pedal)

    def _make_clock(self):
        return PassageClock(self.score, measure_order(self.score))

    def _first_tempo(self):
        return self.row.get("tempo") or round(self.timeline.base_tempo)

    def _keep_tempo(self, value):
        app().library.update(self.row["id"], tempo=value)
        self.row["tempo"] = value

    def _sound_version(self):
        """Change avec la partition : le son déjà fabriqué n'est plus le bon."""
        return app().library.version(self.row["id"])

    def _count_time(self, playing):
        """Le temps compte quand on joue au piano."""
        if playing:
            if not self.timer.elapsed(0):
                self.started_at = datetime.now()
            self.timer.start(time.monotonic())
        else:
            self.timer.pause(time.monotonic())
        Window.allow_screensaver = not playing  # les mains sont sur le piano, pas sur l'écran

    def library_changed(self):
        """Appelé quand la bibliothèque change (audio MuseScore prêt, échec…)."""
        if self.row is None:
            return
        row = app().library.get(self.row["id"])
        if row is None:
            return
        audio_was = (self.row.get("has_audio"), self.row.get("audio_status"))
        self.row = row
        if self.editor is not None:
            return  # le son sera rechargé en quittant la correction
        if (row.get("has_audio"), row.get("audio_status")) == audio_was \
                or self.timeline is None:
            return
        if row.get("audio_status") == lib.FAILED:
            self._audio_failed()
        elif not app().audio_rendering(row["id"]):
            self._show_controls(True)
            self._use_musescore()  # nouvelle version prête (ou autre tempo demandé entre-temps)

    def _show_message(self, text):
        self.message.text, self.message.color = text, theme.MUTED
        self.message.height = dp(52) if text else 0
        if self._message_event is not None:
            self._message_event.cancel()
            self._message_event = None
        if text and self.collapsed and self._bar_mode == "controls":
            # Barre réduite : le message ne fait que passer.
            self._message_event = Clock.schedule_once(lambda *_: self._show_message(""), 4)

    def on_enter(self, *_):
        if self._ui_event is None:
            self._ui_event = Clock.schedule_interval(lambda *_: self._update_ui(), 1 / 20)

    def on_pre_leave(self, *_):
        if self.topbar.field:
            self.topbar.field.finish()
        self._set_fullscreen(False)

    def app_resumed(self):
        if self.fullscreen:  # Android peut avoir remis ses barres entre-temps
            app().hide_system_bars(True)

    def on_leave(self, *_):
        if self._ui_event is not None:
            self._ui_event.cancel()
            self._ui_event = None
        if self.player:
            self.player.pause()
        self._save_time()

    def app_paused(self):
        self.stop_run()

    def _release(self):
        self._swap_on_pause = False
        if self.player is not None:
            self._place = self.player.position
            self.player.release()
            self.player = None
            self._topbar_trigger()

    # ------------------------------------------------------------------ son
    def _start_sound(self):
        if self.timeline is None:
            return
        self._show_controls(True)
        if not self.score.note_count:
            self._release()
            self._bar_mode = "none"
            self._layout_bar()
            self._show_message(tr("Aucune note reconnue dans cette partition."))
            return
        self._set_tempo_silently(max(self.tempo.minimum, min(self.tempo.maximum, self._first_tempo())))
        self._use_musescore()

    def _set_tempo_silently(self, value):
        self._tempo_lock = True
        self.tempo.value = value
        self._tempo_lock = False

    def _swap_player(self, player):
        """Remplace le lecteur en gardant la position (et la lecture en cours)."""
        position = self.position
        was_playing = bool(self.player and self.player.playing)
        self._release()
        self.player = player
        player.bind(playing=self._on_playing, on_end=lambda *_: self._update_ui())
        player.prepare()
        player.seek(position)
        self._on_playing(player, False)
        if was_playing:
            player.play()
        self._update_ui()

    def _use_musescore(self):
        """Joue la version MuseScore la plus proche du tempo voulu, ou à défaut le son de
        l'appareil ; fait rendre la version exacte par le serveur, s'il est utilisé."""
        a = app()
        wanted = int(self.tempo.value)
        versions = self._server_versions()
        current = getattr(self.player, "version", None)
        if versions:
            chosen = self._nearest_version(versions, wanted)
            if self._keeps_playing():
                self._swap_on_pause = chosen != current
            elif self.player is None or chosen != current:
                ogg, mpos = versions[chosen]
                with open(mpos, "rb") as f:
                    events = parse_mpos(f.read())
                player = AudioTrackPlayer(self.timeline, ogg, events, a.init_audio)
                player.prepare()
                if not player.ready:
                    player.release()
                    self._no_sound(tr("Audio illisible sur cet appareil."))
                    return
                player.version, player.pedal = chosen, self.pedal
                player.audio_tempo = round(self.timeline.base_tempo * player.tempo_ratio)
                self._swap_player(player)
            self._apply_tempo()
            exact = abs(self._version_tempo(chosen) - wanted) <= 1
        else:
            exact = False
            self._use_phone_sound(wanted)
            if not a.uses_server() or not self._server_fits():
                return
        stretched = bool(self.player and self.player.can_stretch)
        if exact or (stretched and not a.uses_server()):
            self._show_message("")
            return
        if not a.uses_server():
            self._fixed_tempo_message()
            return
        if self.row.get("audio_status") == lib.FAILED and self.row.get("audio_tempo") == wanted:
            self._audio_failed()
            return
        a.start_audio_render(self.row["id"], wanted)
        self.row = a.library.get(self.row["id"])
        self._show_message(tr("Un son plus fidèle se prépare sur le serveur…")
                           if self.player and not versions
                           else tr("Tempo {n} appliqué. Un son plus fidèle se prépare…", n=wanted)
                           if stretched else tr("Le son au tempo {n} se prépare…", n=wanted))

    def _server_fits(self) -> bool:
        """MuseScore joue toujours la pédale écrite, et ne la devine jamais."""
        return self.pedal == damper.is_written(self.score)

    def _server_versions(self) -> dict:
        return app().library.audio_versions(self.row) if self._server_fits() else {}

    def _keeps_playing(self) -> bool:
        """Le son en cours suffit jusqu'à la pause : seul le tempo diffère, et il est étiré."""
        p = self.player
        return bool(p and p.playing and p.can_stretch and p.pedal == self.pedal)

    def _set_pedal(self, on):
        self.pedal = on
        self.timeline = self._make_timeline(on)
        self.pedal_button.bg = theme.ACCENT if on else theme.CARD
        self.pedal_button.fg = theme.ON_ACCENT if on else theme.INK

    def _toggle_pedal(self):
        """Avec ou sans pédale, pour ce morceau : entendu dès que le son est prêt."""
        if self.player is None:
            return
        self._set_pedal(not self.pedal)
        self.row["pedal"] = int(self.pedal)
        app().library.update(self.row["id"], pedal=self.row["pedal"])
        self._swap_on_pause = False
        self._use_musescore()
        self._show_message(
            tr("Sans pédale.") if not self.pedal
            else tr("Avec la pédale écrite sur la partition.") if damper.is_written(self.score)
            else tr("Pédale devinée d'après les accords : la partition n'en indique pas."))
        if self._message_event is None:
            self._message_event = Clock.schedule_once(lambda *_: self._show_message(""), 4)

    def _use_phone_sound(self, wanted):
        """Joue le son fabriqué sur l'appareil à ce tempo ; le fabrique s'il manque."""
        score_id, key = self.row["id"], ("phone", wanted, self.pedal)
        version = self._sound_version()
        if version is None:
            self._no_sound(tr("Partition introuvable."))
            return
        path = phone_renderer().find(score_id, version, wanted, self.pedal)
        if path is None:
            if self.player is None:
                self._no_sound(tr("Le son se prépare…"))
            phone_renderer().request(score_id, version, wanted, self.timeline,
                                     lambda done: self._phone_ready(score_id, version, done),
                                     self.pedal)
        elif self._keeps_playing():
            self._swap_on_pause = self.player.version != key
        elif self.player is None or self.player.version != key:
            player = phone_player(self.timeline, path, wanted)
            if player is None:
                self._phone_failed()
                return
            player.version, player.pedal = key, self.pedal
            self._show_controls(True)
            self._swap_player(player)
            if not app().audio_rendering(score_id) and self._message_event is None:
                self._show_message("")
        self._apply_tempo()

    def _phone_ready(self, score_id, version, path):
        if self.row is None or self.row["id"] != score_id or self.editor is not None \
                or self._sound_version() != version \
                or self._server_versions():
            return  # autre partition, correction en cours, ou son MuseScore arrivé avant
        if path is None:
            self._phone_failed()
        else:
            self._use_phone_sound(int(self.tempo.value))

    def _phone_failed(self):
        if self.player is not None:
            return  # le son en cours, étiré, reste utilisable
        self._show_message(tr("Le son n'a pas pu être fabriqué. Vérifiez qu'il reste de la "
                              "place sur l'appareil."))
        self._show_controls(False, button=True)

    def _no_sound(self, message):
        """Pas d'audio jouable : « Écouter » attend, mais on peut jouer."""
        self._release()
        self._show_controls(False, button=False)
        self.time_label.text = self.compact_time.text = ""
        self._show_message(message)

    def _apply_tempo(self):
        """Étire le son en cours pour obtenir le tempo affiché."""
        p = self.player
        if p is None:
            return
        wanted = int(self.tempo.value)
        exact = abs(p.audio_tempo - wanted) <= 1
        p.set_speed(1.0 if exact else wanted / (self.timeline.base_tempo * p.tempo_ratio))

    def _version_tempo(self, key):
        if self.player is not None and key == self.player.version:
            return self.player.audio_tempo
        return key if key else round(self.timeline.base_tempo)  # tempo inconnu : écrit

    def _nearest_version(self, versions, wanted):
        return min(versions, key=lambda k: abs(self._version_tempo(k) - wanted))

    def _audio_failed(self):
        """Pas de son du serveur : celui qu'on a déjà suffit, inutile d'en parler."""
        if self.player is None:
            return  # le son du téléphone se prépare, ou a son propre message
        if self.player.can_stretch or abs(self.player.audio_tempo - self.tempo.value) <= 1:
            self._show_message("")
        else:
            self._fixed_tempo_message()

    def _fixed_tempo_message(self):
        self._show_message(tr("Sur cet appareil, ce son se joue seulement au tempo {n}.",
                              n=self.player.audio_tempo))

    def _show_controls(self, visible, button=False):
        self._bar_mode = "controls" if visible else "action" if button else "silent"
        self._layout_bar()

    @staticmethod
    def _time_label(width=dp(78)):
        lbl = Label(text="", color=theme.MUTED, font_size="12sp", halign="left",
                    valign="middle", size_hint_x=None if width else 1, width=width or 100)
        lbl.bind(size=lambda w, s: setattr(w, "text_size", s))
        return lbl

    def _set_collapsed(self, collapsed):
        self.collapsed = collapsed
        if not self.fullscreen:
            app().settings_set("score_bar_collapsed", collapsed)
        if collapsed:
            self._show_message("")
        self._layout_bar()

    def _fullscreen_button(self):
        button = FullscreenButton()
        button.bind(on_release=lambda *_: self._set_fullscreen(not self.fullscreen))
        self._fullscreen_buttons.append(button)
        return button

    def _set_fullscreen(self, on):
        """Plein écran : ni bandeau ni barres d'Android, commandes réduites à une ligne."""
        if on == self.fullscreen:
            return
        self.fullscreen = on
        for button in self._fullscreen_buttons:
            button.active = on
        app().hide_system_bars(on)
        self._set_collapsed(on or bool(app().settings_get("score_bar_collapsed", False)))
        self._update_topbar()

    def _layout_bar(self):
        bar = self.bar
        bar.clear_widgets()
        self.listen_button.disabled_color = self.listen_button.color
        for button in (self.listen_button, self.compact_play):
            button.disabled = self._bar_mode != "controls"
            button.opacity = 0.4 if button.disabled else 1
        if self._bar_mode in ("controls", "silent", "action") and self.collapsed:
            bar.padding = (dp(4), 0, dp(4), 0)
            bar.add_widget(self.compact)
        elif self._bar_mode in ("controls", "silent", "action"):
            bar.padding = (dp(12), dp(2), dp(12), dp(10))
            bar.add_widget(self.audio_action if self._bar_mode == "action" else self.progress_row)
            bar.add_widget(self.controls)
            bar.add_widget(self.actions)
        elif self._bar_mode == "edit":
            bar.padding = (dp(12), dp(6), dp(12), dp(10))
            self._layout_edit_rows()
        children = bar.children
        bar.height = (sum(c.height for c in children) + bar.spacing * (len(children) - 1)
                      + bar.padding[1] + bar.padding[3]) if children else 0

    def _request_audio(self):
        a = app()
        a.library.update(self.row["id"], audio_status=None, audio_error=None)
        self.row = a.library.get(self.row["id"])
        self._use_musescore()

    # ---------------------------------------------------------------- lecture
    def _toggle(self):
        if self._asking:  # la barre part dès que le micro répond
            return
        self.stop_run()
        if self.player:
            self.view.set_marks({})
            self.player.toggle()

    def _restart(self):
        self.stop_run()
        self._go(0.0)
        self.scroll.scroll_y = 1

    def _on_playing(self, player, playing):
        self.compact_play.icon = "pause" if playing else "play"
        self.listen_button.text = tr("Pause") if playing else tr("Écouter")
        self.listen_button.icon = "" if playing else "sound"
        self._topbar_trigger()
        if not playing and self._swap_on_pause:
            self._swap_on_pause = False
            Clock.schedule_once(lambda *_: self.player and self._use_musescore(), 0)

    # --------------------------------------------------------- jouer au piano
    def toggle_run(self):
        if self._run is None:
            if self.score is None or self.view.loading:
                return
            self._stop_listening()
            self._start_q = self._q_at(self.position)
            self.source = app().settings_get("piece_input", MIC)
            threading.Thread(target=app().prepare_sounds, args=([],), daemon=True).start()  # clics
            self._show_message("")
        super().toggle_run()

    def _play_settings(self):
        """Écoute du piano et métronome : pris en compte au prochain « Commencer »."""
        if self._asking:
            return
        self.stop_run()
        self._stop_listening()
        ask_source()

    def _start_bar(self):
        super()._start_bar()
        self._replay = True
        self.compact_run.icon = "stop"
        self._count_time(True)
        self._topbar_trigger()

    def stop_run(self):
        """Arrête la barre. Sans effet, et sans effacer le message, si rien n'avance."""
        if self._run is None:
            return
        super().stop_run()
        self._show_info()
        self._count_time(False)
        self._follow_system = None
        self._topbar_trigger()
        if self._tempo_waits:
            self._tempo_waits = False
            self._use_musescore()

    def show_stopped(self):
        self.countdown.number = 0
        self.start_button.mode = "replay" if self._replay else "start"
        self.compact_run.icon = "piano"

    def _stop_listening(self):
        if self.player:
            self.player.pause()

    def _say(self, text, color=None):
        self._show_message(text)
        self.message.color = color or theme.MUTED

    def _show_info(self):
        self._show_message("")
        self.view.set_playhead(None, None, ())

    def _save_time(self):
        """Enregistre le temps joué au piano, s'il y en a assez pour compter."""
        self.stop_run()
        seconds = self.timer.elapsed(time.monotonic())
        self.timer = PracticeTimer()
        if self.row and seconds >= MIN_SAVED:
            app().record_practice(PIECE, f"{self.row['title']} · {lower_first(tr('Morceau entier'))}",
                                  seconds, self.started_at)

    def _update_topbar(self, *_):
        """Le bandeau s'efface en plein écran et pendant la lecture : la hauteur va aux portées."""
        hidden = (self.fullscreen or self._run is not None
                  or bool(self.player and self.player.playing))
        self.topbar.disabled = hidden
        Animation.cancel_all(self.topbar)
        Animation(height=0 if hidden else self._topbar_height, opacity=0 if hidden else 1,
                  d=0.2, t="out_quad").start(self.topbar)

    def _on_tempo(self, _w, value):
        if getattr(self, "_tempo_lock", False) or self.timeline is None or not self.row:
            return
        self._keep_tempo(int(value))
        self._apply_tempo()
        # On attend que le réglage se stabilise avant de demander un rendu.
        if self._tempo_event is not None:
            self._tempo_event.cancel()
        self._tempo_event = Clock.schedule_once(self._tempo_settled, 1.0)
        if self._run is not None:
            return
        if not (self.player and self.player.can_stretch) \
                and not app().library.audio_versions(self.row).get(int(value)):
            self._show_message(tr("Tempo {n} : son demandé dans un instant…", n=int(value)))

    def _tempo_settled(self, *_):
        if self._run is None:
            self._use_musescore()
        else:
            self._tempo_waits = True

    # ------------------------------------------------------- place de la barre
    @property
    def position(self) -> float:
        """Place de la barre, en secondes de la chronologie."""
        return self.player.position if self.player else self._place

    def _q_at(self, seconds) -> float:
        """La même place en noires, pour jouer au piano ; à la fin du morceau, le début."""
        current = self.timeline.slice_at(seconds)
        if current is None or seconds <= 1e-6 or seconds >= self.timeline.duration - 1e-3:
            return 0.0
        return float(self.clock.starts[current.occurrence] + current.onset)

    def _run_seconds(self) -> float:
        """Place de la barre qui avance au piano."""
        starts, times = self.clock.starts, self.timeline.occurrence_start
        q = max(self._q, self._start_q)  # compte à rebours : la barre attend
        i = max(0, bisect_right(starts, q) - 1)
        q0, q1 = starts[i], (starts + [self.clock.total])[i + 1]
        t0, t1 = times[i], (times + [self.timeline.duration])[i + 1]
        share = float((q - q0) / (q1 - q0)) if q1 > q0 else 0.0
        return t0 + max(0.0, min(1.0, share)) * (t1 - t0)

    def _go(self, seconds):
        """Place la barre : la lecture en cours continue de là, la prochaine en partira."""
        if self.timeline is None or self.editor is not None:
            return
        self._place = seconds
        if self.player:
            self.player.seek(seconds)
        self._start_q = self._q_at(seconds)
        self._follow_system = None
        if self._run is not None:
            self._move_run()
        self._update_ui()

    def _on_seek(self, _view, measure, onset):
        if self.timeline is not None:
            self._go(self.timeline.time_of(measure, onset))

    def _on_drop(self, _view, measure, onset):
        if self.timeline is None:
            return
        now = self._run_seconds() if self._run is not None else self.position
        place = self.timeline.nearest(measure, onset, now)
        self._go(place.time if place else self.timeline.time_of(measure, onset))

    def _on_seek_bar(self, _bar, value):
        if self.timeline is None:
            return
        self._go(value * self.timeline.duration)
        self._follow()

    def _update_ui(self):
        if self.timeline is None or self.view.dragging or self._bar_mode in ("edit", "none"):
            return
        p, duration = self.player, self.timeline.duration
        position = self.position if self._run is None else self._run_seconds()
        for bar in (self.progress, self.compact_progress):
            if not bar.dragging:
                bar.value = position / duration if duration else 0
        if p is not None:
            now, total = p.clock(position)
            self.compact_time.text = fmt_clock(now)
            self.time_label.text = f"{fmt_clock(now)} / {fmt_clock(total)}"
        if self._run is not None:
            return
        playing = bool(p and p.playing)
        current = self.timeline.slice_at(position)
        if current is None:
            self.view.set_playhead(None, None, ())
            return
        at_start = position <= 1e-6 and not playing
        self.view.set_playhead(current.measure, current.onset,
                               () if at_start else self.timeline.sounding(position))
        if playing:
            self._follow()

    def _follow(self):
        """Fait défiler quand le curseur passe à un autre système."""
        bounds = self.view.cursor_bounds()
        if bounds is None or bounds == self._follow_system:
            return
        self._follow_system = bounds
        bottom, top = bounds
        content = self.view.height
        viewport = self.scroll.height
        if content <= viewport:
            return
        visible_bottom = (content - viewport) * self.scroll.scroll_y
        if bottom >= visible_bottom and top <= visible_bottom + viewport:
            return
        target = (top + dp(16) - viewport) / (content - viewport)
        Animation.cancel_all(self.scroll, "scroll_y")
        Animation(scroll_y=max(0.0, min(1.0, target)), d=0.35, t="out_quad").start(self.scroll)

    # ----------------------------------------------------- mesures par ligne
    def _set_per_line(self, value):
        if self.score is None or value == self.view.per_line:
            return
        self.view.per_line = self.row["per_line"] = value
        self.per_line.show(value, self.view.usual_count)
        self._follow_system = None
        app().library.update(self.row["id"], per_line=value)

    def _step_per_line(self, step):
        """Une mesure de moins (notes plus grandes) ou de plus ; en automatique, à partir de ce
        qui est affiché."""
        if step > 0 and self.view.full:
            turn = " " + tr("Tournez l'écran pour afficher plus de mesures.")
            self._show_message(tr("Les notes seraient trop petites.")
                               + (turn if Window.height > Window.width else ""))
            self._message_event = Clock.schedule_once(lambda *_: self._show_message(""), 4)
            return
        now = int(self.view.per_line) or self.view.usual_count
        self._set_per_line(max(1, min(MAX_PER_LINE, now + step)))

    def _choose_per_line(self):
        """Choix appliqué aussitôt : la fenêtre, en bas, laisse voir la partition."""
        if self.score is None:
            return
        view, card = modal(tr("Mesures par ligne"))
        view.overlay_color = (0, 0, 0, 0.15)
        view.pos_hint = {"center_x": 0.5, "y": 0.02}
        rows = [Segmented(options=[(0, tr("Automatique"))]),
                Segmented(options=[(n, str(n)) for n in range(1, MAX_PER_LINE + 1)])]

        def chosen(_row, value):
            for row in rows:
                row.value = value
            self._set_per_line(value)

        for row in rows:
            row.value = int(self.view.per_line)
            row.bind(value=chosen)
            card.add_widget(row)
        card.add_widget(primary("OK", view.dismiss))
        view.open()

    # ----------------------------------------------------------------- menu
    def _menu(self):
        if not self.row:
            return
        if self.editor is not None:
            self._finish_edit()
            return
        a = app()
        actions = []
        mscz = a.library.mscz_path(self.row)
        if mscz:
            actions.append((tr("Exporter pour MuseScore"),
                            lambda: self._export(mscz, ".mscz", "application/octet-stream"), True,
                            "export"))
        source = a.library.score_path(self.row)
        if source:
            ext = os.path.splitext(source)[1]
            mime = "application/vnd.recordare.musicxml" if ext == ".mxl" else "application/xml"
            actions.append((tr("Exporter pour un autre logiciel (MusicXML)"),
                            lambda: self._export(source, ext, mime), not mscz, "export"))
        if self.player is not None:
            path, tempo = self.player.audio_path, self.player.audio_tempo
            audio_ext = os.path.splitext(path)[1]
            audio_mime = "audio/ogg" if audio_ext == ".ogg" else "audio/wav"
            actions.append((tr("Exporter l'audio ({format}, tempo {n})", format=audio_ext, n=tempo),
                            lambda: self._export(path, f" - tempo {tempo}{audio_ext}",
                                                 audio_mime), False, "sound"))
        actions.insert(0, (tr("S'entraîner à lire ses notes"), self._drill, True, "notes"))
        if self.score is not None:
            actions.insert(1, (tr("Apprendre ce morceau"),
                               lambda: app().open_library(self.row["id"]), False, "lesson"))
            actions.insert(2, (tr("Imprimer"), lambda: print_score(self.row["id"]), False, "print"))
            actions.insert(3, (tr("Faire une copie"), self._duplicate, False, "copy"))
            if a.library.is_edited(self.row["id"]):
                actions.append((tr("Revenir à la version d'origine"), self._restore, False, "history"))
        actions.append((tr("Renommer"), self._rename, False, "write"))
        actions.append((tr("Supprimer la partition"), self._delete, False, "delete"))
        actions.append((tr("Fermer"), None, False))
        confirm(self.row["title"], tr("Les exports s'ouvrent dans un logiciel de partition sur "
                   "ordinateur."), actions)

    def _drill(self):
        """Exercice de lecture sur les notes de cette partition."""
        drill = extract(self.score) if self.score else None
        if not drill or len(drill.notes) < 4:
            self._show_message(tr("Pas assez de notes en clé de sol ou de fa dans cette partition."))
            return
        hands = [(tr("Main droite, dans l'ordre"), 1), (tr("Main gauche, dans l'ordre"), 2)]
        actions = [(tr("Notes au hasard"), lambda: self._start_drill(0), True, "random")]
        for title, staff in hands:
            if drill.line(staff):
                actions.append((title, lambda staff=staff: self._start_drill(staff), False, "list"))
        actions.append((tr("Annuler"), None, False))
        confirm(tr("S'entraîner sur ce morceau"),
                tr("{n} notes lisibles. Au hasard : les notes du morceau, les plus "
                   "fréquentes plus souvent. Dans l'ordre : on lit la partition page après page, "
                   "comme un déchiffrage.", n=len(drill.notes)), actions)

    def _start_drill(self, order):
        cfg = ExerciseConfig(mode=COUNT, note_count=30, page_size=6, score_id=self.row["id"],
                             score_order=order)
        app().start_exercise(cfg)

    def _title_tapped(self):
        if self.row and self.editor is None:
            self._rename()

    def _rename(self):
        def done(title):
            a = app()
            a.library.rename(self.row["id"], title)
            self.row = a.library.get(self.row["id"])
            self.topbar.title = self.row["title"]
        self.topbar.edit_title(done)

    def _export(self, path, ext, mime):
        name = _safe_filename(self.row["title"]) + ext
        files.save(path, name, mime, self._exported)

    def _exported(self, ok, message):
        if message:
            confirm(tr("Export") if ok else tr("Export impossible"), message, [("OK", None, True)])

    def _delete(self):
        row = self.row

        def do():
            self._release()
            app().library.delete(row["id"])
            app().go_back()

        ask_delete(row, do)


def _safe_filename(title: str) -> str:
    cleaned = "".join(c for c in title if c not in '\\/:*?"<>|\r\n\t').strip()
    return cleaned[:80] or "partition"
