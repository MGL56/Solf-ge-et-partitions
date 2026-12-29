"""Essai du micro ou du clavier MIDI : affiche les notes entendues."""
from kivy.clock import Clock

from ...core.i18n import Table, tr
from ...core.notes import Note
from ...platform.note_input import MIC, MIDI, SCREEN, SOURCES, midi_to_key
from .. import theme
from ..widgets import Card, LevelBar, Segmented, app
from .base import ScrollScreen, label, section

HISTORY = 12  # dernières notes gardées à l'écran
FULL_LEVEL = 0.2  # niveau du micro (moyenne quadratique) qui remplit la barre

HELP = Table({
    MIC: "Posez le téléphone près du piano et jouez une note à la fois, du grave à l'aigu, puis "
         "plusieurs fois la même. Les accords ne sont pas reconnus.",
    MIDI: "Branchez le piano au téléphone en USB (adaptateur USB-OTG si besoin), puis jouez.",
})


class InputTestScreen(ScrollScreen):
    title = "Test micro / MIDI"
    _event = None

    def on_pre_enter(self, *_):
        a = app()
        c = self.content
        c.clear_widgets()
        saved = a.settings_get("input", SCREEN)

        card = Card()
        source = Segmented(options=[(s, SOURCES[s]) for s in (MIC, MIDI)],
                           value=MIC if saved == SCREEN else saved,
                           icons={MIC: "mic", MIDI: "cable"})
        source.bind(value=lambda _w, v: self._listen(v))
        card.add_widget(source)
        self.help = label("", size="13sp", color=theme.MUTED)
        card.add_widget(self.help)
        self.status = label("", size="14sp")
        card.add_widget(self.status)
        c.add_widget(card)

        card = Card()
        card.add_widget(section(tr("Note entendue"), "mic"))
        self.note = label("–", size="56sp", bold=True, halign="center")
        card.add_widget(self.note)
        self.bar = LevelBar()
        card.add_widget(self.bar)
        card.add_widget(section(tr("Dernières notes"), "history"))
        self.last = label("", size="16sp")
        card.add_widget(self.last)
        c.add_widget(card)

        self._listen(source.value)
        self._event = Clock.schedule_interval(self._tick, 1 / 30)

    def on_leave(self, *_):
        if self._event is not None:
            self._event.cancel()
            self._event = None
        app().note_input.stop()

    def _listen(self, source):
        self.heard = []
        self.note.text, self.last.text, self.status.text = "–", "", ""
        self.help.text = HELP[source]
        self.bar.opacity = 1 if source == MIC else 0
        app().note_input.start(source, on_status=lambda msg: setattr(self.status, "text", msg))

    def _tick(self, _dt):
        a = app()
        self.bar.value = min(1.0, a.note_input.level() / FULL_LEVEL)
        for midi in a.note_input.poll():
            self.heard = (self.heard + [Note(*midi_to_key(midi)).label(a.naming)])[-HISTORY:]
            self.note.text = self.heard[-1]
            self.last.text = "  ".join(self.heard)
