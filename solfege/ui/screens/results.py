from collections import Counter

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout

from ...core.exercise import (
    CHORDS, CONTENT_TITLES, EAR, INTERVAL_SHORT, INTERVALS, MODE_TITLES, NOTES, TASK_TITLES, TEMPO,
)
from ...core import course, levels
from ...core.i18n import N_, Table, labelled, lower_first, tr, trn
from ...core.journey import FAST, SHAKY, STEADY
from ...core.mastery import diagnose, note_mastery
from ...core.path import answers_task, level_notes, level_progress, track_for
from ...core.notes import position_range, staff_position
from .. import theme
from ..staff import StaffItem, StaffView
from ..widgets import Card, LevelBar, StatTile, app, primary, secondary
from .base import ScrollScreen, fmt_duration, label, section
from .journey import open_journey, start_next

VERDICTS = {FAST: (N_("Vite et juste"), "GOOD"), STEADY: (N_("C'est juste"), "BLUE"),
            SHAKY: (N_("À consolider"), "WARN")}  # titre, couleur du thème

END_REASONS = Table({
    "time": "Temps écoulé",
    "count": "Exercice terminé",
    "gameover": "Plus de vies",
    "quit": "Exercice arrêté",
})


class ResultsScreen(ScrollScreen):
    title = "Résultats"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.outcome = None
        self._footer(False)

    def _footer(self, in_path):
        buttons = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(52))
        if getattr(app(), "daily_index", None) is not None:
            buttons.add_widget(secondary(tr("Recommencer"), self.retry, height=dp(52), icon="again"))
            buttons.add_widget(primary(tr("Suite de la séance"), lambda: app().back_to_daily(),
                                       height=dp(52), icon="next"))
            self.set_footer(buttons)
            return
        if self.outcome:
            subject = levels.SUBJECT_OF[self.outcome.goal]
            buttons.add_widget(secondary(tr("Mon parcours"), lambda: app().back_to_journey(),
                                         height=dp(52), icon="path"))
            buttons.add_widget(primary(tr("Étape suivante"), lambda: start_next(subject), height=dp(52),
                                       icon="next"))
            self.set_footer(buttons)
            return
        if in_path:  # retour au parcours pour voir la progression ou passer au niveau suivant
            buttons.add_widget(secondary(tr("Parcours"), self.back_to_path, height=dp(52), icon="path"))
        else:
            hub = app().exercise_hub() == "exercises"
            buttons.add_widget(secondary(tr("Exercices") if hub else tr("Accueil"),
                                         lambda: app().back_to_hub(), height=dp(52),
                                         icon="notes" if hub else "home"))
        buttons.add_widget(primary(tr("Recommencer"), self.retry, height=dp(52), icon="again"))
        self.set_footer(buttons)

    def open(self, summary, best_before=None, goal_reached_now=False, unlocked=(), outcome=None):
        self.summary, self.outcome = summary, outcome
        c = self.content
        c.clear_widgets()
        naming = app().naming
        self._footer(bool(summary.config.get("path")))

        head = Card()
        task = TASK_TITLES.get(summary.config.get("task", "read"), tr("Lecture"))
        rhythm = summary.mode == "rhythm"
        path_key = summary.config.get("path")
        kind = MODE_TITLES[summary.mode]
        if summary.config.get("content", NOTES) != NOTES:
            kind = f"{CONTENT_TITLES[summary.config['content']]} · {kind}"
        elif summary.config.get("melodic"):
            kind = tr("Groupes de notes · {kind}", kind=kind)
        if path_key:
            level = summary.config.get("level", 0)
            track = track_for(path_key, summary.config["octaves"])
            kind = tr("Parcours {name} · étape {level}", name=lower_first(track.title), level=level + 1)
        numbered = course.label(summary.config.get("goal", ""))
        head.add_widget(label(f"{numbered or f'{task} · {kind}'} · {END_REASONS[summary.end_reason]}",
                              size="13sp", color=theme.MUTED, halign="center"))
        if summary.mode == TEMPO:
            big = trn("{n} note", "{n} notes", summary.score)
        else:
            big = tr("{n} %", n=f"{summary.accuracy * 100:.0f}")
        head.add_widget(label(big, size="44sp", bold=True, halign="center"))
        sub = tr("de réponses justes du premier coup") if summary.mode != TEMPO else tr("trouvées avant de perdre toutes vos vies")
        if rhythm:
            sub = tr("des notes frappées en rythme")
        head.add_widget(label(sub, size="13sp", color=theme.MUTED, halign="center"))
        if summary.mode == TEMPO and best_before is not None and summary.score > best_before:
            head.add_widget(label(tr("Nouveau record ! (précédent : {n})", n=best_before), size="15sp",
                                  color=theme.GOOD, bold=True, halign="center"))
        for key, index in () if outcome else unlocked:  # le parcours le dit mieux, plus bas
            track = track_for(key, summary.config["octaves"])
            if index >= len(track.levels):
                text = tr("Parcours {name} terminé !", name=lower_first(track.title))
            else:
                text = tr("Étape débloquée : {title}", title=f"{track.title} · {track.levels[index].title}")
            head.add_widget(label(text, size="15sp", color=theme.GOOD, bold=True, halign="center"))
        if path_key and not unlocked and not outcome:
            track = track_for(path_key, summary.config["octaves"])
            level = summary.config.get("level", 0)
            mastery = note_mastery(app().storage.answer_rows(task=answers_task(summary.config)))
            notes = level_notes(track, level)
            done = round(level_progress(track, level, mastery) * len(notes))
            head.add_widget(label(labelled(track.levels[level].title, trn(
                "{n} note maîtrisée sur {total}", "{n} notes maîtrisées sur {total}", done, total=len(notes))),
                                  size="14sp", halign="center"))
        if goal_reached_now:
            head.add_widget(label(tr("Objectif du jour atteint"), size="15sp", color=theme.GOOD,
                                  bold=True, halign="center"))
        c.add_widget(head)
        if outcome:
            c.add_widget(self._outcome_card(outcome))

        grid = GridLayout(cols=2, spacing=dp(10), size_hint_y=None)
        grid.bind(minimum_height=grid.setter("height"))
        avg = summary.avg_response_ms
        tiles = [
            (str(summary.score), tr("notes trouvées"), "check"),
            (str(summary.errors), tr("erreurs"), "error"),
            (f"{summary.notes_per_min:.1f}", tr("notes justes / min"), "speed"),
            (f"{avg / 1000:.2f} s" if avg else "–", tr("temps de réponse moyen"), "timed"),
            (fmt_duration(summary.duration_s), tr("durée"), "clock"),
        ]
        if rhythm:
            tiles = [
                (f"{summary.correct}/{summary.answered}", tr("notes frappées en rythme"), "check"),
                (str(summary.errors), tr("erreurs (oubliées ou en trop)"), "error"),
                (f"{avg:.0f} ms" if avg else "–", tr("écart moyen avec le temps"), "timed"),
                (fmt_duration(summary.duration_s), tr("durée"), "clock"),
                (f"{summary.config['bpm']} bpm", "tempo", "speed"),
            ]
        elif summary.mode == TEMPO:
            tiles.append((f"{summary.config['bpm']} bpm", tr("tempo de départ"), "speed"))
        else:
            tiles.append((f"{summary.correct}/{summary.answered}", tr("justes du premier coup"), "count"))
        for value, caption, icon in tiles:
            grid.add_widget(StatTile(value, caption, icon))
        c.add_widget(grid)

        # Notes à revoir : les plus ratées de la séance, sur une portée (avec leurs autres
        # notes pour les intervalles et les accords).
        misses = Counter(
            (q.clef, q.note, q.others) for q in summary.questions if not q.first_try_correct
        )
        content = summary.config.get("content", NOTES)
        if misses:
            card = Card()
            title = {INTERVALS: tr("Intervalles à revoir"), CHORDS: tr("Accords à revoir"),
                     EAR: tr("Notes à réécouter")}.get(content, tr("Notes à revoir"))
            card.add_widget(section(title, "again"))
            worst = [k for k, _ in misses.most_common(6)]
            clefs = sorted({clef for clef, _, _ in worst}, reverse=True)
            sv = StaffView(mode="grand" if len(clefs) == 2 else clefs[0], size_hint_y=None,
                           height=dp(170), max_space=dp(11), min_width_spaces=14,
                           pos_range=list(position_range(summary.config["octaves"])),
                           key_fifths=summary.config.get("key", 0))

            def name(note, others):
                if content == INTERVALS:
                    return INTERVAL_SHORT[abs(others[0].step - note.step) + 1]
                if content == CHORDS:
                    return "-".join(n.name(naming) for n in (note, *others))
                return note.name(naming)

            def fill(*_):
                sv.items = [
                    StaffItem(clef, staff_position(note, clef), sv.slot_x(i, len(worst)),
                              color=theme.BAD, label=f"{name(note, others)} ×{misses[(clef, note, others)]}",
                              label_color=theme.BAD,
                              chord=tuple(staff_position(n, clef) for n in others))
                    for i, (clef, note, others) in enumerate(worst)
                ]

            sv.bind(size=fill)
            card.add_widget(sv)
            task = summary.config.get("task", "read")
            rows = [(q.clef, q.note.step, "", int(q.first_try_correct), q.response_ms, q.first_wrong,
                     task, q.note.alter, q.first_wrong_alter) for q in summary.questions]
            for tip in (diagnose(rows, min_count=2) if content == NOTES else []):
                card.add_widget(label(tip.message, size="13sp", color=theme.WARN))
            c.add_widget(card)
        self.scroll.scroll_y = 1

    @staticmethod
    def _outcome_card(outcome):
        """Ce que l'exercice change dans « Mon parcours »."""
        title, color = VERDICTS[outcome.verdict]
        title = tr(title)
        color = theme.named(color)
        card = Card(spacing=dp(6))
        card.add_widget(label(outcome.title or title, size="19sp", bold=True, color=color))
        card.add_widget(label(outcome.text, size="14sp"))
        subject = levels.SUBJECT_OF[outcome.goal]
        state = open_journey().states[subject]
        card.add_widget(LevelBar(value=state.share, color=theme.GOOD))
        card.add_widget(label(tr("Niveau {number} · {title}", number=state.number, title=state.title) + " : "
                              + tr("{n} %", n=int(state.share * 100)),
                              size="13sp", color=theme.MUTED))
        return card

    def back_to_path(self):
        a = app()
        a.history = ["home"] if a.exercise_hub() == "home" else ["home", "exercises"]
        a.open_path(answers_task(self.summary.config))

    def retry(self):
        if self.summary.mode == "rhythm":
            app().open_rhythm(self.summary.config, history=False)
            return
        from ...core.exercise import ExerciseConfig

        app().start_exercise(ExerciseConfig.from_dict(self.summary.config), history=False)
