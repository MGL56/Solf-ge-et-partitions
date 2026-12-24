from datetime import date

from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

from ...core import planning
from ...core.exercise import (
    EAR, MODE_DESCRIPTIONS, MODE_TITLES, MODES, READ, WRITE, WRITE_DESCRIPTIONS, WRITE_MODES,
)
from .. import theme
from ..widgets import Card, DotRow, LevelBar, ModeIcon, Segmented, app, primary, secondary
from .daily import current_session
from .base import french_date, label, section

STATUS_STYLE = {
    planning.DONE: (theme.GOOD, theme.GOOD),
    planning.EXTRA: (theme.GOOD_SOFT, theme.GOOD),
    planning.PARTIAL: (theme.with_alpha(theme.WARN, 0.25), theme.WARN),
    planning.MISSED: (theme.BAD_SOFT, theme.BAD),
    planning.PENDING: (theme.CARD, theme.ACCENT),
    planning.REST: (theme.PAPER, theme.BORDER),
}


UNAVAILABLE_IN_WRITE = "Pas disponible en écriture."


def week_dots(statuses):
    return [(*STATUS_STYLE[s], planning.DAY_LETTERS[i]) for i, s in enumerate(statuses)]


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
                    WRITE_DESCRIPTIONS.get(self.mode, UNAVAILABLE_IN_WRITE)]
        if not available:
            desc = UNAVAILABLE_IN_WRITE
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


class NavTile(ButtonBehavior, Card):
    """Tuile de navigation : icône au-dessus d'un court libellé."""

    def __init__(self, icon, text, screen, **kw):
        kw.setdefault("padding", (dp(4), dp(12), dp(4), dp(8)))
        kw.setdefault("spacing", dp(6))
        super().__init__(**kw)
        self.screen = screen
        self.add_widget(ModeIcon(kind=icon, pos_hint={"center_x": 0.5}))
        self.add_widget(label(text, size="13sp", halign="center", height=dp(20)))
        self.bind(state=self._update_bg)

    def _update_bg(self, *_):
        self.bg = theme.ACCENT_SOFT if self.state == "down" else theme.CARD

    def on_release(self):
        app().go(self.screen)


class HomeScreen(Screen):
    def __init__(self, **kw):
        super().__init__(**kw)
        scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        c = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(12),
                      padding=(dp(16), dp(18), dp(16), dp(24)))
        c.bind(minimum_height=c.setter("height"))
        scroll.add_widget(c)
        self.add_widget(scroll)

        self.date_label = label("", size="13sp", color=theme.MUTED)
        c.add_widget(self.date_label)
        c.add_widget(label("Lecture de notes", size="28sp", bold=True))

        scores_card = ModeCard(None, icon="score")
        scores_card.set_texts("Partitions : lire et écouter",
                              "Importez une partition en PDF : elle est convertie puis "
                              "jouée, avec un curseur qui suit la musique.")
        scores_card.target = lambda: app().go("library")
        c.add_widget(scores_card)
        pieces_card = ModeCard(None, icon="count")
        pieces_card.set_texts("Apprendre une partition",
                              "Passage par passage : main gauche, main droite, puis ensemble.")
        pieces_card.target = lambda: app().go("pieces")
        c.add_widget(pieces_card)

        # Objectif du jour et semaine
        self.goal_card = Card()
        head = BoxLayout(size_hint_y=None, height=dp(26))
        head.add_widget(label("Aujourd'hui", size="16sp", bold=True, height=dp(26)))
        self.goal_value = label("", size="15sp", color=theme.MUTED, halign="right", height=dp(26))
        head.add_widget(self.goal_value)
        self.goal_card.add_widget(head)
        self.goal_bar = LevelBar()
        self.goal_card.add_widget(self.goal_bar)
        self.week = DotRow()
        self.goal_card.add_widget(self.week)
        self.week_text = label("", size="13sp", color=theme.MUTED)
        self.goal_card.add_widget(self.week_text)
        self.daily_button = primary("", lambda: app().go("daily"), height=dp(48))
        self.goal_card.add_widget(self.daily_button)
        self.plan_button = secondary("Définir mon planning", lambda: app().go("plan"), height=dp(42))
        c.add_widget(self.goal_card)

        c.add_widget(section("Exercices"))
        self.task_choice = Segmented(options=[(READ, "Lecture"), (WRITE, "Écriture")],
                                     value=app().settings_get("home_task", READ))
        self.task_choice.bind(value=lambda _w, v: self._fill_cards(v))
        c.add_widget(self.task_choice)
        self.cards = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(12))
        self.cards.bind(minimum_height=self.cards.setter("height"))
        c.add_widget(self.cards)
        path_card = ModeCard(None, icon="path")
        path_card.set_texts("Parcours par notes repères",
                            "Apprenez les notes pas à pas : des repères d'abord, puis leurs "
                            "voisines. Chaque niveau se débloque quand le précédent est maîtrisé.")
        path_card.target = lambda: app().open_path(self.task_choice.value)
        self.cards.add_widget(path_card)
        ear_card = ModeCard(None, icon="path")
        ear_card.set_texts("Parcours à l'oreille",
                           "Reconnaissez une note jouée après le Do : trois notes d'abord, puis "
                           "toute la gamme et les touches noires.")
        ear_card.target = lambda: app().open_path(EAR)
        self.cards.add_widget(ear_card)
        rhythm_card = ModeCard(None, icon="tempo")
        rhythm_card.set_texts("Lecture rythmique",
                              "Frappez les rythmes en mesure, sur le métronome : noires, "
                              "blanches, croches, notes pointées et silences.")
        rhythm_card.target = lambda: app().open_rhythm()
        self.cards.add_widget(rhythm_card)
        scales_card = ModeCard(None, icon="path")
        scales_card.set_texts("Gammes et arpèges",
                              "Au piano, avec les doigtés de chaque main et le métronome. Une "
                              "gamme est proposée chaque jour.")
        scales_card.target = lambda: app().go("scales")
        self.cards.add_widget(scales_card)
        # Les cartes sont créées une fois pour toutes : passer de Lecture à Écriture ne fait
        # que changer leurs textes (le défilement est grisé en écriture).
        self.mode_cards = [ModeCard(mode, READ) for mode in MODES]
        for card in self.mode_cards:
            self.cards.add_widget(card)
        self._fill_cards(self.task_choice.value)

        nav = GridLayout(cols=3, spacing=dp(8), size_hint_y=None)
        nav.bind(minimum_height=nav.setter("height"))
        nav.add_widget(NavTile("stats", "Statistiques", "stats"))
        nav.add_widget(NavTile("plan", "Planning", "plan"))
        nav.add_widget(NavTile("settings", "Réglages", "settings"))
        c.add_widget(section("Suivi"))
        c.add_widget(nav)

        help_card = ModeCard(None, icon="help")
        help_card.set_texts("Aide : les notes sur la portée",
                            "Toutes les notes sur plusieurs octaves, en clé de sol et de fa, "
                            "et des repères pour les retenir.")
        help_card.target = lambda: app().go("help")
        c.add_widget(section("Aide"))
        c.add_widget(help_card)

    def _fill_cards(self, task):
        app().settings_set("home_task", task)
        for card in self.mode_cards:
            card.set_task(task)

    def on_pre_enter(self, *_):
        self.refresh()

    def refresh(self):
        a = app()
        a.daily_index = None
        session = current_session()
        if session is None:
            self.daily_button.text = f"Séance guidée · {a.settings_get('daily_minutes', 15)} min"
        else:
            left = sum(1 for s in session["steps"] if not s["done"])
            self.daily_button.text = (f"Continuer la séance · {left} étape{'s' if left > 1 else ''}"
                                      if left else "Séance du jour terminée")
        today = date.today()
        self.date_label.text = french_date(today)
        plan = a.plan
        minutes = a.storage.minutes_by_day()
        done = minutes.get(today.isoformat(), 0.0)
        goal = plan.goal_minutes
        self.goal_value.text = f"{done:.0f} / {goal} min"
        self.goal_bar.value = done / goal if goal else 0
        self.goal_bar.color = theme.GOOD if done >= goal else theme.ACCENT

        statuses = planning.week_statuses(plan, minutes, today)
        self.week.dots = week_dots(statuses)
        planned = sum(plan.days)
        achieved = sum(1 for i, s in enumerate(statuses) if s == planning.DONE)
        streak = planning.streak(plan, minutes, today)
        parts = [f"Cette semaine : {achieved}/{planned} séances prévues faites"]
        if streak:
            parts.append(f"série de {streak} séance{'s' if streak > 1 else ''} respectée{'s' if streak > 1 else ''}")
        if done >= goal:
            parts.insert(0, "Objectif du jour atteint")
        self.week_text.text = " · ".join(parts)
        if self.plan_button.parent:
            self.goal_card.remove_widget(self.plan_button)
        if not plan.enabled:
            self.goal_card.add_widget(self.plan_button)
