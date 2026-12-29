"""Théorie : liste des leçons, lecture d'une leçon et questions de fin de leçon."""
import threading

from kivy.clock import Clock
from kivy.graphics import Color, Ellipse, Rectangle
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget

from ...core import theory
from ...core.exercise import ExerciseConfig
from ...core.i18n import tr, trn
from ...core.notes import Note
from .. import theme
from ..staff import text_texture
from ..theory_view import (
    LessonKeyboard, ListenButton, Sequence, block_widgets, play_sounds,
)
from ..widgets import Card, LevelBar, app, draw_check, primary, secondary
from .base import ScrollScreen, label, section
from .exercises import link_card

LISTEN_DELAY = 0.4  # s avant de jouer une question à écouter


class LessonBadge(Widget):
    """Numéro de la leçon, ou une coche quand elle est acquise."""

    def __init__(self, number, done, **kw):
        super().__init__(size_hint=(None, None), size=(dp(32), dp(32)),
                         pos_hint={"center_y": 0.5}, **kw)
        self.number, self.done = number, done
        self.bind(pos=self._draw, size=self._draw)

    def _draw(self, *_):
        self.canvas.clear()
        cx, cy = self.center
        with self.canvas:
            if self.done:
                draw_check(cx, cy, self.width, theme.GOOD, theme.ON_ACCENT)
            else:
                Color(*theme.OCHRE_SOFT)
                Ellipse(pos=self.pos, size=self.size)
                Color(*theme.OCHRE)
                tex = text_texture(str(self.number), dp(14), bold=True)
                x, y = round(cx - tex.width / 2), round(cy - tex.height / 2)
                Rectangle(texture=tex, pos=(x, y), size=tex.size)


class LessonRow(ButtonBehavior, Card):
    def __init__(self, number, lesson, best, on_open=None, **kw):
        super().__init__(padding=(dp(14), dp(12)), spacing=dp(12), **kw)
        self.orientation = "horizontal"
        self.on_open = on_open or (lambda: app().open_lesson(lesson.id))
        done = best is not None and best >= theory.PASS_MARK
        self.add_widget(LessonBadge(number, done))
        texts = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(2),
                          pos_hint={"center_y": 0.5})
        texts.bind(minimum_height=texts.setter("height"))
        texts.add_widget(label(lesson.title, size="16sp", bold=True))
        texts.add_widget(label(lesson.summary, size="13sp", color=theme.MUTED))
        if best is not None and not done:
            texts.add_widget(label(tr("À revoir · {best} / {total}", best=best, total=theory.QUESTIONS), size="13sp",
                                   color=theme.OCHRE))
        self.add_widget(texts)
        self.bind(state=lambda _w, s: setattr(
            self, "bg", theme.ACCENT_SOFT if s == "down" else theme.CARD))

    def on_release(self):
        self.on_open()


class TheoryScreen(ScrollScreen):
    title = "Théorie"

    def on_pre_enter(self, *_):
        progress = theory.Progress(app().storage)
        best = progress.best()
        c = self.content
        c.clear_widgets()

        total, done = len(theory.LESSONS), progress.done_count()
        card = Card()
        head = trn("{n} leçon acquise sur {total}", "{n} leçons acquises sur {total}", done,
                   total=total)
        card.add_widget(label(head, size="16sp", bold=True))
        card.add_widget(LevelBar(value=done / total, color=theme.GOOD))
        following = progress.next_lesson()
        if following:
            card.add_widget(label(tr("À suivre : {title}", title=following.title), size="14sp", color=theme.MUTED))
            card.add_widget(primary(tr("Continuer") if best else tr("Commencer"),
                                    lambda: app().open_lesson(following.id), icon="play"))
        else:
            card.add_widget(label(tr("Toutes les leçons sont acquises. Vous pouvez les relire quand "
                                     "vous voulez."), size="14sp", color=theme.MUTED))
        c.add_widget(card)

        c.add_widget(link_card("notes", tr("Aide-mémoire"), tr("Toutes les notes en clé de sol et de fa."),
                               lambda: app().go("help"), padding=(dp(14), dp(12))))
        number = 0
        for i, chapter in enumerate(theory.CHAPTERS, 1):
            c.add_widget(section(f"{i}. {chapter.title}"))
            for lesson in chapter.lessons:
                number += 1
                c.add_widget(LessonRow(number, lesson, best.get(lesson.id)))


def start_practice(practice):
    """Ouvre l'exercice conseillé. Les réglages habituels de l'utilisateur ne changent pas."""
    a = app()
    if practice.kind == "exercise":
        a.start_exercise(ExerciseConfig(**practice.params))
    elif practice.kind == "rhythm":
        a.open_rhythm({**practice.params, "guided": True})
    elif practice.kind == "path":
        a.open_path()
    else:
        a.go(practice.kind)


class SoundScreen(ScrollScreen):
    """Écran avec des figures sonores : le son s'arrête quand on le quitte."""

    def on_leave(self, *_):
        Sequence.stop_current()

    def app_paused(self):
        Sequence.stop_current()

    def prepare(self, midis):
        threading.Thread(target=app().prepare_sounds, args=(sorted(set(midis)),),
                         daemon=True).start()


class LessonScreen(SoundScreen):
    title = "Leçon"

    def open(self, lesson):
        self.lesson = lesson
        a = app()
        self.topbar.title = lesson.title
        sound = a.settings_get("sound", True)
        c = self.content
        c.clear_widgets()
        midis = [72]
        for part in lesson.parts:
            card = Card(spacing=dp(12))
            card.add_widget(label(theory.fill(part.title, a.naming), size="18sp", bold=True))
            for block in part.blocks:
                for w in block_widgets(block, a.naming, sound):
                    card.add_widget(w)
                if isinstance(block, (theory.Staff, theory.Keys)):
                    midis += [m for group in block.sounds() for m in group]
                if isinstance(block, theory.Keys):  # toutes les touches sonnent
                    low, high = Note.parse(block.low).midi, Note.parse(block.high).midi
                    midis += range(low, high + 1)
            c.add_widget(card)
        if lesson.practice and a.daily_index is None:  # la séance du jour a ses propres exercices
            c.add_widget(secondary(lesson.practice.title, lambda: start_practice(lesson.practice),
                                   icon="play"))
        self.set_footer(primary(tr("Répondre à {n} questions", n=theory.QUESTIONS),
                                lambda: a.open_quiz(lesson), height=dp(52), icon="quiz"))
        self.scroll.scroll_y = 1
        self.prepare(midis)


class QuizScreen(SoundScreen):
    title = "Questions"

    def open(self, lesson):
        self.lesson = lesson
        self.topbar.title = lesson.title
        self.sound = app().settings_get("sound", True)
        self.questions = lesson.questions(sound=self.sound)
        self.index = self.correct = 0
        self.prepare([m for q in self.questions for group in q.sounds for m in group]
                     + list(range(60, 84)))
        self.show()

    # ------------------------------------------------------------- question
    def show(self):
        Sequence.stop_current()
        q = self.question = self.questions[self.index]
        naming = app().naming
        self.answered = False
        c = self.content
        c.clear_widgets()
        c.add_widget(label(tr("Question {n} sur {total}", n=self.index + 1, total=len(self.questions)), size="13sp",
                           color=theme.MUTED))
        c.add_widget(LevelBar(value=self.index / len(self.questions)))
        card = self.card = Card(spacing=dp(12))
        card.add_widget(label(theory.fill(q.prompt, naming), size="18sp", bold=True))
        if q.figure is not None:
            for w in block_widgets(q.figure, naming, self.sound, listen=False):
                w.disabled = True  # toucher la note donnerait la réponse à l'oreille
                card.add_widget(w)
        if q.sounds:
            self.listen = ListenButton(lambda done: play_sounds(q.sounds, on_end=done))
            card.add_widget(self.listen)
            Clock.schedule_once(lambda *_: self._autoplay(q), LISTEN_DELAY)
        self.buttons = []
        self.keyboard = None
        if q.key:
            self.keyboard = LessonKeyboard(theory.Keys("C4", "B4"), naming, height=dp(170))
            self.keyboard.on_answer = self._answer_key
            card.add_widget(self.keyboard)
        for i, choice in enumerate(q.choices):
            b = secondary(theory.fill(choice, naming), lambda i=i: self._answer(i), height=dp(50))
            self.buttons.append(b)
            card.add_widget(b)
        c.add_widget(card)
        self.set_footer(Widget(size_hint_y=None, height=dp(52)))
        self.scroll.scroll_y = 1

    def _autoplay(self, q):
        if (app().sm.current == "quiz" and self.question is q and not self.answered
                and self.listen.sequence is None):
            self.listen.toggle()

    def _answer(self, i):
        if self.answered:
            return
        q = self.question
        ok = i == q.answer
        for k, b in enumerate(self.buttons):
            if k == q.answer:
                b.bg, b.fg, b.border_color = theme.GOOD, theme.ON_ACCENT, (0, 0, 0, 0)
            elif k == i:
                b.bg, b.fg, b.border_color = theme.BAD, theme.ON_ACCENT, (0, 0, 0, 0)
        self._feedback(ok)

    def _answer_key(self, step, alter):
        app().play_note(Note(step, alter).midi)
        if self.answered:
            return
        q = self.question
        ok = q.right_key(step, alter)
        if not ok:
            self.keyboard.flash((step, alter), theme.BAD, 1.2)
        white, black = theory.key_of(q.key)
        self.keyboard.keys = [(28 + white % 7, black)]
        self.keyboard.marks = {self.keyboard.keys[0]: q.key.name(app().naming)}
        self.keyboard.light(0)
        self._feedback(ok)

    def _feedback(self, ok):
        self.answered = True
        self.correct += ok
        q, naming = self.question, app().naming
        head = tr("Exact.") if ok else tr("La bonne réponse : {answer}.", answer=theory.fill(q.solution, naming))
        self.card.add_widget(label(head, size="16sp", bold=True,
                                   color=theme.GOOD if ok else theme.BAD))
        if q.explain:
            self.card.add_widget(label(theory.fill(q.explain, naming), size="14sp"))
        last = self.index == len(self.questions) - 1
        self.set_footer(primary(tr("Voir le résultat") if last else tr("Question suivante"), self._next,
                                height=dp(52), icon="check" if last else "next"))
        # L'explication s'ajoute sous les réponses : on la montre si elle dépasse.
        Clock.schedule_once(lambda *_: self._reveal(), 0.05)

    def _reveal(self):
        if self.content.height > self.scroll.height:
            self.scroll.scroll_y = 0

    def _next(self):
        self.index += 1
        if self.index < len(self.questions):
            self.show()
        else:
            self._result()

    # ------------------------------------------------------------- résultat
    def _result(self):
        Sequence.stop_current()
        a, lesson = app(), self.lesson
        progress = theory.Progress(a.storage)
        progress.record(lesson.id, self.correct)
        passed = self.correct >= theory.PASS_MARK
        c = self.content
        c.clear_widgets()
        card = Card(spacing=dp(12))
        card.add_widget(label(f"{self.correct} / {len(self.questions)}", size="34sp", bold=True,
                              halign="center", color=theme.GOOD if passed else theme.OCHRE))
        card.add_widget(label(tr("Leçon acquise") if passed else tr("Encore un petit effort"),
                              size="18sp", bold=True, halign="center"))
        if not passed:
            card.add_widget(label(tr("Il faut {n} bonnes réponses pour valider la "
                                     "leçon. Relisez-la, puis réessayez : les questions changent.", n=theory.PASS_MARK),
                                  size="14sp", color=theme.MUTED, halign="center"))
        c.add_widget(card)
        in_daily = a.daily_index is not None
        if lesson.practice and not in_daily:
            card = Card(spacing=dp(12))
            card.add_widget(label(tr("Pour vous entraîner"), size="14sp", color=theme.MUTED))
            card.add_widget(secondary(lesson.practice.title,
                                      lambda: start_practice(lesson.practice), icon="play"))
            c.add_widget(card)
        c.add_widget(secondary(tr("Refaire des questions"), self._restart, icon="quiz"))
        following = theory.after(lesson)
        back = tr("Mon parcours") if a.exercise_hub() == "journey" else tr("Toutes les leçons")
        back_icon = "path" if a.exercise_hub() == "journey" else "book"
        if in_daily:
            if not passed:
                c.add_widget(secondary(tr("Relire la leçon"), lambda: a.open_lesson(lesson.id),
                                       icon="book"))
            footer = primary(tr("Retour à la séance"), a.back_to_daily, height=dp(52), icon="next")
        elif not passed:
            c.add_widget(secondary(back, self._to_list, icon=back_icon))
            footer = primary(tr("Relire la leçon"), lambda: a.open_lesson(lesson.id), height=dp(52),
                             icon="book")
        elif following:
            c.add_widget(secondary(back, self._to_list, icon=back_icon))
            footer = primary(tr("Suite : {title}", title=following.title), lambda: a.open_lesson(following.id),
                             height=dp(52), icon="next")
        else:
            footer = primary(back, self._to_list, height=dp(52), icon=back_icon)
        self.set_footer(footer)
        self.scroll.scroll_y = 1

    def _restart(self):
        self.open(self.lesson)

    def _to_list(self):
        if app().exercise_hub() == "journey":
            app().back_to_journey()
            return
        app().history = ["home"]
        app().sm.current = "theory"
