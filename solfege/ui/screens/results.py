from collections import Counter

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout

from ...core.exercise import MODE_TITLES, TASK_TITLES, TEMPO
from ...core.notes import position_range, staff_position
from .. import theme
from ..staff import StaffItem, StaffView
from ..widgets import Card, StatTile, app, primary, secondary
from .base import ScrollScreen, fmt_duration, label, section

END_REASONS = {
    "time": "Temps écoulé",
    "count": "Exercice terminé",
    "gameover": "Game over",
    "quit": "Exercice arrêté",
}


class ResultsScreen(ScrollScreen):
    title = "Résultats"

    def __init__(self, **kw):
        super().__init__(**kw)
        buttons = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(52))
        buttons.add_widget(secondary("Accueil", lambda: app().go("home", history=False), height=dp(52)))
        buttons.add_widget(primary("Recommencer", self.retry, height=dp(52)))
        self.set_footer(buttons)

    def open(self, summary, best_before=None, goal_reached_now=False):
        self.summary = summary
        c = self.content
        c.clear_widgets()
        naming = app().naming

        head = Card()
        task = TASK_TITLES[summary.config.get("task", "read")]
        head.add_widget(label(f"{task} · {MODE_TITLES[summary.mode]} · {END_REASONS[summary.end_reason]}",
                              size="13sp", color=theme.MUTED, halign="center"))
        if summary.mode == TEMPO:
            big = f"{summary.score} note{'s' if summary.score > 1 else ''}"
        else:
            big = f"{summary.accuracy * 100:.0f} %"
        head.add_widget(label(big, size="44sp", bold=True, halign="center"))
        sub = "de réponses justes du premier coup" if summary.mode != TEMPO else "trouvées avant le game over"
        head.add_widget(label(sub, size="13sp", color=theme.MUTED, halign="center"))
        if summary.mode == TEMPO and best_before is not None and summary.score > best_before:
            head.add_widget(label(f"Nouveau record ! (précédent : {best_before})", size="15sp",
                                  color=theme.GOOD, bold=True, halign="center"))
        if goal_reached_now:
            head.add_widget(label("Objectif du jour atteint", size="15sp", color=theme.GOOD,
                                  bold=True, halign="center"))
        c.add_widget(head)

        grid = GridLayout(cols=2, spacing=dp(10), size_hint_y=None)
        grid.bind(minimum_height=grid.setter("height"))
        avg = summary.avg_response_ms
        tiles = [
            (str(summary.score), "notes trouvées"),
            (str(summary.errors), "erreurs"),
            (f"{summary.notes_per_min:.1f}", "notes justes / min"),
            (f"{avg / 1000:.2f} s" if avg else "–", "temps de réponse moyen"),
            (fmt_duration(summary.duration_s), "durée"),
        ]
        if summary.mode == TEMPO:
            tiles.append((f"{summary.config['bpm']} bpm", "tempo de départ"))
        else:
            tiles.append((f"{summary.correct}/{summary.answered}", "justes du premier coup"))
        for value, caption in tiles:
            grid.add_widget(StatTile(value, caption))
        c.add_widget(grid)

        # Notes à revoir : les plus ratées de la séance, sur une portée.
        misses = Counter(
            (q.clef, q.note) for q in summary.questions if not q.first_try_correct
        )
        if misses:
            card = Card()
            card.add_widget(section("Notes à revoir"))
            worst = [k for k, _ in misses.most_common(6)]
            clefs = sorted({clef for clef, _ in worst}, reverse=True)
            sv = StaffView(mode="grand" if len(clefs) == 2 else clefs[0], size_hint_y=None,
                           height=dp(170), max_space=dp(11), min_width_spaces=14,
                           pos_range=list(position_range(summary.config["octaves"])))

            def fill(*_):
                sv.items = [
                    StaffItem(clef, staff_position(note, clef), sv.slot_x(i, len(worst)),
                              color=theme.BAD, label=f"{note.name(naming)} ×{misses[(clef, note)]}",
                              label_color=theme.BAD)
                    for i, (clef, note) in enumerate(worst)
                ]

            sv.bind(size=fill)
            card.add_widget(sv)
            c.add_widget(card)
        self.scroll.scroll_y = 1

    def retry(self):
        from ...core.exercise import ExerciseConfig

        app().start_exercise(ExerciseConfig.from_dict(self.summary.config), history=False)
