"""Apprendre un morceau : morceaux, passages d'un morceau, travail d'un passage."""
import threading
import time
from datetime import date

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.graphics import Color, Ellipse
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from ...core import practice
from ...core.audio_sync import parse_mpos
from ...core.library import READY
from ...core.listening import DEFAULT_DELAY, PlayJudge, match_window
from ...core.pieces import (
    AT_TEMPO, BOTH, COUNT_IN, HAND_TITLES, LEARNING, NEW, START_RATIO, STATUS_TITLES,
    Notebook, PassageClock, excerpt, hand_measures, is_due, listen_segments, next_status, next_track,
    progress, timeline_place, written_tempo,
)
from ...core.playback import build_timeline
from ...platform.note_input import MIC, MIDI, SCREEN
from .. import theme
from ..player import AudioTrackPlayer, phone_player, phone_renderer
from ..practice import PracticeScreen, modal
from ..score_view import ScoreView
from ..widgets import (
    Card, GearButton, HandsIcon, LevelBar, ModeIcon, Segmented, Stepper, app, confirm, primary, secondary,
)
from .base import ScrollScreen, label, section

STATUS_COLORS = {NEW: theme.BORDER, LEARNING: theme.ACCENT, AT_TEMPO: theme.GOOD}
SIZES = (4, 8, 16)
LISTEN_TITLES = {MIC: "Micro", MIDI: "Clavier MIDI", SCREEN: "Sans écoute"}
LISTEN_HELP = {
    MIC: "Posez le téléphone près du piano. Le métronome se tait après le compte à rebours, "
         "pour ne pas être entendu avec le piano.",
    MIDI: "Reliez le piano au téléphone par un câble USB. Les notes sont reconnues exactement, "
          "accords compris.",
    SCREEN: "La barre avance au tempo, sans vérifier les notes.",
}
LISTEN_LAG = {MIC: 0.35, MIDI: 0.05}  # s entre la note jouée et son signalement


def measure_number(score, index):
    """Numéro imprimé sur la partition (une anacrouse décale la numérotation)."""
    measures = score.parts[0].measures if score and score.parts else []
    return (measures[index].number if index < len(measures) else "") or str(index + 1)


def passage_title(passage, score):
    first, last = (measure_number(score, passage[k]) for k in ("first", "last"))
    text = f"Mesure {first}" if first == last else f"Mesures {first} à {last}"
    return f"{passage['name']} ({text.lower()})" if passage["name"] else text


def count_text(n, word):
    return f"{n} {word}{'s' if n > 1 else ''}"


def plain_passage_title(passage, score):
    """Même titre, pour le milieu d'une phrase."""
    title = passage_title(passage, score)
    return title if passage["name"] else title.lower()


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
                Color(*STATUS_COLORS[self.status])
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


def progress_bars(tracks, target, titles=True):
    """Avancement du morceau : une barre par main, côte à côte."""
    line = BoxLayout(size_hint_y=None, height=dp(34 if titles else 6),
                     spacing=dp(12 if titles else 6))
    for hand, rows in by_hand(tracks).items():
        value = progress(rows, target)
        column = BoxLayout(orientation="vertical", spacing=dp(4))
        if titles:
            column.add_widget(HandsIcon(24, hand=hand))
        column.add_widget(LevelBar(value=value, height=dp(6),
                                   color=theme.GOOD if value >= 1 else theme.ACCENT))
        line.add_widget(column)
    return line


def ask_split(score_id, on_done):
    """Choix de la longueur des passages, puis (re)création du découpage."""
    score = app().load_score(score_id)
    if score is None or not score.note_count:
        confirm("Partition illisible", "Ce morceau ne peut pas être découpé.", [("OK", None, True)])
        return

    def create(size):
        book = Notebook(app().storage)
        book.create(score_id, score.measure_count, size, written_tempo(score))
        book.set_hands(score_id, hand_measures(score))
        on_done()

    confirm("Découper en passages", f"Ce morceau compte {count_text(score.measure_count, 'mesure')}. "
            "Des passages courts s'apprennent plus vite ; chacun reste modifiable.",
            [(f"{size} mesures par passage", lambda s=size: create(s), size == SIZES[0])
             for size in SIZES] + [("Annuler", None, False)])


def ask_source():
    """Choix de l'écoute du piano pendant le travail d'un passage."""
    a = app()
    view, card = modal("Écouter mon piano")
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


class PiecesScreen(ScrollScreen):
    """Morceaux à apprendre. L'engrenage choisit comment le piano est écouté."""

    title = "Apprendre un morceau"

    def __init__(self, **kw):
        super().__init__(**kw)
        gear = GearButton()
        gear.bind(on_release=lambda *_: ask_source())
        self.topbar.add_widget(gear)
        self.gear = gear
        self._tour = {}

    def on_pre_enter(self, *_):
        self.refresh()

    def refresh(self):
        a = app()
        c = self.content
        c.clear_widgets()
        today = date.today()
        book = open_book()
        pieces = book.pieces()
        chosen = book.next(today)
        self._tour = {"listen": self.gear}
        if chosen:
            card = self._tour["resume"] = self._resume_card(
                chosen, book.piece(chosen["score_id"]), today)
            c.add_widget(card)
        if pieces:
            c.add_widget(section("Mes morceaux"))
        else:
            c.add_widget(self._intro())
        for piece in pieces:
            card = self._piece_card(piece, book.tracks(piece["score_id"]), today)
            self._tour.setdefault("piece", card)
            c.add_widget(card)

        known = {p["score_id"] for p in pieces}
        mine, provided = ([r for r in rows if r["id"] not in known and r["status"] == READY]
                          for rows in a.library.split_scores())
        self._choices("Commencer une de mes partitions", mine)
        c.add_widget(secondary("Importer une partition", lambda: a.go("library"), height=dp(46)))
        self._choices("Commencer un morceau fourni", provided)

    def tour_targets(self):
        return self._tour

    def _choices(self, title, rows):
        a = app()
        c = self.content
        if rows:
            c.add_widget(section(title))
        for row in rows:
            card = TapCard(lambda s=row["id"]: ask_split(s, lambda: a.open_notebook(s)),
                           orientation="horizontal", padding=(dp(14), dp(10)), spacing=dp(12))
            card.add_widget(ModeIcon(kind="score", size=(dp(36), dp(36)),
                                     pos_hint={"center_y": 0.5}))
            card.add_widget(text_column(label(row["title"], size="15sp", bold=True)))
            card.add_widget(chevron())
            c.add_widget(card)
            self._tour.setdefault("choose", card)

    def _intro(self):
        card = Card()
        card.add_widget(label("Un petit passage à la fois", size="17sp", bold=True))
        card.add_widget(label("Le morceau est découpé en courts passages. Pour chacun : la main "
                              "gauche, la main droite, puis les mains ensemble. L'appli retient "
                              "où vous en êtes et vous dit quoi travailler.",
                              size="14sp", color=theme.MUTED))
        for status, title in STATUS_TITLES.items():
            row = BoxLayout(size_hint_y=None, height=dp(30), spacing=dp(12))
            row.add_widget(StatusDot(status, 0.6))
            row.add_widget(label(title, size="14sp", height=dp(30)))
            card.add_widget(row)
        return card

    def _resume_card(self, p, piece, today):
        a = app()
        score = a.load_score(p["score_id"])
        card = Card()
        card.add_widget(label("À travailler maintenant", size="13sp", bold=True,
                              color=theme.ACCENT))
        card.add_widget(label(passage_title(p, score), size="20sp", bold=True))
        card.add_widget(HandsIcon(36, hand=p["hand"]))
        card.add_widget(label(f"{piece['title']} · {practice.due_text(p['due'], today)}",
                              size="13sp", color=theme.MUTED))
        card.add_widget(primary("Continuer" if p["due"] else "Commencer",
                                lambda: a.open_passage(p["id"], p["hand"]), height=dp(52)))
        return card

    def _piece_card(self, piece, tracks, today):
        card = TapCard(lambda: app().open_notebook(piece["score_id"]))
        head = BoxLayout(size_hint_y=None, spacing=dp(8))
        head.bind(minimum_height=head.setter("height"))
        head.add_widget(text_column(label(piece["title"], size="16sp", bold=True)))
        head.add_widget(chevron())
        card.add_widget(head)
        card.add_widget(progress_bars(tracks, piece["target_bpm"]))
        due = sum(1 for t in tracks if is_due(t, today))
        if due:
            card.add_widget(label(f"{due} à revoir", size="13sp", bold=True, color=theme.ACCENT))
        return card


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
            c.add_widget(label("Vous n'apprenez plus ce morceau.", color=theme.MUTED))
            self.footer.clear_widgets()
            self.footer.height = 0
            return
        self.score = a.load_score(self.score_id)
        self.topbar.title = "Réglages du morceau" if self.settings else piece["title"]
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
            tabs = self._tour["hands"] = Segmented(options=[(h, "") for h in hands], value=self.hand,
                             height=dp(46))
            tabs.bind(value=self._set_hand)
            c.add_widget(tabs)
        # Chaque barre est sous l'onglet de sa main.
        c.add_widget(progress_bars([t for rows in hands.values() for t in rows],
                                   piece["target_bpm"], titles=False))
        c.add_widget(section("Passages"))
        for t in tracks:
            row = self._row(t, piece["target_bpm"], today)
            if not t["silent"]:
                self._tour.setdefault("passage", row)
            c.add_widget(row)
        chosen = next_track(tracks, today)
        if chosen:
            verb = "Continuer" if chosen["due"] else "Commencer"
            self.set_footer(primary(f"{verb} : {plain_passage_title(chosen, self.score)}",
                                    lambda: a.open_passage(chosen["id"], self.hand), height=dp(54),
                                    shorten=True))
            self._tour["go"] = self.footer.children[0]
        elif tracks:
            c.add_widget(label("Cette main n'a rien à jouer.", color=theme.MUTED))
            self.footer.clear_widgets()
            self.footer.height = 0
        else:
            c.add_widget(label("Aucun passage pour l'instant.", color=theme.MUTED))
            self.set_footer(primary("Ajouter un passage", lambda: self._edit(None), height=dp(54)))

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
        c.add_widget(section("Tempo visé"))
        target = Stepper(value=piece["target_bpm"], minimum=20, maximum=240, step=4,
                         fmt=lambda v: f"{int(v)} bpm")
        target.bind(value=lambda _w, v: book.set_target(self.score_id, int(v)))
        c.add_widget(target)

        if self.score is not None:
            c.add_widget(section("Découpage"))
            row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
            row.add_widget(secondary("Ajouter un passage", lambda: self._edit(None),
                                     font_size="14sp"))
            row.add_widget(secondary("Refaire le découpage", self._split_again, font_size="14sp"))
            c.add_widget(row)
            c.add_widget(label("Touchez un passage pour changer ses mesures, son nom, ou le "
                               "supprimer.", size="13sp", color=theme.MUTED))
            for p in passages:
                card = TapCard(lambda p=p: self._edit(p), orientation="horizontal",
                               padding=(dp(14), dp(12)), spacing=dp(8))
                card.add_widget(text_column(label(passage_title(p, self.score), size="15sp")))
                card.add_widget(chevron())
                c.add_widget(card)

        c.add_widget(section("Morceau"))
        c.add_widget(secondary("Ne plus apprendre ce morceau", self._remove, height=dp(46),
                               fg=theme.BAD))
        self.set_footer(primary("Terminé", lambda: self._show_settings(False), height=dp(54)))

    def _row(self, t, target, today):
        """Ligne d'un passage : la toucher lance le travail."""
        style = dict(orientation="horizontal", padding=(dp(14), dp(10)), spacing=dp(14))
        title = label(passage_title(t, self.score), size="15sp", bold=True)
        if t["silent"]:
            card = Card(opacity=0.6, **style)
            card.add_widget(text_column(title, label("Rien à jouer pour cette main", size="13sp",
                                                     color=theme.MUTED)))
            return card
        card = TapCard(lambda: app().open_passage(t["id"], t["hand"]), **style)
        card.add_widget(StatusDot(t["status"], (t["bpm"] or 0) / target))
        status = STATUS_TITLES[t["status"]] + (f" · {t['bpm']} bpm" if t["bpm"] else "")
        texts = [title, label(status, size="13sp", color=theme.MUTED)]
        if t["due"]:
            due = is_due(t, today)
            texts.append(label(practice.due_text(t["due"], today).capitalize(), size="13sp",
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
        view, card = modal("Modifier le passage" if p else "Nouveau passage")

        def fmt(v):
            return f"Mesure {measure_number(self.score, int(v))}"

        first = Stepper(value=p["first"] if p else 0, maximum=top, fmt=fmt)
        last = Stepper(value=p["last"] if p else min(3, top), maximum=top, fmt=fmt)
        # La fin ne peut pas précéder le début.
        first.bind(value=lambda _w, v: setattr(last, "value", max(last.value, v)))
        last.bind(value=lambda _w, v: setattr(first, "value", min(first.value, v)))
        name = TextInput(text=p["name"] if p else "", hint_text="Nom (facultatif) : thème, coda…",
                         multiline=False, write_tab=False, size_hint_y=None, height=dp(46),
                         font_size="16sp", padding=(dp(10), dp(12)), background_normal="",
                         background_active="", background_color=theme.PAPER,
                         foreground_color=theme.INK, cursor_color=theme.ACCENT)
        for text, stepper in (("Début", first), ("Fin", last)):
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
        buttons.add_widget(secondary("Annuler", view.dismiss))
        buttons.add_widget(primary("Enregistrer", save))
        card.add_widget(buttons)
        if p:
            card.add_widget(secondary("Supprimer ce passage", lambda: (view.dismiss(), confirm(
                "Supprimer ce passage ?", "Son avancement sera perdu.",
                [("Supprimer", delete, True), ("Annuler", None, False)])), fg=theme.BAD,
                bg=(0, 0, 0, 0), border_color=(0, 0, 0, 0), height=dp(40)))
        view.open()

    def _split_again(self):
        confirm("Refaire le découpage ?", "Les passages actuels et leur avancement seront effacés.",
                [("Continuer", lambda: ask_split(self.score_id, self.refresh), True),
                 ("Annuler", None, False)])

    def _remove(self):
        def do():
            Notebook(app().storage).remove(self.score_id)
            self.settings = False
            app().go_back()
        confirm("Ne plus apprendre ce morceau ?", "L'avancement sera effacé. La partition reste dans la "
                "bibliothèque.", [("Retirer", do, True), ("Annuler", None, False)])


class PassageScreen(PracticeScreen):
    """Travail d'un passage : « Commencer » fait avancer une barre au tempo choisi, après un
    compte à rebours ; « Écouter » joue seulement les mesures affichées.

    Pendant que la barre avance, le piano est écouté (micro ou MIDI) : chaque note passe en vert
    si elle est juste et en rythme, en rouge sinon."""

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
        self.hands = HandsIcon(28, pos_hint={"center_y": 0.5})
        self.info.pos_hint = {"center_y": 0.5}
        box = BoxLayout(size_hint_y=None, padding=(dp(16), 0), spacing=dp(12))
        box.bind(minimum_height=box.setter("height"))
        box.add_widget(self.hands)
        box.add_widget(self.info)
        self.content.add_widget(box)
        self.content.add_widget(self.view)
        self.source = MIC  # entrée écoutée pendant que la barre avance
        self.listen_button = secondary("Écouter", self.toggle_listen, size_hint_x=0.75)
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
        self.hands.hand = hand
        self.score = score
        self.last = min(p["last"], score.measure_count - 1)
        piece = book.piece(p["score_id"])
        self.piece_title, self.target = piece["title"], piece["target_bpm"]
        self.begin(passage_title(p, score), minutes)
        self.view.zoom = a.settings_get("score_zoom", 1.0)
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
        last = f" · dernière fois : {p['bpm']}" if p["bpm"] else ""
        self._say(f"Tempo visé : {self.target} bpm{last}")

    def _say(self, text, color=theme.MUTED):
        self.info.text, self.info.color = text, color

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
            self._say(message or "Entrée indisponible.", theme.WARN)
            return
        self._judge = PlayJudge(self.view.score, self.clock.starts)
        self._delay = a.settings_get("play_delay", DEFAULT_DELAY)
        self._wanted = None
        self._start_bar()

    def _start_bar(self):
        self.start_button.mode = "stop"
        self._q = -float(self.clock.count_in) - 0.3 * self.tempo.value / 60  # 0,3 s de marge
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
        self._q += min(0.25, now - self._time) * self.tempo.value / 60
        self._time = now
        due = [c for c in self._clicks if c[0] <= self._q]
        if due:
            del self._clicks[:len(due)]
            # Au micro, pas de clic après le compte à rebours : il serait entendu avec le piano.
            if due[-1][0] < 0:
                app().play_countdown()
            elif self._judge is None or app().note_input.source != MIC:
                app().play_click(accent=due[-1][1])
        tail = self._hear() if self._judge else 0
        if self._q >= self.clock.total + tail:
            self._end_run()
            return
        if self._q < 0:
            left = sum(1 for q, _ in self._clicks if q < 0)
            if left < COUNT_IN:  # premier bip passé
                self.countdown.number = left + 1
            self._bar(0, 0.0)
            return
        self.countdown.go()
        self.played = True
        if due:
            self._say(f"À vous · {int(self.tempo.value)} bpm", theme.ACCENT)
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
            self._say("Passage terminé : recommencez, ou touchez « J'ai terminé ».", theme.GOOD)
        elif not judge.heard:
            self._say("Aucune note entendue : " + (
                "rapprochez le téléphone du piano." if source == MIC else
                "vérifiez que le piano est branché au téléphone."), theme.WARN)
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
        room = self.content.height - self.scroll.height
        if room <= 0:
            return
        bottom, top = (y - self.content.y for y in bounds)
        visible = room * self.scroll.scroll_y
        if bottom < visible or top > visible + self.scroll.height:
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
        self.listen_button.text = "Arrêter"
        both = "" if self.passage["hand"] == BOTH else " des deux mains"
        self._say(f"Écoute{both} · {self.player.audio_tempo} bpm", theme.ACCENT)
        self._follow_bounds = None
        self.player.seek(self._segments[0][0])
        self.player.play()
        self._listen = Clock.schedule_interval(self._track, 0)

    def _load_player(self):
        """Prépare la version MuseScore la plus proche du tempo visé, ou à défaut le son de
        l'appareil ; faux s'il faut d'abord le fabriquer."""
        a = app()
        versions = a.library.audio_versions(a.library.get(self.passage["score_id"]))
        timeline = build_timeline(self.score)
        if not versions:
            return self._load_phone_player(timeline)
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

    def _load_phone_player(self, timeline):
        score_id, passage_id = self.passage["score_id"], self.passage["id"]
        tempo = int(self.target)
        version = app().library.version(score_id)
        if version is None:
            self._say("Partition introuvable.", theme.WARN)
            return False
        path = phone_renderer().find(score_id, version, tempo)
        if path is not None:
            self.player = phone_player(timeline, path, tempo)
            if self.player is None:
                self._say("Son illisible sur cet appareil.", theme.WARN)
            return self.player is not None

        def ready(done):
            if app().sm.current != self.name or self.passage["id"] != passage_id \
                    or self._run is not None or self._asking or self.player is not None:
                return
            if done is None:
                self._say("Le son n'a pas pu être fabriqué.", theme.WARN)
            else:
                self.toggle_listen()

        self._say("Le son se prépare…", theme.ACCENT)
        phone_renderer().request(score_id, version, tempo, timeline, ready)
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
            self.listen_button.text = "Écouter"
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
        view, card = modal("Comment était-ce ?")
        rating = Segmented(options=list(practice.RATING_TITLES.items()), value=practice.GOOD)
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
                                      f"{HAND_TITLES[p['hand']].lower()}")

        card.add_widget(rating)
        card.add_widget(review)
        card.add_widget(label(f"Tempo atteint : {bpm} bpm (visé : {self.target})", size="13sp",
                              color=theme.MUTED, halign="center"))
        card.add_widget(primary("Enregistrer", save))
        card.add_widget(secondary("Continuer à travailler", view.dismiss))
        view.open()
