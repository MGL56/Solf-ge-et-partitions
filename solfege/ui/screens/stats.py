from datetime import date, datetime, timedelta

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView

from ...core import planning
from ...core.exercise import CONTENT_TITLES, MODE_TITLES, READ, WRITE
from ...core.practice import PRACTICE_MODES
from ...core.mastery import CLEF_NAMES, confusions, diagnose
from ...core.notes import BASS, NAMINGS, TREBLE, note_range, position_range, staff_position
from .. import theme
from ..charts import BarChart, LineChart
from ..staff import StaffItem, StaffView
from ..widgets import Card, DotRow, Segmented, StatTile, app
from .base import ScrollScreen, fmt_duration, label, section

PERIODS = [(7, "7 j"), (30, "30 j"), (90, "90 j"), (0, "Tout")]


def mastery_color(acc):
    """Statut de maîtrise (toujours accompagné du pourcentage écrit)."""
    if acc is None:
        return theme.FAINT
    if acc >= 0.9:
        return theme.GOOD
    if acc >= 0.7:
        return theme.WARN
    return theme.BAD


class StatsScreen(ScrollScreen):
    title = "Statistiques"

    def __init__(self, **kw):
        super().__init__(**kw)
        c = self.content
        self.period = Segmented(options=PERIODS, value=30)
        self.period.bind(value=lambda *_: self.refresh())
        c.add_widget(self.period)

        grid = GridLayout(cols=2, spacing=dp(10), size_hint_y=None)
        grid.bind(minimum_height=grid.setter("height"))
        self.t_sessions = StatTile("", "séances")
        self.t_time = StatTile("", "temps de pratique")
        self.t_acc = StatTile("", "précision (1er coup)")
        self.t_speed = StatTile("", "temps de réponse moyen")
        self.t_streak = StatTile("", "série en cours")
        self.t_compliance = StatTile("", "planning respecté (4 sem.)")
        for t in (self.t_sessions, self.t_time, self.t_acc, self.t_speed, self.t_streak, self.t_compliance):
            grid.add_widget(t)
        c.add_widget(grid)

        self.acc_chart = LineChart(fmt=lambda v: f"{v:.0f} %", y_min=0, y_max=100)
        c.add_widget(self._card("Précision par jour", self.acc_chart))
        self.speed_chart = LineChart(fmt=lambda v: f"{v:.1f} s", color=list(theme.INK))
        c.add_widget(self._card("Temps de réponse moyen par jour", self.speed_chart))
        self.minutes_chart = BarChart(fmt=lambda v: f"{v:.0f}", goal_label="obj.")
        c.add_widget(self._card("Minutes de pratique par jour", self.minutes_chart))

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
        c.add_widget(card)

        self.confusion_card = Card()
        c.add_widget(self.confusion_card)

        self.history = Card()
        c.add_widget(self.history)

    def _card(self, title, widget):
        card = Card()
        card.add_widget(section(title))
        card.add_widget(widget)
        return card

    def on_pre_enter(self, *_):
        self.refresh()

    def refresh(self):
        a = app()
        st = a.storage
        days = self.period.value or None
        today = date.today()
        tot = st.totals(days)
        self.t_sessions.set(str(tot["sessions"]))
        self.t_time.set(fmt_duration(tot["minutes"] * 60) if tot["minutes"] else "0 min")
        self.t_acc.set(f"{tot['accuracy'] * 100:.0f} %" if tot["accuracy"] is not None else "–")
        self.t_speed.set(f"{tot['avg_ms'] / 1000:.2f} s" if tot["avg_ms"] else "–")
        minutes = st.minutes_by_day()
        streak = planning.streak(a.plan, minutes, today)
        self.t_streak.set(f"{streak} séance{'s' if streak > 1 else ''}")
        comp = planning.compliance(a.plan, minutes, today)
        self.t_compliance.set(f"{comp * 100:.0f} %" if comp is not None else "–")

        series = {d["day"]: d for d in st.daily_series(days)}
        if days is None:
            first = min(series) if series else today.isoformat()
            span = max(1, (today - date.fromisoformat(first)).days + 1)
        else:
            span = days
        span = min(span, 365)
        day_list = [today - timedelta(days=span - 1 - i) for i in range(span)]

        def short(d):
            return f"{d.day}/{d.month}"

        acc, speed, mins = [], [], []
        for d in day_list:
            row = series.get(d.isoformat())
            if row and row["accuracy"] is not None:
                acc.append((short(d), row["accuracy"] * 100, f"{short(d)} : {row['accuracy'] * 100:.0f} %"))
            else:
                acc.append((short(d), None, ""))
            if row and row["avg_ms"]:
                speed.append((short(d), row["avg_ms"] / 1000, f"{short(d)} : {row['avg_ms'] / 1000:.2f} s"))
            else:
                speed.append((short(d), None, ""))
            m = row["minutes"] if row else 0
            mins.append((short(d), m, f"{short(d)} : {m:.0f} min"))
        self.acc_chart.data = acc
        self.speed_chart.y_min = 0
        self.speed_chart.data = speed
        self.minutes_chart.goal = a.plan.goal_minutes
        self.minutes_chart.data = mins
        self._refresh_mastery()
        self._refresh_history()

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

    def _refresh_history(self):
        h = self.history
        h.clear_widgets()
        h.add_widget(section("Dernières séances"))
        sessions = app().storage.recent_sessions(15)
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
                title = f"Parcours · niveau {s['config'].get('level', 0) + 1}"
            if s["config"].get("task") == WRITE:
                title = f"Écriture · {title}"
            left.add_widget(label(title, size="14sp", bold=True, height=dp(20)))
            if s["mode"] in PRACTICE_MODES:  # travail au piano : pas de notes comptées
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
