"""Apprendre un morceau : passages d'un morceau, travail d'un passage. La liste des morceaux est
dans library.py."""
import threading
import time
from datetime import date
from math import ceil

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.graphics import Color, Ellipse, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from ...core import pedal as damper
from ...core import practice
from ...core.audio_sync import parse_mpos
from ...core.i18n import N_, Table, labelled, lower_first, tr, trn, upper_first
from ...core.listening import DEFAULT_DELAY, PlayJudge, match_window
from ...core.pieces import (
    AT_TEMPO, BOTH, COUNT_IN, COUNT_S, HAND_SHORT, HAND_TITLES, LEARNING, LEFT, NEW, RIGHT, START_RATIO, STATUS_TITLES,
    Notebook, PassageClock, excerpt, hand_measures, is_due, listen_segments, next_status, next_track,
    progress, timeline_place, written_tempo,
)
from ...core.playback import build_timeline, measure_order
from ...core.print_score import READY_TITLE, to_html
from ...platform import printing
from ...platform.note_input import MIC, MIDI, SCREEN
from .. import theme
from ..player import AudioTrackPlayer, phone_player, phone_renderer
from ..practice import PracticeScreen, modal
from ..score_view import ScoreView
from ..widgets import (
    Card, GearButton, LevelBar, ModeIcon, Segmented, Stepper, app, confirm, primary, secondary,
)
from .base import ScrollScreen, label, section

STATUS_COLORS = {NEW: "BORDER", LEARNING: "ACCENT", AT_TEMPO: "GOOD"}  # noms du thème
HAND_COLORS = {LEFT: "BLUE", RIGHT: "WARN", BOTH: "PLUM"}
BAR_GAP = dp(10)  # entre les barres des mains
PASSAGE_WIDTH = dp(70)  # colonne des mesures, dans un morceau déplié
SIZES = (4, 8, 16)
LISTEN_TITLES = Table({MIC: "Micro", MIDI: "Clavier MIDI", SCREEN: "Sans écoute"})
LISTEN_HELP = Table({
    MIC: "Posez le téléphone près du piano. Le métronome se tait après le compte à rebours, "
         "pour ne pas être entendu avec le piano.",
    MIDI: "Reliez le piano au téléphone par un câble USB. Les notes sont reconnues exactement, "
          "accords compris.",
    SCREEN: "La barre avance au tempo, sans vérifier les notes.",
})
LISTEN_LAG = {MIC: 0.35, MIDI: 0.05}  # s entre la note jouée et son signalement


def measure_number(score, index):
    """Numéro imprimé sur la partition (une anacrouse décale la numérotation)."""
    measures = score.parts[0].measures if score and score.parts else []
    return (measures[index].number if index < len(measures) else "") or str(index + 1)


def passage_title(passage, score):
    first, last = (measure_number(score, passage[k]) for k in ("first", "last"))
    text = tr("Mesure {n}", n=first) if first == last else tr("Mesures {first} à {last}", first=first, last=last)
    return f"{passage['name']} ({lower_first(text)})" if passage["name"] else text


def plain_passage_title(passage, score):
    """Même titre, pour le milieu d'une phrase."""
    title = passage_title(passage, score)
    return title if passage["name"] else lower_first(title)


def open_book():
    """Carnet, avec les mesures de chaque main pour les morceaux ajoutés avant ce suivi."""
    book = Notebook(app().storage)
    for piece in book.pieces():
        if piece["hands"] is None:
            score = app().load_score(piece["score_id"])
            if score is not None:
                book.set_hands(piece["score_id"], hand_measures(score))
    return book


def by_hand(tracks):
    """``{main: [passages]}``, dans l'ordre gauche, droite, ensemble."""
    out = {}
    for t in tracks:
        out.setdefault(t["hand"], []).append(t)
    return out


class TapCard(ButtonBehavior, Card):
    """Carte entièrement touchable."""

    def __init__(self, on_tap, **kw):
        super().__init__(**kw)
        self._on_tap = on_tap
        self.bind(state=self._update_bg)

    def _update_bg(self, *_):
        self.bg = theme.ACCENT_SOFT if self.state == "down" else theme.CARD

    def on_release(self):
        self._on_tap()


class StatusDot(Widget):
    """Avancement d'un passage : le disque se remplit avec le tempo (``share`` de 0 à 1) et
    devient vert une fois au tempo."""

    def __init__(self, status, share=0.0, **kw):
        kw.setdefault("size_hint", (None, None))
        kw.setdefault("size", (dp(24), dp(24)))
        kw.setdefault("pos_hint", {"center_y": 0.5})
        super().__init__(**kw)
        self.status = status
        self.share = 1.0 if status == AT_TEMPO else 0.0 if status == NEW else min(0.95, share)
        self.bind(pos=self._draw, size=self._draw)

    def _draw(self, *_):
        self.canvas.clear()
        with self.canvas:
            Color(*theme.BORDER)
            Ellipse(pos=self.pos, size=self.size)
            if self.share:
                Color(*theme.named(STATUS_COLORS[self.status]))
                Ellipse(pos=self.pos, size=self.size, angle_start=0, angle_end=360 * self.share)


def text_column(*labels):
    col = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(3),
                    pos_hint={"center_y": 0.5})
    col.bind(minimum_height=col.setter("height"))
    for w in labels:
        col.add_widget(w)
    return col


def chevron():
    return Label(text="\u203A", color=theme.FAINT, font_size="24sp", size_hint=(None, None),
                 size=(dp(20), dp(24)), pos_hint={"center_y": 0.5})


class HandLabel(BoxLayout):
    """Nom d'une main, précédé de la couleur de ses barres."""

    def __init__(self, hand, titles=HAND_TITLES, **kw):
        super().__init__(spacing=dp(6), **kw)
        self.color = theme.named(HAND_COLORS[hand])
        self.dot = Widget(size_hint_x=None, width=dp(8))
        self.dot.bind(pos=self._draw, size=self._draw)
        self.add_widget(self.dot)
        self.add_widget(label(titles[hand], size="12sp", color=theme.MUTED, height=dp(20),
                              shorten=True, shorten_from="right"))

    def _draw(self, dot, *_):
        dot.canvas.clear()
        with dot.canvas:
            Color(*self.color)
            Ellipse(pos=(dot.x, dot.center_y - dp(4)), size=(dp(8), dp(8)))


def hands_legend():
    """Noms des mains, écrits une seule fois au-dessus des morceaux. Chacun est aligné sur sa
    barre dans les cartes (mêmes marges que ``Card`` et ``progress_bars``)."""
    line = BoxLayout(size_hint_y=None, height=dp(20), padding=(dp(16), 0), spacing=BAR_GAP)
    for hand in HAND_COLORS:
        line.add_widget(HandLabel(hand))
    return line


def progress_bars(tracks, target, gap=BAR_GAP):
    """Avancement du morceau : une barre par main, côte à côte, chacune de sa couleur."""
    line = BoxLayout(size_hint_y=None, height=dp(8), spacing=gap)
    for hand, rows in by_hand(tracks).items():
        line.add_widget(LevelBar(value=progress(rows, target), color=theme.named(HAND_COLORS[hand])))
    return line


class PassageCell(ButtonBehavior, BoxLayout):
    """Case touchable d'un passage : ses mesures (``framed`` faux), ou l'avancement d'une main dans
    un cadre. ``now`` : ce que lance le bouton principal, mis en valeur."""

    def __init__(self, content, on_tap, framed=True, now=False, **kw):
        super().__init__(padding=(dp(9), 0) if framed else 0, **kw)
        self.framed = framed
        self.now = now
        self._on_tap = on_tap
        self.add_widget(content)
        self.bind(pos=self._draw, size=self._draw, state=self._draw)

    def _draw(self, *_):
        self.canvas.before.clear()
        box = (self.x, self.y + dp(3), self.width, self.height - dp(6))
        with self.canvas.before:
            if self.now or self.state == "down":
                Color(*theme.ACCENT_SOFT)
                RoundedRectangle(pos=box[:2], size=box[2:], radius=[dp(9)])
            if self.framed:
                Color(*(theme.ACCENT if self.now else theme.BORDER))
                Line(rounded_rectangle=(*box, dp(9)), width=dp(0.8 if self.now else 0.5))

    def on_release(self):
        self._on_tap()


class PassageLine(BoxLayout):
    """Passage d'un morceau déplié : ses mesures, puis une case par main."""

    def __init__(self, **kw):
        super().__init__(spacing=dp(6), size_hint_y=None, height=dp(44), **kw)

    def on_touch_down(self, touch):
        # À côté des cases (main qui n'a rien à jouer), un appui ne replie pas la carte.
        return super().on_touch_down(touch) or self.collide_point(*touch.pos)


def passage_lines(tracks, target, score, now, today):
    """Détail d'un morceau : une ligne par passage, une colonne par main, nommée une seule fois."""
    col = BoxLayout(orientation="vertical", size_hint_y=None)
    col.bind(minimum_height=col.setter("height"))
    hands = list(by_hand(tracks))
    head = BoxLayout(size_hint_y=None, height=dp(24), spacing=dp(6))
    head.add_widget(label(tr("Mesures"), size="12sp", color=theme.MUTED, height=dp(20),
                          size_hint_x=None, width=PASSAGE_WIDTH))
    for hand in hands:
        head.add_widget(HandLabel(hand, HAND_SHORT, size_hint_y=None, height=dp(20)))
    col.add_widget(head)
    passages = {}
    for t in tracks:
        passages.setdefault(t["id"], {})[t["hand"]] = t
    for rows in passages.values():
        passage = next(iter(rows.values()))
        first, last = (measure_number(score, passage[k]) for k in ("first", "last"))
        text = passage["name"] or (first if first == last else
                                   tr("{first} à {last}", first=first, last=last))
        chosen = next_track(list(rows.values()), today)
        if chosen is None:  # rien à jouer
            continue

        def start(t):
            return lambda: app().open_passage(t["id"], t["hand"])

        here = bool(now) and now["id"] == chosen["id"]
        line = PassageLine()
        line.add_widget(PassageCell(
            label(text, size="14sp", bold=here, height=dp(44), shorten=True, shorten_from="right"),
            start(chosen), framed=False, size_hint_x=None, width=PASSAGE_WIDTH))
        for hand in hands:
            t = rows.get(hand)
            line.add_widget(Widget() if t is None or t["silent"] else PassageCell(
                LevelBar(value=progress([t], target), color=theme.named(HAND_COLORS[hand]),
                         pos_hint={"center_y": 0.5}),
                start(t), now=here and now["hand"] == hand))
        col.add_widget(line)
    return col


def ask_split(score_id, on_done):
    """Choix de la longueur des passages, puis (re)création du découpage."""
    score = app().load_score(score_id)
    if score is None or not score.note_count:
        confirm(tr("Partition illisible"), tr("Ce morceau ne peut pas être découpé."), [("OK", None, True)])
        return

    def create(size):
        book = Notebook(app().storage)
        book.create(score_id, score.measure_count, size, written_tempo(score))
        book.set_hands(score_id, hand_measures(score))
        on_done()

    confirm(tr("Découper en passages"), tr("Ce morceau compte {measures}. "
               "Des passages courts s'apprennent plus vite ; chacun reste modifiable.", measures=trn("{n} mesure", "{n} mesures", score.measure_count)),
            [(tr("{size} mesures par passage", size=size), lambda s=size: create(s), size == SIZES[0])
             for size in SIZES] + [(tr("Annuler"), None, False)])


def ask_source():
    """Choix de l'écoute du piano pendant le travail d'un passage."""
    a = app()
    view, card = modal(tr("Écouter mon piano"))
    choice = Segmented(options=list(LISTEN_TITLES.items()), value=a.settings_get("piece_input", MIC))
    info = label(LISTEN_HELP[choice.value], size="14sp", color=theme.MUTED)

    def choose(_w, value):
        a.settings_set("piece_input", value)
        info.text = LISTEN_HELP[value]

    choice.bind(value=choose)
    card.add_widget(choice)
    card.add_widget(info)
    card.add_widget(primary("OK", view.dismiss))
    view.open()


RATING_ICONS = {practice.HARD: "hard", practice.GOOD: "medium", practice.EASY: "easy"}


class ChoiceCard(ButtonBehavior, Card):
    """Choix d'une fenêtre : icône, titre et ligne de détail."""

    def __init__(self, icon, title, detail, on_choose, **kw):
        super().__init__(orientation="horizontal", spacing=dp(12), padding=dp(12), **kw)
        self.on_choose = on_choose
        self.add_widget(ModeIcon(kind=icon, pos_hint={"center_y": 0.5}))
        self.add_widget(text_column(label(title, size="16sp", bold=True),
                                    label(detail, size="13sp", color=theme.MUTED)))

    def on_press(self):
        self.bg = theme.ACCENT_SOFT

    def on_release(self):
        self.on_choose()

    def on_touch_up(self, touch):
        self.bg = theme.CARD
        return super().on_touch_up(touch)


def choose(title, choices):
    """Fenêtre de choix. ``choices`` : ``(icône, titre, détail, action)``."""
    view, card = modal(title)

    def pick(action):
        view.dismiss()
        action()

    for icon, name, detail, action in choices:
        card.add_widget(ChoiceCard(icon, name, detail, lambda action=action: pick(action)))
    card.add_widget(secondary(tr("Annuler"), view.dismiss))
    view.open()


def learn(score_id):
    """Ouvre les passages du morceau, après l'avoir découpé la première fois."""
    a = app()
    if Notebook(a.storage).piece(score_id):
        a.open_notebook(score_id)
    else:
        ask_split(score_id, lambda: a.open_notebook(score_id))


def play_piece(score_id):
    """Joue tout le morceau au piano, sans passages ni suivi d'apprentissage."""
    if not app().open_piece(score_id):
        confirm(tr("Partition illisible"), tr("Ce morceau ne peut pas être joué."), [("OK", None, True)])


def print_score(score_id):
    """Imprime une partition de la bibliothèque, sous le nom qu'elle y porte."""
    a = app()
    row, score = a.library.get(score_id), a.load_score(score_id)
    if row is None or score is None or not score.measure_count:
        confirm(tr("Impression impossible"), tr("Cette partition est vide ou illisible."),
                [("OK", None, True)])
        return
    title = row["title"]
    wait = confirm(tr("Impression"), tr("Préparation des pages…"), [])

    def done(error):
        wait.dismiss()
        if error:
            confirm(tr("Impression impossible"), error, [("OK", None, True)])

    printing.print_html(lambda: to_html(score, title), title, READY_TITLE, done)


def choose_use(title, find, composed=None):
    """« Écouter », « Jouer », « Apprendre » ou « Imprimer ». ``find`` donne l'identifiant de la partition, ou ``None``
    si elle ne peut pas être ouverte ; ``composed`` est celui d'une partition écrite dans l'appli."""
    def then(action):
        score_id = find()
        if score_id is not None:
            action(score_id)

    choices = [
        ("score", tr("Écouter"), tr("La partition défile et l'appli la joue"),
         lambda: then(app().open_score)),
        ("piano", tr("Jouer"), tr("Tout le morceau, au piano, sans l'apprendre"),
         lambda: then(play_piece)),
        ("lesson", tr("Apprendre"), tr("Passage par passage, une main puis l'autre"),
         lambda: then(learn)),
    ]
    if composed is not None:
        choices.append(("write", tr("Continuer à écrire"), tr("Ajouter ou corriger des notes"),
                        lambda: app().continue_composition(composed)))
    choices.append(("print", tr("Imprimer"), tr("Sur papier, ou dans un fichier PDF"),
                    lambda: then(print_score)))
    choose(title, choices)


class NotebookScreen(ScrollScreen):
    """Passages d'un morceau à travailler, main par main. L'engrenage affiche à la place les réglages du
    morceau : tempo visé, découpage, retrait."""

    title = "Apprendre un morceau"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.score_id = None
        self.score = None
        self.hand = None  # rubrique affichée ; None : celle à travailler maintenant
        self.settings = False
        self._tour = {}
        self.gear = GearButton()
        self.gear.bind(on_release=lambda *_: self._show_settings(True))
        self.topbar.add_widget(self.gear)

    def open(self, score_id):
        self.score_id = score_id
        self.hand = None
        self.settings = False
        self.scroll.scroll_y = 1

    def on_pre_enter(self, *_):
        self.refresh()

    def refresh(self):
        a = app()
        c = self.content
        c.clear_widgets()
        self._tour = {}
        book = open_book()
        piece = book.piece(self.score_id)
        if piece is None:
            c.add_widget(label(tr("Vous n'apprenez plus ce morceau."), color=theme.MUTED))
            self.footer.clear_widgets()
            self.footer.height = 0
            return
        self.score = a.load_score(self.score_id)
        self.topbar.title = tr("Réglages du morceau") if self.settings else piece["title"]
        self.gear.opacity = 0 if self.settings else 1
        self.gear.disabled = self.settings
        today = date.today()
        if self.settings:
            self._fill_settings(piece, book.passages(self.score_id), book)
            return

        if self.score is not None:  # la partition a pu être corrigée entre-temps
            book.set_hands(self.score_id, hand_measures(self.score))
        hands = by_hand(book.tracks(self.score_id))
        if self.hand not in hands:
            best = next_track([t for rows in hands.values() for t in rows], today)
            self.hand = best["hand"] if best else BOTH
        tracks = hands.get(self.hand, [])
        self._tour["settings"] = self.gear
        if len(hands) > 1:
            tabs = self._tour["hands"] = Segmented(options=[(h, HAND_SHORT[h]) for h in hands], value=self.hand,
                             height=dp(46))
            tabs.bind(value=self._set_hand)
            c.add_widget(tabs)
        # Chaque barre est sous l'onglet de sa main.
        c.add_widget(progress_bars([t for rows in hands.values() for t in rows],
                                   piece["target_bpm"], gap=dp(6)))
        c.add_widget(section(tr("Passages"), "list"))
        for t in tracks:
            row = self._row(t, piece["target_bpm"], today)
            if not t["silent"]:
                self._tour.setdefault("passage", row)
            c.add_widget(row)
        chosen = next_track(tracks, today)
        if chosen:
            verb = tr("Continuer") if chosen["due"] else tr("Commencer")
            self.set_footer(primary(labelled(verb, plain_passage_title(chosen, self.score)),
                                    lambda: a.open_passage(chosen["id"], self.hand), height=dp(54),
                                    shorten=True, icon="play"))
            self._tour["go"] = self.footer.children[0]
        elif tracks:
            c.add_widget(label(tr("Cette main n'a rien à jouer."), color=theme.MUTED))
            self.footer.clear_widgets()
            self.footer.height = 0
        else:
            c.add_widget(label(tr("Aucun passage pour l'instant."), color=theme.MUTED))
            self.set_footer(primary(tr("Ajouter un passage"), lambda: self._edit(None), height=dp(54),
                                    icon="add"))

    def tour_targets(self):
        return self._tour

    def _set_hand(self, _w, hand):
        self.hand = hand
        self.refresh()
        self.scroll.scroll_y = 1

    # ------------------------------------------------------------ réglages
    def _show_settings(self, on):
        self.settings = on
        self.refresh()
        self.scroll.scroll_y = 1

    def ask_leave(self):
        """Retour depuis les réglages : on revient aux passages."""
        if not self.settings:
            return False
        self._show_settings(False)
        return True

    def _fill_settings(self, piece, passages, book):
        c = self.content
        c.add_widget(label(piece["title"], size="14sp", color=theme.MUTED))
        c.add_widget(section(tr("Tempo visé"), "speed"))
        target = Stepper(value=piece["target_bpm"], minimum=20, maximum=240, step=4,
                         fmt=lambda v: f"{int(v)} bpm")
        target.bind(value=lambda _w, v: book.set_target(self.score_id, int(v)))
        c.add_widget(target)

        if self.score is not None:
            c.add_widget(section(tr("Découpage"), "split"))
            row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
            row.add_widget(secondary(tr("Ajouter un passage"), lambda: self._edit(None),
                                     font_size="14sp", icon="add"))
            row.add_widget(secondary(tr("Refaire le découpage"), self._split_again, font_size="14sp",
                                     icon="split"))
            c.add_widget(row)
            c.add_widget(label(tr("Touchez un passage pour changer ses mesures, son nom, ou le "
                                  "supprimer."), size="13sp", color=theme.MUTED))
            for p in passages:
                card = TapCard(lambda p=p: self._edit(p), orientation="horizontal",
                               padding=(dp(14), dp(12)), spacing=dp(8))
                card.add_widget(text_column(label(passage_title(p, self.score), size="15sp")))
                card.add_widget(chevron())
                c.add_widget(card)

        c.add_widget(section(tr("Morceau"), "score"))
        c.add_widget(secondary(tr("Ne plus apprendre ce morceau"), self._remove, height=dp(46),
                               fg=theme.BAD, icon="delete"))
        self.set_footer(primary(tr("Terminé"), lambda: self._show_settings(False), height=dp(54),
                                icon="check"))

    def _row(self, t, target, today):
        """Ligne d'un passage : la toucher lance le travail."""
        style = dict(orientation="horizontal", padding=(dp(14), dp(10)), spacing=dp(14))
        title = label(passage_title(t, self.score), size="15sp", bold=True)
        if t["silent"]:
            card = Card(opacity=0.6, **style)
            card.add_widget(text_column(title, label(tr("Rien à jouer pour cette main"), size="13sp",
                                                     color=theme.MUTED)))
            return card
        card = TapCard(lambda: app().open_passage(t["id"], t["hand"]), **style)
        card.add_widget(StatusDot(t["status"], (t["bpm"] or 0) / target))
        status = STATUS_TITLES[t["status"]] + (f" · {t['bpm']} bpm" if t["bpm"] else "")
        texts = [title, label(status, size="13sp", color=theme.MUTED)]
        if t["due"]:
            due = is_due(t, today)
            texts.append(label(upper_first(practice.due_text(t["due"], today)), size="13sp",
                               bold=due, color=theme.ACCENT if due else theme.MUTED))
        card.add_widget(text_column(*texts))
        card.add_widget(chevron())
        return card

    def _edit(self, p):
        """Bornes et nom d'un passage (``None`` : nouveau passage)."""
        if self.score is None:
            return
        book = Notebook(app().storage)
        top = self.score.measure_count - 1
        view, card = modal(tr("Modifier le passage") if p else tr("Nouveau passage"))

        def fmt(v):
            return tr("Mesure {n}", n=measure_number(self.score, int(v)))

        first = Stepper(value=p["first"] if p else 0, maximum=top, fmt=fmt)
        last = Stepper(value=p["last"] if p else min(3, top), maximum=top, fmt=fmt)
        # La fin ne peut pas précéder le début.
        first.bind(value=lambda _w, v: setattr(last, "value", max(last.value, v)))
        last.bind(value=lambda _w, v: setattr(first, "value", min(first.value, v)))
        name = TextInput(text=p["name"] if p else "", hint_text=tr("Nom (facultatif) : thème, coda…"),
                         multiline=False, write_tab=False, size_hint_y=None, height=dp(46),
                         font_size="16sp", padding=(dp(10), dp(12)), background_normal="",
                         background_active="", background_color=theme.PAPER,
                         foreground_color=theme.INK, cursor_color=theme.ACCENT)
        for text, stepper in ((tr("Début"), first), (tr("Fin"), last)):
            row = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
            row.add_widget(label(text, height=dp(42), size_hint_x=0.3))
            row.add_widget(stepper)
            card.add_widget(row)
        card.add_widget(name)

        def save():
            view.dismiss()
            args = (int(first.value), int(last.value), name.text.strip()[:60])
            if p:
                book.edit_passage(p["id"], *args)
            else:
                book.add_passage(self.score_id, *args)
            self.refresh()

        def delete():
            view.dismiss()
            book.delete_passage(p["id"])
            self.refresh()

        buttons = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        buttons.add_widget(secondary(tr("Annuler"), view.dismiss))
        buttons.add_widget(primary(tr("Enregistrer"), save, icon="save"))
        card.add_widget(buttons)
        if p:
            card.add_widget(secondary(tr("Supprimer ce passage"), lambda: (view.dismiss(), confirm(
                tr("Supprimer ce passage ?"), tr("Son avancement sera perdu."),
                [(tr("Supprimer"), delete, True, "delete"), (tr("Annuler"), None, False)])), fg=theme.BAD,
                bg=(0, 0, 0, 0), border_color=(0, 0, 0, 0), height=dp(40), icon="delete"))
        view.open()

    def _split_again(self):
        confirm(tr("Refaire le découpage ?"), tr("Les passages actuels et leur avancement seront effacés."),
                [(tr("Continuer"), lambda: ask_split(self.score_id, self.refresh), True, "play"),
                 (tr("Annuler"), None, False)])

    def _remove(self):
        def do():
            Notebook(app().storage).remove(self.score_id)
            self.settings = False
            app().go_back()
        confirm(tr("Ne plus apprendre ce morceau ?"), tr("L'avancement sera effacé. La partition reste dans la "
                   "bibliothèque."), [(tr("Retirer"), do, True, "delete"), (tr("Annuler"), None, False)])


class PassageScreen(PracticeScreen):
    """Travail d'un passage : « Commencer » fait avancer une barre au tempo choisi, après un
    compte à rebours ; « Écouter » joue seulement les mesures affichées.

    Pendant que la barre avance, le piano est écouté (micro ou MIDI) : chaque note passe en vert
    si elle est juste et en rythme, en rouge sinon."""

    DONE = N_("Passage terminé : recommencez, ou touchez « J'ai terminé ».")

    def __init__(self, **kw):
        super().__init__(**kw)
        self.passage = None
        self.player = None
        self._run = None  # avancée de la barre
        self._listen = None  # suivi de l'écoute
        self._judge = None  # notes jouées comparées à la partition
        self._played = [0, 0]  # notes écoutées pendant la séance, dont justes
        self._asking = False  # permission du micro demandée
        self.info = label("", size="14sp", color=theme.MUTED)
        self.view = ScoreView()
        self.content.padding = (0, dp(4), 0, dp(12))
        self.hands = label("", size="14sp", bold=True, color=theme.ACCENT)
        box = BoxLayout(orientation="vertical", size_hint_y=None, padding=(dp(16), 0),
                        spacing=dp(2))
        box.bind(minimum_height=box.setter("height"))
        box.add_widget(self.hands)
        box.add_widget(self.info)
        self.heading = box
        self.content.add_widget(box)
        self.content.add_widget(self.view)
        self.source = MIC  # entrée écoutée pendant que la barre avance
        self.listen_button = secondary(tr("Écouter"), self.toggle_listen, size_hint_x=0.75,
                                       icon="sound")
        self.tempo_row.add_widget(self.listen_button)

    def open(self, passage_id, hand=BOTH, minutes=0, bpm=None):
        """Renvoie faux si le passage n'existe plus ou si la partition est illisible. ``bpm`` :
        tempo conseillé par le parcours."""
        a = app()
        book = open_book()
        p = book.track(passage_id, hand)
        score = a.load_score(p["score_id"]) if p else None
        if score is None or p["first"] >= score.measure_count:
            return False
        self._release()
        self.passage = p
        self._played = [0, 0]
        self.hands.text = HAND_TITLES[hand]
        self.score = score
        self.last = min(p["last"], score.measure_count - 1)
        piece = book.piece(p["score_id"])
        self.piece_title, self.target = piece["title"], piece["target_bpm"]
        self.begin(passage_title(p, score), minutes)
        self.view.score = excerpt(score, p["first"], self.last, hand)
        self.clock = PassageClock(self.view.score)
        self.tempo.value = bpm or p["bpm"] or max(20, round(self.target * START_RATIO))
        self.view.set_marks({})
        self.source = a.settings_get("piece_input", MIC)
        self._show_info()
        threading.Thread(target=a.prepare_sounds, args=([],), daemon=True).start()  # clics
        return True

    def on_leave(self, *_):
        super().on_leave()
        self._release()

    def _show_info(self):
        p = self.passage
        last = " · " + tr("dernière fois : {n}", n=p["bpm"]) if p["bpm"] else ""
        self._say(tr("Tempo visé : {n} bpm", n=self.target) + last)

    def _say(self, text, color=None):
        self.info.text, self.info.color = text, color or theme.MUTED

    # --------------------------------------------------------------- barre
    def toggle_run(self):
        if self._run is not None:
            self.stop_run()
            return
        self.stop_run()
        self.view.set_marks({})
        source = self.source
        if source == SCREEN or not app().note_input.available:
            self._start_bar()
            return
        # Le micro peut demander une permission : la barre part après la réponse.
        self._asking = True
        app().note_input.start(source, on_status=self._input_ready)
        if source == MIDI:
            self._input_ready("")

    def _input_ready(self, message):
        """Entrée prête, ou refusée : ``note_input.source`` est alors ``SCREEN``."""
        a = app()
        if not self._asking:  # message tardif : clavier branché ou non
            if self._run is not None and self._q < 0 and message:
                self._say(message, theme.ACCENT)
            return
        self._asking = False
        if a.sm.current != self.name:
            a.note_input.stop()
            return
        if a.note_input.source == SCREEN:
            self._say(message or tr("Entrée indisponible."), theme.WARN)
            return
        self._judge = PlayJudge(self.view.score, self.clock.starts, self.clock.order)
        self._delay = a.settings_get("play_delay", DEFAULT_DELAY)
        self._wanted = None
        self._start_bar()

    def _start_bar(self):
        self.start_button.mode = "stop"
        self._wait = COUNT_IN * COUNT_S + 0.3  # secondes avant la première note (0,3 s de marge)
        self._q = -self._wait * self.tempo.value / 60
        self._clicks = list(self.clock.clicks)
        self._time = time.monotonic()
        self._follow_bounds = None
        self._run = Clock.schedule_interval(self._advance, 0)

    def stop_run(self):
        """Arrête la barre et l'écoute."""
        if getattr(self, "_run", None) is not None:
            self._run.cancel()
            self._run = None
            app().note_input.stop()
            self._judge = None
        self._stop_listening()
        self.show_stopped()
        if getattr(self, "passage", None):
            self.view.set_playhead(None, None, ())
            self._show_info()

    def _advance(self, _dt):
        now = time.monotonic()
        # Le tempo peut changer en cours de route : on avance de proche en proche.
        # (Appli figée un instant : la barre attend au lieu de sauter.)
        dt = min(0.25, now - self._time)
        self._time = now
        if self._wait > 0:
            self._wait -= dt
            self._q = -self._wait * self.tempo.value / 60
        else:
            self._q += dt * self.tempo.value / 60
        due = [c for c in self._clicks if c[0] <= self._q]
        if due:
            del self._clicks[:len(due)]
            # Au micro, pas de clic après le compte à rebours : il serait entendu avec le piano.
            if self._judge is None or app().note_input.source != MIC:
                app().play_click(accent=due[-1][1])
        tail = self._hear() if self._judge else 0
        if self._q >= self.clock.total + tail:
            self._end_run()
            return
        if self._q < 0:
            number = ceil(self._wait / COUNT_S)
            if number <= COUNT_IN and number != self.countdown.number:
                self.countdown.number = number
                app().play_countdown()
            self._bar(0, 0.0)
            return
        self.countdown.go()
        self.played = True
        if due:
            self._say(tr("À vous · {n} bpm", n=int(self.tempo.value)), theme.ACCENT)
        self._bar(*self.clock.locate(self._q))

    def _hear(self):
        """Juge les notes jouées depuis la dernière image. Renvoie le temps (en noires) à
        attendre après la fin pour entendre les dernières."""
        inp, judge, bpm = app().note_input, self._judge, self.tempo.value
        lag = LISTEN_LAG.get(inp.source, 0)
        for midi, at in inp.poll_timed():
            judge.hear(self._q - (self._time - at) * bpm / 60, midi, bpm, self._delay)
        judge.advance(self._q, bpm, lag)
        wanted = judge.wanted(self._q, bpm, lag)
        if wanted != self._wanted:
            self._wanted = wanted
            inp.listen_for(wanted)
        if judge.heard:  # rien entendu du tout : entrée muette plutôt que tout faux
            self.view.set_marks({i: theme.GOOD if ok else theme.BAD
                                 for i, ok in judge.marks().items()})
        return (match_window(60 / bpm) + lag) * bpm / 60 + 0.01

    def _end_run(self):
        judge = self._judge
        source = app().note_input.source
        self.stop_run()
        if judge is None or not judge.notes:
            self._say(tr(self.DONE), theme.GOOD)
        elif not judge.heard:
            self._say(tr("Aucune note entendue :") + " " + (
                tr("rapprochez le téléphone du piano.") if source == MIC else
                tr("vérifiez que le piano est branché au téléphone.")), theme.WARN)
        else:
            app().settings_set("play_delay", judge.next_delay(self._delay))
            good = judge.count("good")
            self._played[0] += len(judge.notes)
            self._played[1] += good
            perfect = good == len(judge.notes) and not judge.extra
            self._say(judge.summary(), theme.GOOD if perfect else theme.INK)

    def _bar(self, measure, onset, lit=()):
        self.view.set_bar(measure, onset, self.clock.lengths[measure], lit)
        self._follow()

    def _follow(self):
        """Fait défiler la page quand la barre passe à une ligne qui n'est pas visible."""
        bounds = self.view.cursor_bounds()
        if bounds is None or bounds == self._follow_bounds:
            return
        self._follow_bounds = bounds
        self._show_line(bounds)

    def _show_line(self, bounds, always=False):
        """``always`` : remonte la ligne en haut même si elle est déjà visible."""
        room = self.content.height - self.scroll.height
        if room <= 0:
            return
        bottom, top = (y - self.content.y for y in bounds)
        visible = room * self.scroll.scroll_y
        if always or bottom < visible or top > visible + self.scroll.height:
            target = (top + dp(16) - self.scroll.height) / room
            Animation.cancel_all(self.scroll, "scroll_y")
            Animation(scroll_y=max(0.0, min(1.0, target)), d=0.3, t="out_quad").start(self.scroll)

    # -------------------------------------------------------------- écoute
    def toggle_listen(self):
        listening = self._listen is not None
        self.stop_run()
        if listening:
            return
        if self.player is None and not self._load_player():
            return  # le son se prépare : l'écoute partira toute seule
        self._segments = listen_segments(self.player.timeline, self.passage["first"], self.last)
        if not self._segments:
            return
        self.listen_button.text, self.listen_button.icon = tr("Arrêter"), "stop"
        self._say((tr("Écoute") if self.passage["hand"] == BOTH else tr("Écoute des deux mains"))
                  + f" · {self.player.audio_tempo} bpm", theme.ACCENT)
        self._follow_bounds = None
        self.player.seek(self._segments[0][0])
        self.player.play()
        self._listen = Clock.schedule_interval(self._track, 0)

    def _load_player(self):
        """Prépare la version MuseScore la plus proche du tempo visé, ou à défaut le son de
        l'appareil ; faux s'il faut d'abord le fabriquer."""
        a = app()
        row = a.library.get(self.passage["score_id"])
        pedal = damper.is_on(row["pedal"], self.score)  # réglée sur l'écran « Écouter »
        timeline = build_timeline(self.score, pedal)
        # MuseScore joue toujours la pédale écrite, et ne la devine jamais.
        versions = (a.library.audio_versions(row) if pedal == damper.is_written(self.score)
                    else {})
        if not versions:
            return self._load_phone_player(timeline, pedal)
        # Clé 0 : version au tempo écrit.
        chosen = min(versions, key=lambda k: abs((k or timeline.base_tempo) - self.target))
        ogg, mpos = versions[chosen]
        with open(mpos, "rb") as f:
            events = parse_mpos(f.read())
        player = AudioTrackPlayer(timeline, ogg, events, a.init_audio)
        player.prepare()
        if not player.ready:
            player.release()
            return False
        player.audio_tempo = round(timeline.base_tempo * player.tempo_ratio)
        self.player = player
        return True

    def _load_phone_player(self, timeline, pedal):
        score_id, passage_id = self.passage["score_id"], self.passage["id"]
        tempo = int(self.target)
        version = app().library.version(score_id)
        if version is None:
            self._say(tr("Partition introuvable."), theme.WARN)
            return False
        path = phone_renderer().find(score_id, version, tempo, pedal)
        if path is not None:
            self.player = phone_player(timeline, path, tempo)
            if self.player is None:
                self._say(tr("Son illisible sur cet appareil."), theme.WARN)
            return self.player is not None

        def ready(done):
            if app().sm.current != self.name or self.passage["id"] != passage_id \
                    or self._run is not None or self._asking or self.player is not None:
                return
            if done is None:
                self._say(tr("Le son n'a pas pu être fabriqué."), theme.WARN)
            else:
                self.toggle_listen()

        self._say(tr("Le son se prépare…"), theme.ACCENT)
        phone_renderer().request(score_id, version, tempo, timeline, ready, pedal)
        return False

    def _track(self, _dt):
        """Suit le son avec la barre et l'arrête à la dernière note affichée."""
        player = self.player
        if not player.playing or player.position >= self._segments[0][1] - 0.02:
            self._segments.pop(0)
            if not self._segments or not player.playing:
                self.stop_run()
                return
            player.seek(self._segments[0][0])  # saute une reprise
            return
        measure, onset = timeline_place(player.timeline, self.score, player.position)
        index = measure - self.passage["first"]
        if 0 <= index < len(self.clock.lengths):
            self._bar(index, onset, player.timeline.sounding(player.position))

    def _stop_listening(self):
        if getattr(self, "_listen", None) is not None:
            self._listen.cancel()
            self._listen = None
            self.listen_button.text, self.listen_button.icon = tr("Écouter"), "sound"
        if getattr(self, "player", None) is not None:
            self.player.pause()

    def _release(self):
        self._stop_listening()
        if self.player is not None:
            self.player.release()
            self.player = None

    def ask_finish(self):
        self.stop_run()
        p = self.passage
        bpm = int(self.tempo.value)
        view, card = modal(tr("Comment était-ce ?"))
        rating = Segmented(options=list(practice.RATING_TITLES.items()), value=practice.GOOD,
                           icons=RATING_ICONS, above=True)
        review = label("", size="14sp", color=theme.MUTED, halign="center")

        def show_review(_w, r):
            today = date.today()
            due = practice.due_date(today, practice.next_interval(p["interval_days"], r))
            status = next_status(p["status"], bpm, self.target, r)
            review.text = f"{STATUS_TITLES[status]} · {practice.due_text(due, today)}"
            review.color = theme.GOOD if status == AT_TEMPO else theme.MUTED

        rating.bind(value=show_review)
        show_review(rating, rating.value)

        def save():
            view.dismiss()
            notes, good = self._played
            Notebook(app().storage).record(p["id"], p["hand"], bpm, rating.value, self.elapsed,
                                           notes=notes, good=good)
            self.save(practice.PIECE, f"{self.piece_title} · {self.topbar.title} · "
                                      f"{lower_first(HAND_TITLES[p['hand']])}")

        card.add_widget(rating)
        card.add_widget(review)
        card.add_widget(label(tr("Tempo atteint : {bpm} bpm (visé : {target})", bpm=bpm, target=self.target), size="13sp",
                              color=theme.MUTED, halign="center"))
        card.add_widget(primary(tr("Enregistrer"), save, icon="save"))
        card.add_widget(secondary(tr("Continuer à travailler"), view.dismiss, icon="play"))
        view.open()


class PieceScreen(PassageScreen):
    """Tout le morceau joué au piano, reprises comprises : même barre et même écoute que pour un
    passage, mais rien n'est noté dans un carnet. Seul le temps de piano compte."""

    DONE = N_("Morceau terminé : recommencez, ou touchez « J'ai terminé ».")

    def __init__(self, **kw):
        super().__init__(**kw)
        self.tempo_row.remove_widget(self.listen_button)  # « Écouter » a son écran
        # Le morceau défile : consignes et bilan restent visibles, au-dessus des commandes.
        self.content.remove_widget(self.heading)
        self.heading.remove_widget(self.hands)
        self.heading.padding = (dp(16), dp(6), dp(16), 0)
        root = self.footer.parent
        root.add_widget(self.heading, index=root.children.index(self.footer) + 1)

    def open(self, score_id):
        """Renvoie faux si la partition est illisible ou vide."""
        a = app()
        score = a.load_score(score_id)
        if score is None or not score.note_count:
            return False
        row = a.library.get(score_id)
        self.passage = {"id": None, "score_id": score_id, "hand": BOTH}
        self.score = score
        self.written = written_tempo(score)
        self.begin(row["title"])
        self.view.per_line = row["per_line"] or 0
        self.view.score = score
        self.clock = PassageClock(score, measure_order(score))
        self.tempo.value = row["tempo"] or self.written
        self.view.set_marks({})
        self.source = a.settings_get("piece_input", MIC)
        self._show_info()
        threading.Thread(target=a.prepare_sounds, args=([],), daemon=True).start()  # clics
        return True

    def _show_info(self):
        self._say(tr("Tempo du morceau : {n} bpm", n=self.written))

    def _start_bar(self):
        # Gardé pour la prochaine fois, comme sur l'écran « Écouter ».
        app().library.update(self.passage["score_id"], tempo=int(self.tempo.value))
        super()._start_bar()

    def _show_line(self, bounds, always=True):
        """La ligne jouée monte en haut, pour lire d'avance la suivante."""
        super()._show_line(bounds, always)

    def ask_finish(self):
        self.stop_run()
        self.save(practice.PIECE, f"{self.topbar.title} · {lower_first(tr('Morceau entier'))}")
