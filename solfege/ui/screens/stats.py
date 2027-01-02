from datetime import date, datetime, timedelta

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView

from ...core import theory
from ...core.exercise import (
    CHORDS, CONTENT_TITLES, EAR, INTERVALS, MODE_TITLES, READ, TASK_TITLES, WRITE,
)
from ...core.i18n import Options, Table, labelled, short_date, tr, trn
from ...core.practice import PIECE, PRACTICE_MODES
from ...core.theory import THEORY
from ...core.mastery import CLEF_NAMES, confusions, diagnose
from ...core.notes import BASS, TREBLE, letter_names, note_range, position_range, staff_position
from ...core.pieces import AT_TEMPO, HAND_TITLES, progress
from ...core.storage import SOLFEGE, average_accuracy
from .. import theme
from ..charts import BarChart, LineChart
from ..staff import StaffItem, StaffView
from ..widgets import (
    SUBJECT_ICONS, Card, DotRow, FoldPanel, LevelBar, Segmented, StatTile, app, keep_place, primary,
)
from .base import ScrollScreen, fmt_duration, label, section
from .pieces import (
    TapCard, by_hand, chevron, hands_legend, open_book, passage_title, progress_bars, text_column,
)

PERIODS = Options([(7, "7 j"), (30, "30 j"), (90, "90 j"), (0, "Tout")])  # choisie dans les Réglages
PERIOD_SETTING, DEFAULT_PERIOD = "stats_days", 30
TABS = Options([(SOLFEGE, "Solfège"), (PIECE, "Morceaux")])
EXERCISES = Table({READ: "Lecture de notes", WRITE: "Écriture de notes", INTERVALS: "Intervalles",
                   CHORDS: "Accords", EAR: "À l'oreille", "rhythm": "Lecture rythmique"})
MAX_DIFFICULT = 4
MAX_HISTORY = 15


def mastery_color(acc):
    """Statut de maîtrise (toujours accompagné du pourcentage écrit)."""
    if acc is None:
        return theme.FAINT
    if acc >= 0.9:
        return theme.GOOD
    if acc >= 0.7:
        return theme.WARN
    return theme.BAD


def percent(value):
    return f"{value * 100:.0f} %" if value is not None else "–"


def minutes_text(minutes):
    """Durée arrondie à la minute."""
    return fmt_duration(round(minutes) * 60) if minutes >= 0.5 else "0 min"


def bar_row(title, detail, value, color):
    """Ligne titre / valeur, avec une barre dessous."""
    col = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(36), spacing=dp(4))
    head = BoxLayout(size_hint_y=None, height=dp(24))
    head.add_widget(label(title, size="14sp", height=dp(24), shorten=True))
    head.add_widget(label(detail, size="13sp", color=theme.MUTED, halign="right", height=dp(24),
                          size_hint_x=None, width=dp(150)))
    col.add_widget(head)
    col.add_widget(LevelBar(value=value, color=color))
    return col


class StatsScreen(ScrollScreen):
    """Deux onglets : le solfège et les morceaux."""

    title = "Progrès"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.tab = Segmented(options=TABS, icons=SUBJECT_ICONS, value=SOLFEGE)
        self.tab.bind(value=self._tab_changed)
        self.content.add_widget(self.tab)
        self.period = label("", size="13sp", color=theme.MUTED, halign="center")
        self.content.add_widget(self.period)
        self.panel = None
        self.history = FoldPanel(tr("Historique des séances"), self.scroll, self._fill_history,
                                 self._last_session, icon="history")  # sous l'onglet affiché
        self.sessions = []
        self.panels = {SOLFEGE: self._build_solfege(), PIECE: self._build_pieces()}

    # -------------------------------------------------------- construction
    @staticmethod
    def _column():
        box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(12))
        box.bind(minimum_height=box.setter("height"))
        return box

    @staticmethod
    def _tiles(box, *tiles):
        """``tiles`` : ``(légende, icône)``."""
        grid = GridLayout(cols=2, spacing=dp(10), size_hint_y=None)
        grid.bind(minimum_height=grid.setter("height"))
        tiles = [StatTile("", caption, icon) for caption, icon in tiles]
        for t in tiles:
            grid.add_widget(t)
        box.add_widget(grid)
        return tiles

    def _build_solfege(self):
        box = self._column()
        self.t_s_time, self.t_s_sessions, self.t_acc, self.t_speed = self._tiles(
            box, (tr("temps d'exercice"), "clock"), (tr("séances"), "days_done"),
            (tr("précision (1er coup)"), "count"), (tr("temps de réponse moyen"), "timed"))
        self.acc_chart = LineChart(fmt=lambda v: f"{v:.0f} %", y_min=0, y_max=100)
        box.add_widget(self._card(tr("Précision par jour"), self.acc_chart, "stats"))
        self.exercise_card = Card()
        box.add_widget(self.exercise_card)
        self.speed_chart = LineChart(fmt=lambda v: f"{v:.1f} s", color=list(theme.INK), y_min=0)
        box.add_widget(self._card(tr("Temps de réponse moyen par jour"), self.speed_chart, "timed"))
        self.theory_card = TapCard(lambda: app().go("theory"))
        box.add_widget(self.theory_card)

        card = Card()
        card.add_widget(section(tr("Maîtrise par note"), "note"))
        self.task_choice = Segmented(options=[(READ, tr("Lecture")), (WRITE, tr("Écriture"))], value=READ)
        # Les confusions, plus bas, changent de hauteur : sans cela, la page glisserait.
        self.task_choice.bind(
            value=lambda *_: keep_place(self.scroll, self.task_choice, self._refresh_mastery))
        card.add_widget(self.task_choice)
        self.mastery = {}  # clé → portée
        self.averages = {}  # clé → pourcentage moyen, en face du nom
        for clef, title in ((TREBLE, tr("Clé de sol")), (BASS, tr("Clé de fa"))):
            # Le nom reste en place quand la portée, clé comprise, défile.
            head = BoxLayout(size_hint_y=None, height=dp(24))
            head.add_widget(label(title, size="13sp", bold=True, height=dp(24)))
            average = self.averages[clef] = label("", size="13sp", bold=True, halign="right",
                                                  height=dp(24))
            head.add_widget(average)
            card.add_widget(head)
            hs = ScrollView(do_scroll_y=False, size_hint_y=None, height=dp(180), bar_width=dp(3))
            view = self.mastery[clef] = StaffView(
                mode=clef, size_hint=(None, None), height=dp(176), width=dp(760),
                pos_range=list(position_range(3)), max_space=dp(10), min_width_spaces=10)
            view.bind(size=self._place_mastery)
            hs.add_widget(view)
            card.add_widget(hs)
        legend = DotRow(height=dp(34), dot_size=dp(14), dots=[
            (theme.GOOD, theme.GOOD, "≥ 90 %"), (theme.WARN, theme.WARN, "70–89 %"),
            (theme.BAD, theme.BAD, "< 70 %"), (theme.FAINT, theme.FAINT, tr("pas de données")),
        ])
        card.add_widget(legend)
        card.add_widget(label(tr("Chiffre sous chaque note : % de réponses justes du premier coup. "
                                 "Faites défiler chaque portée horizontalement."), size="12sp", color=theme.MUTED))
        box.add_widget(card)

        self.confusion_card = Card()
        box.add_widget(self.confusion_card)
        return box

    def _build_pieces(self):
        """Le contenu dépend des morceaux : il est refait à chaque affichage."""
        return self._column()

    def _card(self, title, widget, icon):
        card = Card()
        card.add_widget(section(title, icon))
        card.add_widget(widget)
        return card

    # ----------------------------------------------------------- affichage
    def on_pre_enter(self, *_):
        self.history.fold()  # à chaque ouverture
        self.refresh()

    def _tab_changed(self, *_):
        self.history.fold()  # à chaque ouverture
        self.refresh()
        self.scroll.scroll_y = 1

    def refresh(self):
        days = self.days
        self.period.text = tr("Sur les {n} derniers jours", n=days) if days else tr("Depuis le début")
        panel = self.panels[self.tab.value]
        if panel is not self.panel:
            if self.panel is not None:
                self.content.remove_widget(self.panel)
                self.content.remove_widget(self.history)
            self.content.add_widget(panel)
            self.panel = panel
        {SOLFEGE: self._refresh_solfege, PIECE: self._refresh_pieces}[self.tab.value]()
        self._refresh_history()

    @property
    def days(self):
        """Période choisie dans les Réglages ; ``None`` : depuis le début."""
        return app().settings_get(PERIOD_SETTING, DEFAULT_PERIOD) or None

    def _chart_data(self, values, fmt, empty=None):
        """Un point par jour de la période ; ``values`` : ``{jour ISO: valeur}``."""
        today = date.today()
        span = self.days
        if span is None:
            first = date.fromisoformat(min(values)) if values else today
            span = min(365, max(1, (today - first).days + 1))
        out = []
        for i in range(span):
            d = today - timedelta(days=span - 1 - i)
            v = values.get(d.isoformat(), empty)
            short = short_date(d)
            out.append((short, v, labelled(short, fmt(v)) if v is not None else ""))
        return out

    # ------------------------------------------------------------- solfège
    def _refresh_solfege(self):
        st = app().storage
        tot = st.totals(self.days, kind=SOLFEGE)
        self.t_s_time.set(minutes_text(tot["minutes"]))
        self.t_s_sessions.set(str(tot["sessions"]))
        self.t_acc.set(percent(tot["accuracy"]))
        self.t_speed.set(f"{tot['avg_ms'] / 1000:.2f} s" if tot["avg_ms"] else "–")
        series = st.daily_series(self.days, kind=SOLFEGE)
        self.acc_chart.data = self._chart_data(
            {d["day"]: d["accuracy"] * 100 for d in series if d["accuracy"] is not None},
            lambda v: f"{v:.0f} %")
        self.speed_chart.data = self._chart_data(
            {d["day"]: d["avg_ms"] / 1000 for d in series if d["avg_ms"]}, lambda v: f"{v:.2f} s")

        card = self.exercise_card
        card.clear_widgets()
        card.add_widget(section(tr("Précision par exercice"), "count"))
        stats = st.exercise_stats(self.days)
        for key, title in EXERCISES.items():
            if key in stats:
                n, acc = stats[key]
                card.add_widget(bar_row(title, f"{percent(acc)} · {trn("{n} réponse", "{n} réponses", n)}", acc,
                                        mastery_color(acc)))
        if not stats:
            card.add_widget(label(tr("Aucun exercice sur la période."), size="13sp", color=theme.MUTED))

        card = self.theory_card
        card.clear_widgets()
        card.add_widget(section(tr("Théorie"), "book"))
        course = theory.Progress(st)
        done, count = course.done_count(), len(theory.LESSONS)
        card.add_widget(bar_row(tr("Leçons acquises"), tr("{n} sur {total}", n=done, total=count), done / count,
                                theme.GOOD if done == count else theme.OCHRE))
        lesson = course.next_lesson()
        if lesson:
            card.add_widget(label(tr("Prochaine leçon : {title}", title=lesson.title), size="13sp", color=theme.MUTED))
        self._refresh_mastery()

    # ------------------------------------------------------------ morceaux
    def _refresh_pieces(self):
        a = app()
        box = self.panel
        box.clear_widgets()
        book = open_book()
        pieces = book.pieces()
        tot = a.storage.totals(self.days, kind=PIECE)
        if not pieces and not tot["sessions"]:
            card = Card()
            card.add_widget(label(tr("Pas encore de morceau"), size="17sp", bold=True))
            card.add_widget(label(tr("Choisissez une partition à apprendre : son avancement, le temps "
                                     "passé et les passages difficiles s'afficheront ici."), size="14sp",
                                  color=theme.MUTED))
            card.add_widget(primary(tr("Choisir un morceau"), lambda: a.go("library"), icon="piano"))
            box.add_widget(card)
            return
        since = (date.today() - timedelta(days=self.days - 1)).isoformat() if self.days else ""
        tracks = {p["score_id"]: book.tracks(p["score_id"]) for p in pieces}
        played = [t for rows in tracks.values() for t in rows if not t["silent"]]
        ready = sum(1 for t in played if t["status"] == AT_TEMPO)
        for tile, value in zip(
                self._tiles(box, (tr("temps sur les morceaux"), "clock"), (tr("séances"), "days_done"),
                            (tr("passages au tempo"), "speed"), (tr("notes justes"), "count")),
                (minutes_text(tot["minutes"]), str(tot["sessions"]), tr("{n} sur {total}", n=ready, total=len(played)),
                 percent(book.stats(since=since)["accuracy"]))):
            tile.set(value)
        plan = a.piece_plan
        chart = BarChart(fmt=lambda v: f"{v:.0f}", goal_label=tr("obj."),
                         goal=plan.goal_minutes if plan.since else None)
        chart.data = self._chart_data(
            {d["day"]: d["minutes"] for d in a.storage.daily_series(self.days, kind=PIECE)},
            lambda v: f"{v:.0f} min", 0)
        box.add_widget(self._card(tr("Minutes sur les morceaux par jour"), chart, "clock"))

        difficult = book.difficult()[:MAX_DIFFICULT]
        if difficult:
            box.add_widget(section(tr("À rejouer"), "again"))
        titles = {p["score_id"]: p["title"] for p in pieces}
        for t in difficult:
            box.add_widget(self._difficult_row(t, titles[t["score_id"]]))
        if pieces:
            box.add_widget(section(tr("Mes morceaux"), "piano"))
            if any(len(by_hand(rows)) > 1 for rows in tracks.values()):
                box.add_widget(hands_legend())
        for piece in pieces:
            box.add_widget(self._piece_card(book, piece, tracks[piece["score_id"]], since))
        box.add_widget(label(tr("Un passage compte une fois par main, puis mains ensemble. Les notes "
                                "justes sont comptées quand l'appli écoute votre piano."),
                             size="12sp", color=theme.MUTED))

    def _difficult_row(self, t, piece_title):
        """Passage jugé difficile la dernière fois : le toucher lance le travail."""
        card = TapCard(lambda: app().open_passage(t["id"], t["hand"]), orientation="horizontal",
                       padding=(dp(14), dp(10)), spacing=dp(12))
        card.add_widget(text_column(
            label(passage_title(t, app().load_score(t["score_id"])), size="15sp", bold=True),
            label(f"{HAND_TITLES[t['hand']]} · " + trn("difficile {n} fois", "difficile {n} fois", t["hard"]), size="13sp",
                  color=theme.ACCENT),
            label(piece_title, size="13sp", color=theme.MUTED)))
        card.add_widget(chevron())
        return card

    def _piece_card(self, book, piece, tracks, since):
        score_id, target = piece["score_id"], piece["target_bpm"]
        stats = book.stats(score_id, since)
        card = TapCard(lambda: app().open_library(score_id))
        head = BoxLayout(size_hint_y=None, spacing=dp(8))
        head.bind(minimum_height=head.setter("height"))
        head.add_widget(text_column(label(piece["title"], size="16sp", bold=True)))
        head.add_widget(label(percent(progress(tracks, target)), size="18sp", bold=True, halign="right",
                              size_hint_x=None, width=dp(64), pos_hint={"center_y": 0.5}))
        card.add_widget(head)
        card.add_widget(progress_bars(tracks, target))
        if not stats["sessions"]:
            card.add_widget(label(tr("Pas joué sur la période.") if since else tr("Pas encore joué."),
                                  size="13sp", color=theme.MUTED))
            return card
        last = date.fromisoformat(stats["last_day"])
        facts = [minutes_text(stats["seconds"] / 60), trn("{n} séance", "{n} séances", stats["sessions"]),
                 tr("dernière le {date}", date=short_date(last))]
        card.add_widget(label(" · ".join(facts), size="13sp", color=theme.MUTED))
        facts = []
        if stats["best_bpm"]:
            facts.append(tr("Tempo réussi : {n} sur {total} bpm", n=stats['best_bpm'], total=target))
        if stats["accuracy"] is not None:
            facts.append(tr("{share} de notes justes", share=percent(stats['accuracy'])))
        if facts:
            card.add_widget(label(" · ".join(facts), size="13sp", color=theme.MUTED))
        history = {d: v * 100 for d, v in book.progress_by_day(score_id).items() if d >= since}
        if len(history) > 1:
            chart = LineChart(fmt=lambda v: f"{v:.0f} %", y_min=0, y_max=100, height=dp(130))
            chart.data = self._chart_data(history, lambda v: f"{v:.0f} %")
            card.add_widget(label(tr("Avancement jour par jour"), size="13sp", bold=True))
            card.add_widget(chart)
        return card

    # ------------------------------------------------------ maîtrise (solfège)
    def _refresh_mastery(self):
        for clef, view in self.mastery.items():
            rows = app().storage.note_stats(clef, self.days, task=self.task_choice.value)
            stats = {step: acc for _, step, _, acc, _ in rows}
            mean = average_accuracy(rows)
            self.averages[clef].text = (tr("{share} en moyenne", share=percent(mean))
                                        if mean is not None else "")
            self.averages[clef].color = mastery_color(mean)
            notes = note_range(clef, 3)
            items = []
            for note in notes:
                acc = stats.get(note.step)
                lbl = f"{acc * 100:.0f}" if acc is not None else "–"
                items.append(StaffItem(clef, staff_position(note, clef), 0, color=mastery_color(acc),
                                       label=lbl, label_color=theme.INK if acc is not None else theme.FAINT))
            view.items = items
            view.width = dp(10) * (2.6 * len(notes) + 7)
            self._place_mastery(view)
        self._refresh_confusions()

    def _refresh_confusions(self):
        a = app()
        task = self.task_choice.value
        rows = a.storage.answer_rows(task=task, days=self.days)
        card = self.confusion_card
        card.clear_widgets()
        card.add_widget(section(tr("Confusions fréquentes") + " · " + TASK_TITLES[task],
                                "error"))
        tips = diagnose(rows)
        for tip in tips:
            card.add_widget(label(tip.message, size="13sp", color=theme.WARN))
        found = confusions(rows)
        if not found and not tips:
            card.add_widget(label(tr("Aucune confusion récurrente sur la période."), size="13sp",
                                  color=theme.MUTED))
            return
        naming = a.naming
        for cf in found:
            row = BoxLayout(size_hint_y=None, height=dp(26))
            given = (tr("mauvaise octave") if cf.given == cf.note.letter
                     else letter_names(naming)[cf.given])
            row.add_widget(label(f"{cf.note.label(naming)} ({CLEF_NAMES[cf.clef]}) → {given}",
                                 size="14sp", height=dp(26)))
            row.add_widget(label(tr("{n} fois sur {total}", n=cf.count, total=cf.attempts), size="13sp", color=theme.MUTED,
                                 halign="right", height=dp(26), size_hint_x=None, width=dp(110)))
            card.add_widget(row)

    @staticmethod
    def _place_mastery(view, *_):
        for i, it in enumerate(view.items):
            it.x = view.slot_x(i, len(view.items))
        view.items = list(view.items)

    # ---------------------------------------------------------- historique
    def _refresh_history(self):
        """Dernières séances de l'onglet, dépliées en touchant la ligne."""
        self.sessions = app().storage.recent_sessions(MAX_HISTORY, kind=self.tab.value)
        if not self.sessions:
            self.content.remove_widget(self.history)
            return
        if not self.history.parent:
            self.content.add_widget(self.history)
        self.history.refresh()

    def _last_session(self):
        if not self.sessions:
            return ""
        last = datetime.fromisoformat(self.sessions[0]["started_at"])
        return tr("Dernière séance le {date} à {time}", date=short_date(last), time=f"{last:%H:%M}")

    def _fill_history(self, body):
        card = Card()
        body.add_widget(card)
        for s in self.sessions:
            when = datetime.fromisoformat(s["started_at"])
            acc = s["correct"] / s["answered"] * 100 if s["answered"] else 0
            row = BoxLayout(size_hint_y=None, height=dp(44))
            left = BoxLayout(orientation="vertical")
            title = MODE_TITLES.get(s["mode"], s["mode"])
            content = s["config"].get("content", "notes")
            if content != "notes":
                title = f"{CONTENT_TITLES[content]} · {title}"
            elif s["config"].get("melodic"):
                title = tr("Groupes · {title}", title=title)
            if s["config"].get("path"):
                title = tr("Parcours · étape {n}", n=s['config'].get('level', 0) + 1)
            if s["config"].get("task") == WRITE:
                title = tr("Écriture · {title}", title=title)
            left.add_widget(label(title, size="14sp", bold=True, height=dp(20)))
            if s["mode"] in (*PRACTICE_MODES, THEORY):  # piano ou leçon : pas de notes comptées
                left.add_widget(label(f"{short_date(when)} {when:%H:%M} · "
                                      f"{s['config'].get('title', '')}", size="12sp",
                                      color=theme.MUTED, height=dp(20), shorten=True))
                row.add_widget(left)
                row.add_widget(label(fmt_duration(s["duration_s"]), size="13sp", halign="right",
                                     height=dp(44), size_hint_x=None, width=dp(90)))
                card.add_widget(row)
                continue
            clefs = "+".join(tr("Sol") if c == TREBLE else tr("Fa") for c in s["config"].get("clefs", []))
            left.add_widget(label(f"{short_date(when)} {when:%H:%M} · {clefs} · {s['config'].get('octaves', 1)} "
                                  + tr("oct.") + " · "
                                  + fmt_duration(s["duration_s"]),
                                  size="12sp", color=theme.MUTED, height=dp(20), shorten=True))
            row.add_widget(left)
            row.add_widget(label(tr("{n} %", n=f"{acc:.0f}") + "\n"
                                 + trn("{n} note", "{n} notes", s["score"]), size="13sp", halign="right",
                                 height=dp(44), size_hint_x=None, width=dp(76)))
            card.add_widget(row)
