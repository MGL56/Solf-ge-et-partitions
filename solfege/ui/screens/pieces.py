"""Apprendre un morceau : grille de ses passages, réglages, travail d'un passage. La liste des
morceaux est dans library.py."""

from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.properties import BooleanProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget

from ...core import practice
from ...core.i18n import Table, lower_first, tr, trn
from ...core.library import PIECE
from ...core.pieces import (
    BOTH, CLICK_AUTO, CLICK_EIGHTH, CLICK_HALF, CLICK_OFF, CLICK_QUARTER, HAND_SHORT, HAND_TITLES, LEFT, RIGHT, Notebook, hand_measures, progress,
)
from ...core.print_score import READY_TITLE, to_html
from ...platform import printing
from ...platform.note_input import MIC, MIDI, SCREEN
from .. import theme
from ..practice import modal
from ..text_field import TextField
from ..widgets import (
    Card, LevelBar, ModeIcon, PlainIcon, Segmented, Stepper, app, confirm, primary, secondary,
)
from .base import ScrollScreen, label, section

HAND_COLORS = {LEFT: "BLUE", RIGHT: "WARN", BOTH: "PLUM"}
BAR_GAP = dp(10)  # entre les barres des mains
PASSAGE_WIDTH = dp(70)  # colonne des mesures, dans un morceau déplié
SIZES = (4, 8, 16)
LISTEN_TITLES = Table({MIC: "Micro", MIDI: "Clavier MIDI", SCREEN: "Sans écoute"})
LISTEN_ICONS = {MIC: "mic", MIDI: "cable", SCREEN: "play"}
LISTEN_HELP = Table({
    MIC: "Posez le téléphone près du piano. Le métronome se tait pendant que vous jouez, "
         "pour ne pas être entendu avec le piano.",
    MIDI: "Reliez le piano au téléphone par un câble USB. Les notes sont reconnues exactement, "
          "accords compris.",
    SCREEN: "La barre avance au tempo, sans vérifier les notes.",
})
CLICK_TITLES = Table({CLICK_OFF: "Coupé", CLICK_AUTO: "Auto", CLICK_HALF: "Blanche",
                      CLICK_QUARTER: "Noire", CLICK_EIGHTH: "Croche"})
CLICK_ICONS = {CLICK_OFF: "error", CLICK_AUTO: "rhythm", CLICK_HALF: "half",
               CLICK_QUARTER: "quarter", CLICK_EIGHTH: "eighth"}
CLICK_HELP = Table({
    CLICK_OFF: "Rien ne bat : la barre seule donne le tempo.",
    CLICK_AUTO: "Il bat les temps de la mesure.",
    CLICK_HALF: "Un coup par blanche. Si la mesure ne s'y prête pas, comme à trois temps, il bat "
                "les temps.",
    CLICK_QUARTER: "Un coup par noire.",
    CLICK_EIGHTH: "Un coup par croche.",
})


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
            # Pas ``center_y`` : il peut encore valoir l'ancienne position quand ``pos`` change.
            Ellipse(pos=(dot.x, dot.y + dot.height / 2 - dp(4)), size=(dp(8), dp(8)))


def hands_legend():
    """Noms des mains, écrits une seule fois au-dessus des morceaux. Chacun est aligné sur sa
    barre dans les cartes (mêmes marges que ``Card`` et ``progress_bars``)."""
    line = BoxLayout(size_hint_y=None, height=dp(20), padding=(dp(16), 0), spacing=BAR_GAP)
    for hand in HAND_COLORS:
        line.add_widget(HandLabel(hand))
    return line


def progress_bars(tracks, target):
    """Avancement du morceau : une barre par main, côte à côte, chacune de sa couleur."""
    line = BoxLayout(size_hint_y=None, height=dp(8), spacing=BAR_GAP)
    for hand, rows in by_hand(tracks).items():
        line.add_widget(LevelBar(value=progress(rows, target), color=theme.named(HAND_COLORS[hand])))
    return line


class PassageCell(ButtonBehavior, BoxLayout):
    """Case à choisir d'un morceau déplié : une main d'un passage, ou tout le morceau. Un cadre de
    couleur entoure celle qui est choisie."""

    chosen = BooleanProperty(False)

    def __init__(self, on_choose, **kw):
        super().__init__(padding=(dp(9), 0), spacing=dp(12), **kw)
        self._on_choose = on_choose
        self.bind(pos=self._draw, size=self._draw, state=self._draw, chosen=self._draw)

    def _draw(self, *_):
        self.canvas.before.clear()
        box = (self.x, self.y + dp(3), self.width, self.height - dp(6))
        with self.canvas.before:
            if self.chosen or self.state == "down":
                Color(*theme.ACCENT_SOFT)
                RoundedRectangle(pos=box[:2], size=box[2:], radius=[dp(9)])
            Color(*(theme.ACCENT if self.chosen else theme.BORDER))
            Line(rounded_rectangle=(*box, dp(9)), width=dp(0.9 if self.chosen else 0.5))

    def on_release(self):
        self._on_choose()


class PassageLine(BoxLayout):
    """Passage d'un morceau déplié : ses mesures, puis une case par main."""

    def __init__(self, **kw):
        super().__init__(spacing=dp(6), size_hint_y=None, height=dp(44), **kw)

    def on_touch_down(self, touch):
        # À côté des cases (main qui n'a rien à jouer), un appui ne replie pas la carte.
        return super().on_touch_down(touch) or self.collide_point(*touch.pos)


WHOLE = "whole"  # choix « Tout le morceau » ; les autres sont des ``(passage, main)``


class PassageGrid(BoxLayout):
    """Détail d'un morceau : « Tout le morceau », puis une ligne par passage et une colonne par main,
    nommée une seule fois. Toucher une case la choisit, sans rien lancer."""

    def __init__(self, tracks, target, score, on_choose, **kw):
        super().__init__(orientation="vertical", size_hint_y=None, **kw)
        self.bind(minimum_height=self.setter("height"))
        self.cells = {}  # case de chaque choix
        self.choice = None
        whole = self._cell(WHOLE, on_choose, size_hint_y=None, height=dp(52))
        whole.add_widget(PlainIcon("score", pos_hint={"center_y": 0.5}))
        whole.add_widget(LevelBar(value=progress(tracks, target), pos_hint={"center_y": 0.5}))
        self.add_widget(whole)
        hands = list(by_hand(tracks))
        head = BoxLayout(size_hint_y=None, height=dp(26), spacing=dp(6), padding=(0, 0, 0, dp(2)))
        head.add_widget(label(tr("Mesures"), size="12sp", color=theme.MUTED, height=dp(20),
                              size_hint_x=None, width=PASSAGE_WIDTH))
        for hand in hands:
            head.add_widget(HandLabel(hand, HAND_SHORT, size_hint_y=None, height=dp(20)))
        passages = {}
        for t in tracks:
            passages.setdefault(t["id"], {})[t["hand"]] = t
        if passages:
            self.add_widget(head)
        for rows in passages.values():
            if all(t["silent"] for t in rows.values()):
                continue
            passage = next(iter(rows.values()))
            first, last = (measure_number(score, passage[k]) for k in ("first", "last"))
            text = passage["name"] or (first if first == last else
                                       tr("{first} à {last}", first=first, last=last))
            line = PassageLine()
            line.add_widget(label(text, size="14sp", height=dp(44), shorten=True, shorten_from="right",
                                  size_hint_x=None, width=PASSAGE_WIDTH))
            for hand in hands:
                t = rows.get(hand)
                if t is None or t["silent"]:
                    line.add_widget(Widget())
                    continue
                cell = self._cell((t["id"], hand), on_choose)
                cell.add_widget(LevelBar(value=progress([t], target), pos_hint={"center_y": 0.5},
                                         color=theme.named(HAND_COLORS[hand])))
                line.add_widget(cell)
            self.add_widget(line)

    def _cell(self, key, on_choose, **kw):
        self.cells[key] = PassageCell(lambda: on_choose(key), **kw)
        return self.cells[key]

    def show(self, choice):
        self.choice = choice
        for key, cell in self.cells.items():
            cell.chosen = key == choice


def ask_split(score_id, on_done):
    """Choix de la longueur des passages, puis (re)création du découpage."""
    score = app().load_score(score_id)
    if score is None or not score.note_count:
        confirm(tr("Partition illisible"), tr("Ce morceau ne peut pas être découpé."), [("OK", None, True)])
        return

    def create(size):
        Notebook(app().storage).start(score_id, score, size)
        on_done()

    confirm(tr("Découper en passages"), tr("Ce morceau compte {measures}. "
               "Des passages courts s'apprennent plus vite ; chacun reste modifiable.", measures=trn("{n} mesure", "{n} mesures", score.measure_count)),
            [(tr("{size} mesures par passage", size=size), lambda s=size: create(s), size == SIZES[0])
             for size in SIZES] + [(tr("Annuler"), None, False)])


def ask_source():
    """Pendant qu'on joue un morceau ou un passage : écoute du piano, et battement du métronome."""
    a = app()
    view, card = modal(tr("Quand je joue au piano"))
    listen = Segmented(options=list(LISTEN_TITLES.items()), icons=LISTEN_ICONS, above=True,
                       value=a.settings_get("piece_input", MIC))
    click = Segmented(options=list(CLICK_TITLES.items()), icons=CLICK_ICONS, above=True,
                      value=a.settings_get("piece_metronome", CLICK_AUTO))
    listen_info, click_info = (label("", size="14sp", color=theme.MUTED) for _ in range(2))

    def show(*_):
        listen_info.text = LISTEN_HELP[listen.value]
        silent = listen.value == MIC and a.note_input.available
        click_info.text = (tr("Le micro l'entendrait : pour l'avoir, choisissez « Sans écoute » ou « Clavier MIDI ».") if silent
                           else CLICK_HELP[click.value])
        click.opacity = 0.4 if silent else 1

    for title, icon, choice, info, key in (
            (tr("Vérifier mes notes"), "ear", listen, listen_info, "piece_input"),
            (tr("Métronome"), "rhythm", click, click_info, "piece_metronome")):
        choice.bind(value=lambda _w, value, key=key: (a.settings_set(key, value), show()))
        card.add_widget(section(title, icon))
        card.add_widget(choice)
        card.add_widget(info)
    show()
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
    # Trop haute pour l'écran (téléphone en paysage), la fenêtre défile.
    view.remove_widget(card)
    scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
    scroll.add_widget(card)
    view.add_widget(scroll)

    def fit(*_):
        view.height = min(card.minimum_height, Window.height * 0.94)

    card.bind(minimum_height=fit)
    Window.bind(size=fit)
    view.bind(on_dismiss=lambda *_: Window.unbind(size=fit))
    fit()
    view.open()


def ask_delete(row, delete):
    """Demande confirmation, en disant ce qui sera perdu, avant d'appeler ``delete``."""
    if (row["origin"] or "").startswith(PIECE):
        text = tr("Vos corrections éventuelles seront perdues. Le morceau d'origine restera dans "
                  "le catalogue.")
    else:
        text = tr("« {title} » sera retirée de ce téléphone.", title=row["title"])
    if Notebook(app().storage).piece(row["id"]):
        text += " " + tr("Son avancement sera perdu.")
    confirm(tr("Supprimer la partition ?"), text,
            [(tr("Supprimer"), delete, True, "delete"), (tr("Annuler"), None, False)])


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
    """« Jouer », « Apprendre » ou « Imprimer ». ``find`` donne l'identifiant de la partition, ou ``None``
    si elle ne peut pas être ouverte ; ``composed`` est celui d'une partition écrite dans l'appli."""
    def then(action):
        score_id = find()
        if score_id is not None:
            action(score_id)

    choices = [
        ("piano", tr("Jouer"), tr("L'écouter, ou le jouer en entier au piano"),
         lambda: then(app().open_score)),
        ("lesson", tr("Apprendre"), tr("Passage par passage, une main puis l'autre"),
         lambda: then(app().open_library)),
    ]
    if composed is not None:
        choices.append(("write", tr("Continuer à écrire"), tr("Ajouter ou corriger des notes"),
                        lambda: app().continue_composition(composed)))
    choices.append(("print", tr("Imprimer"), tr("Sur papier, ou dans un fichier PDF"),
                    lambda: then(print_score)))
    choose(title, choices)


class PieceSettingsScreen(ScrollScreen):
    """Réglages d'un morceau que l'on apprend : tempo visé, découpage, retrait."""

    title = "Réglages du morceau"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.score_id = None
        self.score = None
        self.set_footer(primary(tr("Terminé"), lambda: app().go_back(), height=dp(54), icon="check"))

    def open(self, score_id):
        self.score_id = score_id
        self.scroll.scroll_y = 1

    def on_pre_enter(self, *_):
        self.refresh()

    def refresh(self):
        self.content.clear_widgets()
        book = open_book()
        piece = book.piece(self.score_id)
        if piece is None:
            self.content.add_widget(label(tr("Vous n'apprenez plus ce morceau."), color=theme.MUTED))
            return
        self.score = app().load_score(self.score_id)
        if self.score is not None:  # découpage modifié ici, ou partition corrigée entre-temps
            book.set_hands(self.score_id, hand_measures(self.score))
        self._fill_settings(piece, book.passages(self.score_id), book)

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
        name = TextField(text=p["name"] if p else "", hint_text=tr("Nom (facultatif) : thème, coda…"),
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
            app().go_back()
        confirm(tr("Ne plus apprendre ce morceau ?"), tr("L'avancement sera effacé. La partition reste dans la "
                   "bibliothèque."), [(tr("Retirer"), do, True, "delete"), (tr("Annuler"), None, False)])
