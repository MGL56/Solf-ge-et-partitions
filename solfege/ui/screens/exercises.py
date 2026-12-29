"""Exercices de solfège : tous les exercices, regroupés par ce qu'ils font travailler."""
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label

from ...core.exercise import (
    EAR, MODE_DESCRIPTIONS, MODE_TITLES, MODES, READ, WRITE, WRITE_DESCRIPTIONS, WRITE_MODES,
)
from ...core.i18n import N_, tr
from ...platform.note_input import SCREEN
from .. import theme
from ..answer_input import SUMMARY, ask_input
from ..widgets import Card, GearButton, ModeIcon, Segmented, app
from .base import ScrollScreen, label, section

UNAVAILABLE_IN_WRITE = N_("Pas disponible en écriture.")


class ModeCard(ButtonBehavior, Card):
    def __init__(self, mode, task=READ, icon=None, **kw):
        super().__init__(**kw)
        self.mode = mode
        self.task = task
        self.available = True
        self.target = lambda: app().open_setup(self.mode, self.task)
        self.orientation = "horizontal"
        self.spacing = dp(12)
        self.icon = ModeIcon(kind=icon or mode or "", pos_hint={"center_y": 0.5})
        self.add_widget(self.icon)
        texts = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(4),
                          pos_hint={"center_y": 0.5})
        texts.bind(minimum_height=texts.setter("height"))
        row = BoxLayout(size_hint_y=None, height=dp(24))
        self.title_label = label("", size="16sp", bold=True, height=dp(24))
        row.add_widget(self.title_label)
        self.chevron = Label(text="\u203A", color=theme.FAINT, font_size="24sp",
                             size_hint_x=None, width=dp(20))
        row.add_widget(self.chevron)
        texts.add_widget(row)
        # Hauteur de la description : la plus grande parmi les textes possibles, pour que
        # la page ne bouge pas quand on passe de Lecture à Écriture.
        self.desc_label = Label(text="", font_size="13sp", color=theme.MUTED, halign="left",
                                valign="top", size_hint_y=None)
        self._desc_variants = []
        self.desc_label.bind(width=self._fit_desc, text=self._fit_desc)
        texts.add_widget(self.desc_label)
        self.add_widget(texts)
        if mode is not None:
            self.set_task(task)

    def set_texts(self, title, desc, variants=()):
        self.title_label.text = title
        self._desc_variants = [desc, *variants]
        self.desc_label.text = desc
        self._fit_desc()

    def set_task(self, task):
        """Met à jour la carte pour la lecture ou l'écriture, sans changer sa taille."""
        self.task = task
        available = task != WRITE or self.mode in WRITE_MODES
        variants = [MODE_DESCRIPTIONS[self.mode],
                    WRITE_DESCRIPTIONS.get(self.mode, tr(UNAVAILABLE_IN_WRITE))]
        if not available:
            desc = tr(UNAVAILABLE_IN_WRITE)
        else:
            desc = WRITE_DESCRIPTIONS[self.mode] if task == WRITE else MODE_DESCRIPTIONS[self.mode]
        self.set_texts(MODE_TITLES[self.mode], desc, variants)
        self.available = available
        self.opacity = 1 if available else 0.45
        self.chevron.opacity = 1 if available else 0

    def _fit_desc(self, *_):
        from kivy.core.text import Label as CoreLabel

        lbl = self.desc_label
        lbl.text_size = (lbl.width, None)
        height = 0
        for text in self._desc_variants or [lbl.text]:
            cl = CoreLabel(text=text, font_size=lbl.font_size, text_size=(lbl.width, None),
                           halign="left")
            cl.refresh()
            height = max(height, cl.texture.height)
        lbl.height = height

    def on_touch_down(self, touch):
        if not self.available:
            return False
        return super().on_touch_down(touch)

    def on_press(self):
        self.bg = theme.ACCENT_SOFT

    def on_release(self):
        self.bg = theme.CARD
        self.target()

    def on_touch_up(self, touch):
        self.bg = theme.CARD
        return super().on_touch_up(touch)


def link_card(icon, title, desc, target, **kw):
    """Carte qui ouvre un écran : icône, titre et description."""
    card = ModeCard(None, icon=icon, **kw)
    card.set_texts(title, desc)
    card.target = target
    return card


class ExercisesScreen(ScrollScreen):
    title = "Exercices de solfège"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.gear = GearButton()
        self.gear.bind(on_release=lambda *_: app().go("exercise_options"))
        self.topbar.add_widget(self.gear)
        c = self.content
        c.add_widget(section(tr("Les notes"), "note"))
        self.task_choice = Segmented(options=[(READ, tr("Lecture")), (WRITE, tr("Écriture"))],
                                     value=app().settings_get("home_task", READ))
        self.task_choice.bind(value=lambda _w, v: self._set_task(v))
        c.add_widget(self.task_choice)
        self.path_card = link_card(
            "path", tr("Apprendre les notes"),
            tr("Étape par étape, à partir de notes repères."),
            lambda: app().open_path(self.task_choice.value))
        c.add_widget(self.path_card)
        # Les cartes sont créées une fois pour toutes : passer de Lecture à Écriture ne fait
        # que changer leurs textes (le défilement est grisé en écriture).
        self.mode_cards = [ModeCard(mode, self.task_choice.value) for mode in MODES]
        for card in self.mode_cards:
            c.add_widget(card)

        c.add_widget(section(tr("Rythme et oreille"), "rhythm"))
        c.add_widget(link_card(
            "rhythm", tr("Lecture rythmique"),
            tr("Frappez les rythmes en suivant le métronome."),
            lambda: app().open_rhythm()))
        c.add_widget(link_card(
            "ear", tr("Reconnaître à l'oreille"),
            tr("Retrouvez au clavier la note que vous entendez."),
            lambda: app().open_path(EAR)))

        c.add_widget(section(tr("Au piano"), "piano"))
        self.input_card = link_card(
            "piano", tr("Répondre sur mon piano"), "", lambda: ask_input(self._show_input))
        c.add_widget(self.input_card)
        c.add_widget(link_card(
            "scales", tr("Gammes et arpèges"),
            tr("Avec les doigtés et le métronome."),
            lambda: app().go("scales")))

    def on_pre_enter(self, *_):
        self._show_input()

    def tour_targets(self):
        return {"task": self.task_choice, "path": self.path_card, "modes": self.mode_cards,
                "settings": self.gear, "input": self.input_card}

    def _show_input(self):
        self.input_card.set_texts(
            tr("Répondre sur mon piano"), tr("Au micro ou par câble, sans toucher l'écran. ")
            + SUMMARY[app().settings_get("input", SCREEN)])

    def _set_task(self, task):
        app().settings_set("home_task", task)
        for card in self.mode_cards:
            card.set_task(task)
