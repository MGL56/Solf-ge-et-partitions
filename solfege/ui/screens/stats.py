from datetime import date, datetime, timedelta

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView

from ...core import planning, theory
from ...core.exercise import (
    CHORDS, CONTENT_TITLES, EAR, INTERVALS, MODE_TITLES, READ, TASK_TITLES, WRITE,
)
from ...core.practice import PIECE, PRACTICE_MODES, SCALE
from ...core.theory import THEORY
from ...core.mastery import CLEF_NAMES, confusions, diagnose
from ...core.notes import BASS, NAMINGS, TREBLE, note_range, position_range, staff_position
from ...core.pieces import AT_TEMPO, HAND_TITLES, progress
from ...core.storage import SOLFEGE
from .. import theme
from ..charts import BarChart, LineChart
from ..staff import StaffItem, StaffView
from ..widgets import Card, DotRow, LevelBar, Segmented, StatTile, app, primary
from .base import ScrollScreen, fmt_duration, label, section
from .pieces import (
    TapCard, by_hand, chevron, hands_legend, open_book, passage_title, progress_bars, text_column,
)

PERIODS = [(7, "7 j"), (30, "30 j"), (90, "90 j"), (0, "Tout")]
GENERAL = "general"
TABS = [(GENERAL, "Général"), (SOLFEGE, "Solfège"), (PIECE, "Morceaux")]
KIND_TITLES = {SOLFEGE: "Exercices de solfège", PIECE: "Morceaux",
               SCALE: "Gammes et arpèges"}
KIND_COLORS = {SOLFEGE: theme.TEAL, PIECE: theme.ACCENT, SCALE: theme.OCHRE}
EXERCISES = {READ: "Lecture de notes", WRITE: "Écriture de notes", INTERVALS: CONTENT_TITLES[INTERVALS],
             CHORDS: CONTENT_TITLES[CHORDS], EAR: "À l'oreille", "rhythm": TASK_TITLES["rhythm"]}
MAX_DIFFICULT = 4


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


def count_text(n, word):
    return f"{n} {word}{'s' if n > 1 else ''}"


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
    """Trois onglets : la pratique en général, le solfège, les morceaux."""

    title = "Progrès"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.tab = Segmented(options=TABS, value=GENERAL)
        self.tab.bind(value=self._tab_changed)
        self.content.add_widget(self.tab)
        self.period = Segmented(options=PERIODS, value=30, height=dp(36))
        self.period.bind(value=lambda *_: self.refresh())
        self.content.add_widget(self.period)
        self.panel = None
        self.panels = {GENERAL: self._build_general(), SOLFEGE: self._build_solfege(),
                       PIECE: self._build_pieces()}

    # -------------------------------------------------------- construction
    @staticmethod
    def _column():
        box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(12))
        box.bind(minimum_height=box.setter("height"))
        return box

    @staticmethod
    def _tiles(box, *captions):
        grid = GridLayout(cols=2, spacing=dp(10), size_hint_y=None)
        grid.bind(minimum_height=grid.setter("height"))
        tiles = [StatTile("", caption) for caption in captions]
        for t in tiles:
            grid.add_widget(t)
        box.add_widget(grid)
        return tiles

    def _build_general(self):
        box = self._column()
        self.t_time, self.t_sessions, self.t_streak, self.t_compliance = self._tiles(
            box, "temps de pratique", "séances", "série en cours", "planning respecté (4 sem.)")
        self.minutes_chart = BarChart(fmt=lambda v: f"{v:.0f}", goal_label="obj.")
        box.add_widget(self._card("Minutes de pratique par jour", self.minutes_chart))
        self.split_card = Card()
        box.add_widget(self.split_card)
        self.history = Card()
        box.add_widget(self.history)
        return box

    def _build_solfege(self):
        box = self._column()
        self.t_s_time, self.t_s_sessions, self.t_acc, self.t_speed = self._tiles(
            box, "temps d'exercice", "séances", "précision (1er coup)", "temps de réponse moyen")
        self.acc_chart = LineChart(fmt=lambda v: f"{v:.0f} %", y_min=0, y_max=100)
        box.add_widget(self._card("Précision par jour", self.acc_chart))
        self.exercise_card = Card()
        box.add_widget(self.exercise_card)
        self.speed_chart = LineChart(fmt=lambda v: f"{v:.1f} s", color=list(theme.INK), y_min=0)
        box.add_widget(self._card("Temps de réponse moyen par jour", self.speed_chart))
        self.theory_card = TapCard(lambda: app().go("theory"))
        box.add_widget(self.theory_card)

        card = Card()
        card.add_widget(section("Maîtrise par note"))
        self.task_choice = Segmented(options=[(READ, "Lecture"), (WRITE, "Écriture")], value=READ)
        self.task_choice.bind(value=lambda *_: self._refresh_mastery())
        card.add_widget(self.task_choice)
        self.clef_choice = Segmented(options=[(TREBLE, "Clé de sol"), (BASS, "Clé de fa")], value=TREBLE)
        self.clef_choice.bind(value=lambda *_: self._refresh_mastery())
        card.add_widget(self.clef_choice)
        hs = ScrollView(do_scroll_y=False, size_hint_y=None, height=dp(200), bar_width=dp(3))
        self.mastery = StaffView(size_hint=(None, None), height=dp(196), width=dp(760),
                                 pos_range=list(position_range(3)), max_space=dp(10), min_width_spaces=10)
        hs.add_widget(self.mastery)
        card.add_widget(hs)
        legend = DotRow(height=dp(34), dot_size=dp(14), dots=[
            (theme.GOOD, theme.GOOD, "≥ 90 %"), (theme.WARN, theme.WARN, "70–89 %"),
            (theme.BAD, theme.BAD, "< 70 %"), (theme.FAINT, theme.FAINT, "pas de données"),
        ])
        card.add_widget(legend)
        card.add_widget(label("Chiffre sous chaque note : % de réponses justes du premier coup. "
                              "Faites défiler la portée horizontalement.", size="12sp", color=theme.MUTED))
        box.add_widget(card)

        self.confusion_card = Card()
        box.add_widget(self.confusion_card)
        return box

    def _build_pieces(self):
        """Le contenu dépend des morceaux : il est refait à chaque affichage."""
        return self._column()

    def _card(self, title, widget):
        card = Card()
        card.add_widget(section(title))
        card.add_widget(widget)
        return card

    # ----------------------------------------------------------- affichage
    def on_pre_enter(self, *_):
        self.refresh()

    def _tab_changed(self, *_):
        self.refresh()
        self.scroll.scroll_y = 1

    def refresh(self):
        panel = self.panels[self.tab.value]
        if panel is not self.panel:
            if self.panel is not None:
                self.content.remove_widget(self.panel)
            self.content.add_widget(panel)
            self.panel = panel
        {GENERAL: self._refresh_general, SOLFEGE: self._refresh_solfege,
         PIECE: self._refresh_pieces}[self.tab.value]()

    @property
    def days(self):
        return self.period.value or None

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
            short = f"{d.day}/{d.month}"
            out.append((short, v, f"{short} : {fmt(v)}" if v is not None else ""))
        return out

    # ------------------------------------------------------------- général
    def _refresh_general(self):
        a = app()
        st = a.storage
        today = date.today()
        tot = st.totals(self.days)
        self.t_time.set(minutes_text(tot["minutes"]))
        self.t_sessions.set(str(tot["sessions"]))
        minutes = a.solfege_minutes()
        where = " solfège" if a.piece_plan.since else ""
        self.t_streak.set(count_text(planning.streak(a.plan, minutes, today), "séance"),
                          "série en cours" + where)
        self.t_compliance.set(percent(planning.compliance(a.plan, minutes, today)),
                              f"planning{where or ' respecté'} (4 sem.)")
        # Avec deux plannings, l'objectif du solfège ne vaut pas pour le temps total.
        self.minutes_chart.goal = None if where else a.plan.goal_minutes
        self.minutes_chart.data = self._chart_data(
            {d["day"]: d["minutes"] for d in st.daily_series(self.days)}, lambda v: f"{v:.0f} min", 0)

        card = self.split_card
        card.clear_widgets()
        card.add_widget(section("Répartition du temps"))
        for kind, title in KIND_TITLES.items():
            spent = st.totals(self.days, kind=kind)["minutes"]
            card.add_widget(bar_row(title, minutes_text(spent),
                                    spent / tot["minutes"] if tot["minutes"] else 0, KIND_COLORS[kind]))
        self._fill_history(self.history, st.recent_sessions(15))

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
        card.add_widget(section("Précision par exercice"))
        stats = st.exercise_stats(self.days)
        for key, title in EXERCISES.items():
            if key in stats:
                n, acc = stats[key]
                card.add_widget(bar_row(title, f"{percent(acc)} · {count_text(n, 'réponse')}", acc,
                                        mastery_color(acc)))
        if not stats:
            card.add_widget(label("Aucun exercice sur la période.", size="13sp", color=theme.MUTED))

        card = self.theory_card
        card.clear_widgets()
        card.add_widget(section("Théorie"))
        course = theory.Progress(st)
        done, count = course.done_count(), len(theory.LESSONS)
        card.add_widget(bar_row("Leçons acquises", f"{done} sur {count}", done / count,
                                theme.GOOD if done == count else theme.OCHRE))
        lesson = course.next_lesson()
        if lesson:
            card.add_widget(label(f"Prochaine leçon : {lesson.title}", size="13sp", color=theme.MUTED))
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
            card.add_widget(label("Pas encore de morceau", size="17sp", bold=True))
            card.add_widget(label("Choisissez une partition à apprendre : son avancement, le temps "
                                  "passé et les passages difficiles s'afficheront ici.", size="14sp",
                                  color=theme.MUTED))
            card.add_widget(primary("Choisir un morceau", lambda: a.go("library")))
            box.add_widget(card)
            return
        since = (date.today() - timedelta(days=self.days - 1)).isoformat() if self.days else ""
        tracks = {p["score_id"]: book.tracks(p["score_id"]) for p in pieces}
        played = [t for rows in tracks.values() for t in rows if not t["silent"]]
        ready = sum(1 for t in played if t["status"] == AT_TEMPO)
        for tile, value in zip(
                self._tiles(box, "temps sur les morceaux", "séances", "passages au tempo",
                            "notes justes"),
                (minutes_text(tot["minutes"]), str(tot["sessions"]), f"{ready} sur {len(played)}",
                 percent(book.stats(since=since)["accuracy"]))):
            tile.set(value)
        plan = a.piece_plan
        chart = BarChart(fmt=lambda v: f"{v:.0f}", goal_label="obj.",
                         goal=plan.goal_minutes if plan.since else None)
        chart.data = self._chart_data(
            {d["day"]: d["minutes"] for d in a.storage.daily_series(self.days, kind=PIECE)},
            lambda v: f"{v:.0f} min", 0)
        box.add_widget(self._card("Minutes sur les morceaux par jour", chart))

        difficult = book.difficult()[:MAX_DIFFICULT]
        if difficult:
            box.add_widget(section("À retravailler"))
        titles = {p["score_id"]: p["title"] for p in pieces}
        for t in difficult:
            box.add_widget(self._difficult_row(t, titles[t["score_id"]]))
        if pieces:
            box.add_widget(section("Mes morceaux"))
            if any(len(by_hand(rows)) > 1 for rows in tracks.values()):
                box.add_widget(hands_legend())
        for piece in pieces:
            box.add_widget(self._piece_card(book, piece, tracks[piece["score_id"]], since))
        box.add_widget(label("Un passage compte une fois par main, puis mains ensemble. Les notes "
                             "justes sont comptées quand l'appli écoute votre piano.",
                             size="12sp", color=theme.MUTED))

    def _difficult_row(self, t, piece_title):
        """Passage jugé difficile la dernière fois : le toucher lance le travail."""
        card = TapCard(lambda: app().open_passage(t["id"], t["hand"]), orientation="horizontal",
                       padding=(dp(14), dp(10)), spacing=dp(12))
        card.add_widget(text_column(
            label(passage_title(t, app().load_score(t["score_id"])), size="15sp", bold=True),
            label(f"{HAND_TITLES[t['hand']]} · difficile {t['hard']} fois", size="13sp",
                  color=theme.ACCENT),
            label(piece_title, size="13sp", color=theme.MUTED)))
        card.add_widget(chevron())
        return card

    def _piece_card(self, book, piece, tracks, since):
        score_id, target = piece["score_id"], piece["target_bpm"]
        stats = book.stats(score_id, since)
        card = TapCard(lambda: app().open_notebook(score_id))
        head = BoxLayout(size_hint_y=None, spacing=dp(8))
        head.bind(minimum_height=head.setter("height"))
        head.add_widget(text_column(label(piece["title"], size="16sp", bold=True)))
        head.add_widget(label(percent(progress(tracks, target)), size="18sp", bold=True, halign="right",
                              size_hint_x=None, width=dp(64), pos_hint={"center_y": 0.5}))
        card.add_widget(head)
        card.add_widget(progress_bars(tracks, target))
        if not stats["sessions"]:
            card.add_widget(label("Pas travaillé sur la période." if since else "Pas encore travaillé.",
                                  size="13sp", color=theme.MUTED))
            return card
        last = date.fromisoformat(stats["last_day"])
        facts = [minutes_text(stats["seconds"] / 60), count_text(stats["sessions"], "séance"),
                 f"dernière le {last.day}/{last.month}"]
        card.add_widget(label(" · ".join(facts), size="13sp", color=theme.MUTED))
        facts = []
        if stats["best_bpm"]:
            facts.append(f"Tempo réussi : {stats['best_bpm']} sur {target} bpm")
        if stats["accuracy"] is not None:
            facts.append(f"{percent(stats['accuracy'])} de notes justes")
        if facts:
            card.add_widget(label(" · ".join(facts), size="13sp", color=theme.MUTED))
        history = {d: v * 100 for d, v in book.progress_by_day(score_id).items() if d >= since}
        if len(history) > 1:
            chart = LineChart(fmt=lambda v: f"{v:.0f} %", y_min=0, y_max=100, height=dp(130))
            chart.data = self._chart_data(history, lambda v: f"{v:.0f} %")
            card.add_widget(label("Avancement jour par jour", size="13sp", bold=True))
            card.add_widget(chart)
        return card

    # ------------------------------------------------------ maîtrise (solfège)
    def _refresh_mastery(self):
        clef = self.clef_choice.value
        stats = {step: (n, acc) for c, step, n, acc, _ in app().storage.note_stats(
            clef, self.period.value or None, task=self.task_choice.value)}
        notes = note_range(clef, 3)
        sv = self.mastery
        sv.mode = clef
        sv.width = dp(10) * (2.6 * len(notes) + 7)
        items = []
        for i, note in enumerate(notes):
            n, acc = stats.get(note.step, (0, None))
            lbl = f"{acc * 100:.0f}" if acc is not None else "–"
            items.append(StaffItem(clef, staff_position(note, clef), 0, color=mastery_color(acc),
                                   label=lbl, label_color=theme.INK if acc is not None else theme.FAINT))
        self._mastery_items = items
        sv.unbind(size=self._place_mastery)
        sv.bind(size=self._place_mastery)
        self._place_mastery()
        self._refresh_confusions()

    def _refresh_confusions(self):
        a = app()
        task = self.task_choice.value
        rows = a.storage.answer_rows(task=task, days=self.period.value or None)
        card = self.confusion_card
        card.clear_widgets()
        card.add_widget(section(f"Confusions fréquentes · {'écriture' if task == WRITE else 'lecture'}"))
        tips = diagnose(rows)
        for tip in tips:
            card.add_widget(label(tip.message, size="13sp", color=theme.WARN))
        found = confusions(rows)
        if not found and not tips:
            card.add_widget(label("Aucune confusion récurrente sur la période.", size="13sp",
                                  color=theme.MUTED))
            return
        naming = a.naming
        for cf in found:
            row = BoxLayout(size_hint_y=None, height=dp(26))
            given = ("mauvaise octave" if cf.given == cf.note.letter
                     else NAMINGS[naming][cf.given])
            row.add_widget(label(f"{cf.note.label(naming)} ({CLEF_NAMES[cf.clef]}) → {given}",
                                 size="14sp", height=dp(26)))
            row.add_widget(label(f"{cf.count} fois sur {cf.attempts}", size="13sp", color=theme.MUTED,
                                 halign="right", height=dp(26), size_hint_x=None, width=dp(110)))
            card.add_widget(row)

    def _place_mastery(self, *_):
        sv = self.mastery
        n = len(self._mastery_items)
        for i, it in enumerate(self._mastery_items):
            it.x = sv.slot_x(i, n)
        sv.items = list(self._mastery_items)

    # ---------------------------------------------------------- historique
    def _fill_history(self, h, sessions):
        h.clear_widgets()
        h.add_widget(section("Dernières séances"))
        if not sessions:
            h.add_widget(label("Aucune séance enregistrée pour l'instant.", size="13sp", color=theme.MUTED))
            return
        for s in sessions:
            when = datetime.fromisoformat(s["started_at"])
            acc = s["correct"] / s["answered"] * 100 if s["answered"] else 0
            row = BoxLayout(size_hint_y=None, height=dp(44))
            left = BoxLayout(orientation="vertical")
            title = MODE_TITLES.get(s["mode"], s["mode"])
            content = s["config"].get("content", "notes")
            if content != "notes":
                title = f"{CONTENT_TITLES[content]} · {title}"
            elif s["config"].get("melodic"):
                title = f"Groupes · {title}"
            if s["config"].get("path"):
                title = f"Parcours · étape {s['config'].get('level', 0) + 1}"
            if s["config"].get("task") == WRITE:
                title = f"Écriture · {title}"
            left.add_widget(label(title, size="14sp", bold=True, height=dp(20)))
            if s["mode"] in (*PRACTICE_MODES, THEORY):  # piano ou leçon : pas de notes comptées
                left.add_widget(label(f"{when.day}/{when.month} {when:%H:%M} · "
                                      f"{s['config'].get('title', '')}", size="12sp",
                                      color=theme.MUTED, height=dp(20), shorten=True))
                row.add_widget(left)
                row.add_widget(label(fmt_duration(s["duration_s"]), size="13sp", halign="right",
                                     height=dp(44), size_hint_x=None, width=dp(90)))
                h.add_widget(row)
                continue
            clefs = "+".join("Sol" if c == TREBLE else "Fa" for c in s["config"].get("clefs", []))
            left.add_widget(label(f"{when.day}/{when.month} {when:%H:%M} · {clefs} · "
                                  f"{s['config'].get('octaves', 1)} oct. · {fmt_duration(s['duration_s'])}",
                                  size="12sp", color=theme.MUTED, height=dp(20), shorten=True))
            row.add_widget(left)
            row.add_widget(label(f"{acc:.0f} %\n{s['score']} notes", size="13sp", halign="right",
                                 height=dp(44), size_hint_x=None, width=dp(76)))
            h.add_widget(row)
