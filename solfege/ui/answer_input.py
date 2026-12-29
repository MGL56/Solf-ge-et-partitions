"""Choix de l'instrument qui répond aux exercices : l'écran, le micro ou un clavier MIDI.

Le même réglage (``input``) se change dans Réglages, sur la liste des exercices et juste avant
de commencer un exercice.
"""
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from ..core.exercise import CHORDS, EAR, INTERVALS, NOTES
from ..core.i18n import Table, tr
from ..platform.note_input import MIC, MIDI, SCREEN
from . import theme
from .practice import modal
from .screens.base import label
from .widgets import Segmented, app, primary, secondary

TITLES = Table({SCREEN: "Écran", MIC: "Micro", MIDI: "Câble MIDI"})
ICONS = {SCREEN: "phone", MIC: "mic", MIDI: "cable"}
SUMMARY = Table({SCREEN: "Pour l'instant, vous répondez sur le clavier de l'écran.",
           MIC: "Le micro écoute votre piano.",
           MIDI: "Votre piano répond par le câble MIDI."})
HELP = Table({
    SCREEN: "On répond sur le clavier de l'écran.",
    MIDI: "Branchez un clavier MIDI (câble USB-OTG) : les notes jouées répondent, y compris "
          "en lecture rythmique. Le son de l'appli est coupé, votre clavier sonne déjà.",
    MIC: "Posez le téléphone près du piano, dans un endroit calme : la note jouée est reconnue "
         "au son. Pas pour l'oreille ni le rythme.",
})
MIC_HELP = Table({
    EAR: "Pas de micro à l'oreille : il entendrait la note jouée par l'appli. Répondez à l'écran.",
    INTERVALS: "Jouez les deux notes à la hauteur écrite, ensemble ou l'une après l'autre. Le "
               "micro ne signale pas les fausses notes.",
    CHORDS: "Jouez les notes à la hauteur écrite, ensemble ou l'une après l'autre. Le micro ne "
            "signale pas les fausses notes.",
})


def source_help(source, content=NOTES):
    return MIC_HELP.get(content, HELP[MIC]) if source == MIC else HELP[source]


class InputChoice(BoxLayout):
    """Écran, micro ou MIDI, avec une ligne d'explication (selon le contenu de l'exercice)."""

    def __init__(self, content=NOTES, **kw):
        super().__init__(orientation="vertical", size_hint_y=None, spacing=dp(8), **kw)
        self.bind(minimum_height=self.setter("height"))
        a = app()
        self.answer_content = content
        self.choice = Segmented(options=list(TITLES.items()), icons=ICONS, above=True,
                                value=a.settings_get("input", SCREEN))
        self.info = label(source_help(self.choice.value, content), size="13sp", color=theme.MUTED)
        self.choice.bind(value=self._choose)
        self.add_widget(self.choice)
        self.add_widget(self.info)

    def _choose(self, _w, value):
        a = app()
        a.settings_set("input", value)
        self.info.text = source_help(value, self.answer_content)
        if value == MIC:  # demande la permission tout de suite, pas en plein exercice
            a.note_input.request_mic_permission(self._permission)

    def _permission(self, granted, message):
        if not granted and self.choice.value == MIC:
            self.info.text = message


def ask_input(on_close=None):
    """Fenêtre « Répondre avec », avec l'essai du micro ou du clavier."""
    view, card = modal(tr("Répondre avec"))

    def test():
        view.dismiss()
        app().go("input_test")

    card.add_widget(InputChoice())
    card.add_widget(secondary(tr("Tester le micro ou le clavier MIDI"), test, icon="connect"))
    card.add_widget(primary("OK", view.dismiss))
    if on_close:
        view.bind(on_dismiss=lambda *_: on_close())
    view.open()
