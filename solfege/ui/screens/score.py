"""Lecture d'une partition : affichage gravé, curseur qui suit la musique,
export MuseScore / MusicXML.

Le son est l'audio rendu par MuseScore sur le serveur. Chaque tempo est un
rendu distinct : changer le tempo fait rendre une nouvelle version, et la
lecture bascule dessus au même endroit dès qu'elle est prête.

Toucher une note place la lecture à cet endroit.
"""
from __future__ import annotations

import os

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

from ...core import library as lib
from ...core.audio_sync import parse_mpos
from ...core.musicxml import ScoreError
from ...core.playback import build_timeline
from ...platform import files
from .. import theme
from ..player import AudioTrackPlayer
from ..score_view import ScoreView
from ..widgets import (
    AppButton, ChevronButton, LevelBar, Stepper, TopBar, app, ask_text, confirm, primary,
    secondary,
)
from .base import fmt_clock

ZOOMS = (0.75, 0.9, 1.0, 1.2, 1.45, 1.75)


def _icon_button(text, size, on_release):
    b = AppButton(text=text, font_size=size, size_hint=(None, None), size=(dp(44), dp(40)),
                  pos_hint={"center_y": 0.5}, bg=(0, 0, 0, 0), fg=theme.INK)
    b.bind(on_release=lambda *_: on_release())
    return b


class ScoreScreen(Screen):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.row = None
        self.score = None
        self.timeline = None
        self.player = None
        self._follow_system = None
        self._ui_event = None
        self._tempo_event = None
        self._tempo_lock = False

        root = BoxLayout(orientation="vertical")
        self.topbar = TopBar(title="Partition")
        self.topbar.add_widget(_icon_button("A\u2212", "15sp", lambda: self._zoom(-1)))
        self.topbar.add_widget(_icon_button("A+", "17sp", lambda: self._zoom(1)))
        self.topbar.add_widget(_icon_button("\u2022\u2022\u2022", "13sp", self._menu))
        root.add_widget(self.topbar)

        self.scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        self.view = ScoreView()
        self.view.bind(on_seek=self._on_seek)
        self.scroll.add_widget(self.view)
        root.add_widget(self.scroll)

        self.message = Label(text="", color=theme.MUTED, font_size="14sp", size_hint_y=None,
                             height=0, halign="center", valign="middle")
        self.message.bind(size=lambda w, s: setattr(w, "text_size", (s[0] - dp(24), None)))
        root.add_widget(self.message)

        # Barre de lecture, repliable en une seule ligne (Lecture + temps).
        self.bar = BoxLayout(orientation="vertical", size_hint_y=None,
                             padding=(dp(12), dp(4), dp(12), dp(10)), spacing=dp(6))
        self.progress_row = BoxLayout(size_hint_y=None, height=dp(36), spacing=dp(8))
        self.progress = LevelBar(pos_hint={"center_y": 0.5})
        self.time_label = self._time_label()
        self.progress_row.add_widget(self.progress)
        self.progress_row.add_widget(self.time_label)
        collapse = ChevronButton(up=False)
        collapse.bind(on_release=lambda *_: self._set_collapsed(True))
        self.progress_row.add_widget(collapse)
        self.controls = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(8))
        self.controls.add_widget(secondary("Début", self._restart, height=dp(52), size_hint_x=0.55))
        self.play_button = primary("Lecture", self._toggle, height=dp(52))
        self.controls.add_widget(self.play_button)
        self.tempo = Stepper(minimum=20, maximum=240, step=5, value=90, height=dp(52),
                             fmt=lambda v: f"Tempo {int(v)}", size_hint_x=1.6)
        self.tempo.bind(value=self._on_tempo)
        self.controls.add_widget(self.tempo)
        # Version repliée
        self.compact = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(10))
        self.compact_play = primary("Lecture", self._toggle, height=dp(46), size_hint_x=None,
                                    width=dp(120))
        self.compact.add_widget(self.compact_play)
        self.compact_time = self._time_label(width=None)
        self.compact.add_widget(self.compact_time)
        expand = ChevronButton(up=True)
        expand.bind(on_release=lambda *_: self._set_collapsed(False))
        self.compact.add_widget(expand)
        # Remplace les commandes quand l'audio MuseScore n'existe pas encore.
        self.audio_action = primary("Créer le son MuseScore", self._request_audio, height=dp(52))
        self._bar_mode = "controls"  # controls | action | none
        self.collapsed = bool(app().settings_get("score_bar_collapsed", False))
        root.add_widget(self.bar)
        self._layout_bar()
        self.add_widget(root)

    # ------------------------------------------------------------ ouverture
    def open(self, score_id: int):
        a = app()
        self._release()
        self.row = a.library.get(score_id)
        self.topbar.title = self.row["title"] if self.row else "Partition"
        self.score = None
        self.timeline = None
        self.view.score = None
        self.view.page = None
        self.view.height = 0
        try:
            self.score = a.library.load(self.row)
        except (ScoreError, OSError) as exc:
            self._show_message(f"Partition illisible : {exc}")
            return
        self.timeline = build_timeline(self.score)
        self.view.zoom = a.settings_get("score_zoom", 1.0)
        self.view.score = self.score
        self.scroll.scroll_y = 1
        self._follow_system = None
        self._start_sound()

    def library_changed(self):
        """Appelé quand la bibliothèque change (audio MuseScore prêt, échec…)."""
        if self.row is None:
            return
        row = app().library.get(self.row["id"])
        if row is None:
            return
        audio_was = (self.row.get("has_audio"), self.row.get("audio_status"))
        self.row = row
        if (row.get("has_audio"), row.get("audio_status")) == audio_was \
                or self.timeline is None:
            return
        if row.get("audio_status") == lib.FAILED:
            self._audio_failed(app().library.audio_versions(row))
        elif not app().audio_rendering(row["id"]):
            self._show_controls(True)
            self._use_musescore()  # nouvelle version prête (ou autre tempo demandé entre-temps)

    def _show_message(self, text):
        self.message.text = text
        self.message.height = dp(52) if text else 0

    def on_enter(self, *_):
        if self._ui_event is None:
            self._ui_event = Clock.schedule_interval(lambda *_: self._update_ui(), 1 / 20)

    def on_leave(self, *_):
        if self._ui_event is not None:
            self._ui_event.cancel()
            self._ui_event = None
        if self.player:
            self.player.pause()

    def _release(self):
        if self.player is not None:
            self.player.release()
            self.player = None

    # ------------------------------------------------------------------ son
    def _start_sound(self):
        if self.timeline is None:
            return
        self._show_controls(True)
        if not self.score.note_count:
            self._release()
            self._show_message("Aucune note reconnue dans cette partition.")
            return
        base = self.timeline.base_tempo
        tempo = self.row.get("tempo") or round(base)
        self._set_tempo_silently(max(self.tempo.minimum, min(self.tempo.maximum, tempo)))
        self._use_musescore()

    def _set_tempo_silently(self, value):
        self._tempo_lock = True
        self.tempo.value = value
        self._tempo_lock = False

    def _swap_player(self, player):
        """Remplace le lecteur en gardant la position (et la lecture en cours)."""
        position = self.player.position if self.player else 0.0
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
        """Joue la version MuseScore la plus proche du tempo voulu ; fait rendre
        la version exacte par le serveur si elle manque."""
        a = app()
        wanted = int(self.tempo.value)
        versions = a.library.audio_versions(self.row)
        current = getattr(self.player, "version", None)
        if versions:
            chosen = self._nearest_version(versions, wanted)
            if self.player is None or chosen != current:
                ogg, mpos = versions[chosen]
                with open(mpos, "rb") as f:
                    events = parse_mpos(f.read())
                player = AudioTrackPlayer(self.timeline, ogg, events, a.init_audio)
                player.prepare()
                if not player.ready:
                    player.release()
                    self._no_sound("Audio MuseScore illisible sur cet appareil.")
                    return
                player.version = chosen
                player.audio_tempo = round(self.timeline.base_tempo * player.tempo_ratio)
                self._swap_player(player)
            exact = abs(self.player.audio_tempo - wanted) <= 1
        else:
            exact = False
        if exact:
            self._show_message("")
            return
        if not a.omr_configured():
            if versions:
                self._show_message(f"Tempo {self.player.audio_tempo} : configurez le serveur "
                                   "(engrenage de l'écran Partitions) pour changer de tempo.")
            else:
                self._no_sound("Pour écouter la partition, configurez le serveur de "
                               "conversion (engrenage de l'écran Partitions).")
            return
        if self.row.get("audio_status") == lib.FAILED and self.row.get("audio_tempo") == wanted:
            self._audio_failed(versions)
            return
        a.start_audio_render(self.row["id"], wanted)
        self.row = a.library.get(self.row["id"])
        self._show_message(f"MuseScore prépare le son au tempo {wanted}…")
        if not versions:
            self._no_sound(self.message.text)

    def _no_sound(self, message):
        """Pas d'audio jouable : commandes masquées, partition seule."""
        self._release()
        self._show_controls(False, button=False)
        self.view.set_playhead(None, None, ())
        self.progress.value = 0
        self.time_label.text = self.compact_time.text = ""
        self._show_message(message)

    def _nearest_version(self, versions, wanted):
        def actual(key):
            return key if key else round(self.timeline.base_tempo)  # tempo inconnu : écrit
        return min(versions, key=lambda k: abs(actual(k) - wanted))

    def _audio_failed(self, versions):
        self._show_message(f"Échec : {self.row.get('audio_error') or 'erreur inconnue'}")
        if not versions:
            self._release()
            self.audio_action.text = "Réessayer"
            self._show_controls(False, button=True)

    def _show_controls(self, visible, button=False):
        self._bar_mode = "controls" if visible else "action" if button else "none"
        self._layout_bar()

    @staticmethod
    def _time_label(width=dp(78)):
        lbl = Label(text="", color=theme.MUTED, font_size="12sp", halign="left",
                    valign="middle", size_hint_x=None if width else 1, width=width or 100)
        lbl.bind(size=lambda w, s: setattr(w, "text_size", s))
        return lbl

    def _set_collapsed(self, collapsed):
        self.collapsed = collapsed
        app().settings_set("score_bar_collapsed", collapsed)
        self._layout_bar()

    def _layout_bar(self):
        bar = self.bar
        bar.clear_widgets()
        if self._bar_mode == "controls" and self.collapsed:
            bar.padding = (dp(12), dp(6), dp(6), dp(8))
            bar.add_widget(self.compact)
        elif self._bar_mode == "controls":
            bar.padding = (dp(12), dp(2), dp(6), dp(10))
            bar.add_widget(self.progress_row)
            bar.add_widget(self.controls)
        elif self._bar_mode == "action":
            bar.padding = (dp(12), dp(6), dp(12), dp(10))
            bar.add_widget(self.audio_action)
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
        if self.player:
            self.player.toggle()

    def _restart(self):
        if self.player:
            self.player.seek(0)
            self.scroll.scroll_y = 1
            self._follow_system = None
            self._update_ui()

    def _on_playing(self, player, playing):
        self.play_button.text = self.compact_play.text = "Pause" if playing else "Lecture"

    def _on_tempo(self, _w, value):
        if getattr(self, "_tempo_lock", False) or self.timeline is None or not self.row:
            return
        app().library.update(self.row["id"], tempo=int(value))
        self.row["tempo"] = int(value)
        # On attend que le réglage se stabilise avant de changer de version.
        if self._tempo_event is not None:
            self._tempo_event.cancel()
        self._tempo_event = Clock.schedule_once(lambda *_: self._use_musescore(), 1.0)
        if not app().library.audio_versions(self.row).get(int(value)):
            self._show_message(f"Tempo {int(value)} : son MuseScore demandé dans un instant…")

    def _on_seek(self, _view, measure, onset):
        if not self.player:
            return
        self.player.seek(self.timeline.time_of(measure, onset))
        self._update_ui()

    def _update_ui(self):
        p = self.player
        if p is None or self.timeline is None:
            return
        duration = self.timeline.duration
        self.progress.value = p.position / duration if duration else 0
        now, total = p.clock()
        self.time_label.text = self.compact_time.text = f"{fmt_clock(now)} / {fmt_clock(total)}"
        current = self.timeline.slice_at(p.position)
        at_start = p.position <= 1e-6 and not p.playing
        if current is None or at_start:
            self.view.set_playhead(None, None, ())
            return
        self.view.set_playhead(current.measure, current.onset, self.timeline.sounding(p.position))
        if p.playing:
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

    def _zoom(self, step):
        current = self.view.zoom
        index = min(range(len(ZOOMS)), key=lambda i: abs(ZOOMS[i] - current))
        index = max(0, min(len(ZOOMS) - 1, index + step))
        self.view.zoom = ZOOMS[index]
        self._follow_system = None
        app().settings_set("score_zoom", ZOOMS[index])

    # ----------------------------------------------------------------- menu
    def _menu(self):
        if not self.row:
            return
        a = app()
        actions = []
        mscz = a.library.mscz_path(self.row)
        if mscz:
            actions.append(("Exporter pour MuseScore (.mscz)",
                            lambda: self._export(mscz, ".mscz", "application/octet-stream"), True))
        source = a.library.score_path(self.row)
        if source:
            ext = os.path.splitext(source)[1]
            mime = "application/vnd.recordare.musicxml" if ext == ".mxl" else "application/xml"
            actions.append((f"Exporter en MusicXML ({ext})",
                            lambda: self._export(source, ext, mime), not mscz))
        if self.player is not None:
            path, tempo = self.player.audio_path, self.player.audio_tempo
            actions.append((f"Exporter l'audio MuseScore (.ogg, tempo {tempo})",
                            lambda: self._export(path, f" - tempo {tempo}.ogg", "audio/ogg"),
                            False))
        actions.append(("Renommer", self._rename, False))
        actions.append(("Supprimer la partition", self._delete, False))
        actions.append(("Fermer", None, False))
        confirm(self.row["title"], "MuseScore ouvre les deux formats ; le .mscz garde la mise "
                "en page de la conversion.", actions)

    def _rename(self):
        def done(title):
            a = app()
            a.library.rename(self.row["id"], title)
            self.row = a.library.get(self.row["id"])
            self.topbar.title = self.row["title"]
        ask_text("Renommer", None, self.row["title"], done)

    def _export(self, path, ext, mime):
        name = _safe_filename(self.row["title"]) + ext
        files.save(path, name, mime, self._exported)

    def _exported(self, ok, message):
        if message:
            confirm("Export" if ok else "Export impossible", message, [("OK", None, True)])

    def _delete(self):
        row = self.row

        def do():
            self._release()
            app().library.delete(row["id"])
            app().go_back()

        confirm("Supprimer la partition ?", f"« {row['title']} » sera retirée de ce téléphone.",
                [("Supprimer", do, True), ("Annuler", None, False)])


def _safe_filename(title: str) -> str:
    cleaned = "".join(c for c in title if c not in '\\/:*?"<>|\r\n\t').strip()
    return cleaned[:80] or "partition"
