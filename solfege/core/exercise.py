"""Moteur des exercices, indépendant de l'interface.

Le temps est toujours injecté (``now`` en secondes, horloge monotone) pour
que la logique soit testable et que l'UI n'ait qu'à appeler ``update``.

Quatre modes :

* ``timed``  – durée fixée, page statique de N notes renouvelée une fois finie ;
* ``scroll`` – défilement continu : chaque note doit être trouvée avant
  d'atteindre la ligne de lecture ;
* ``count``  – nombre de notes à trouver, pages statiques ;
* ``tempo``  – contre-la-montre : les notes apparaissent sur la pulsation,
  une toutes les ``beats_per_note`` temps ; il faut répondre avant la note
  suivante. Une erreur ou un dépassement coûte une vie, game over à 0 vie.

Dans les modes ``timed``, ``count`` et ``scroll`` une mauvaise réponse est
comptée mais la note reste à trouver (apprentissage par correction). En
``tempo`` on passe à la note suivante.
"""
from __future__ import annotations

import time as _time
from dataclasses import asdict, dataclass, field
from typing import Optional

from .notes import Note, NoteGenerator

TIMED, SCROLL, COUNT, TEMPO = "timed", "scroll", "count", "tempo"
MODES = (TIMED, SCROLL, COUNT, TEMPO)
MODE_TITLES = {
    TIMED: "Temps limité",
    SCROLL: "Défilement continu",
    COUNT: "Nombre de notes",
    TEMPO: "Contre-la-montre",
}
MODE_DESCRIPTIONS = {
    TIMED: "Une page de notes fixe qui se renouvelle, pendant une durée choisie.",
    SCROLL: "Les notes défilent : trouvez-les avant la ligne de lecture.",
    COUNT: "Trouvez un nombre de notes donné, le plus vite possible.",
    TEMPO: "Un tempo, un temps limité par note et un nombre de vies.",
}

# Lecture : on lit la note et on la joue au clavier.
# Écriture : on lit le nom et on place la note sur la portée.
READ, WRITE = "read", "write"
TASK_TITLES = {READ: "Lecture", WRITE: "Écriture"}
WRITE_MODES = (TIMED, COUNT, TEMPO)  # le défilement n'a pas de sens en écriture
WRITE_DESCRIPTIONS = {
    TIMED: "Placez sur la portée les notes demandées, pendant une durée choisie.",
    COUNT: "Écrivez un nombre de notes donné, le plus vite possible.",
    TEMPO: "Écrivez chaque note avant la pulsation suivante, avec des vies.",
}

# Défilement : nombre de notes visibles entre l'apparition et la ligne de lecture.
SCROLL_VISIBLE_NOTES = 5
# Une note est manquée quand elle dépasse la ligne de lecture de cette fraction.
SCROLL_MISS_MARGIN = 0.12
# Accélération du contre-la-montre : +N bpm à chaque page terminée.
TEMPO_ACCELERATION_BPM = 4

PENDING, CURRENT, CORRECT, WRONG, MISSED = "pending", "current", "correct", "wrong", "missed"


@dataclass
class ExerciseConfig:
    mode: str = TIMED
    clefs: tuple[str, ...] = ("treble",)
    octaves: int = 1
    duration_s: int = 120  # timed, scroll
    page_size: int = 8  # timed, count, tempo
    note_count: int = 30  # count
    scroll_npm: int = 30  # scroll : notes par minute
    bpm: int = 60  # tempo
    beats_per_note: int = 2  # tempo
    max_errors: int = 3  # tempo : nombre de vies
    accelerate: bool = False  # tempo
    adaptive: bool = False
    task: str = READ
    exact_octave: bool = False  # écriture : la hauteur exacte est exigée

    def to_dict(self) -> dict:
        data = asdict(self)
        data["clefs"] = list(self.clefs)
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "ExerciseConfig":
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        if "clefs" in known:
            known["clefs"] = tuple(known["clefs"])
        return cls(**known)


@dataclass
class Question:
    id: int
    clef: str
    note: Note
    created_at: float  # temps d'exercice (secondes)
    shown_at: Optional[float] = None  # quand la note est devenue la cible
    answered_at: Optional[float] = None
    status: str = PENDING
    errors: int = 0
    first_wrong: Optional[int] = None  # 1re lettre donnée à tort

    @property
    def resolved(self) -> bool:
        return self.status in (CORRECT, WRONG, MISSED)

    @property
    def first_try_correct(self) -> bool:
        return self.status == CORRECT and self.errors == 0

    @property
    def response_ms(self) -> Optional[float]:
        if self.answered_at is None or self.shown_at is None:
            return None
        return (self.answered_at - self.shown_at) * 1000


@dataclass
class AnswerEvent:
    question: Question
    kind: str  # "correct", "wrong", "timeout", "missed"
    given: Optional[int] = None


@dataclass
class SessionSummary:
    mode: str
    config: dict
    duration_s: float
    answered: int
    correct: int  # trouvées du premier coup
    errors: int
    end_reason: str
    score: int
    avg_response_ms: Optional[float]
    questions: list[Question] = field(default_factory=list)

    @property
    def accuracy(self) -> float:
        return self.correct / self.answered if self.answered else 0.0

    @property
    def notes_per_min(self) -> float:
        return self.correct / (self.duration_s / 60) if self.duration_s > 0 else 0.0


class Exercise:
    def __init__(self, config: ExerciseConfig, generator: NoteGenerator, clock=_time.monotonic):
        self.config = config
        self.generator = generator
        self.clock = clock
        self.questions: list[Question] = []
        self.page: list[Question] = []
        self.finished = False
        self.end_reason: Optional[str] = None
        self.bpm = config.bpm
        self.lives = config.max_errors
        self.error_count = 0
        self._next_id = 0
        self._start: Optional[float] = None
        self._paused_at: Optional[float] = None
        self._paused_total = 0.0
        self._last_spawn = 0.0
        self._end_t: Optional[float] = None
        self._next_slot: Optional[float] = None  # tempo : prochaine note sur la grille
        self.slot_start = 0.0  # tempo : début de la case de temps courante

    # ------------------------------------------------------------- temps
    def t(self, now: Optional[float] = None) -> float:
        """Temps d'exercice écoulé, pauses exclues."""
        if self._start is None:
            return 0.0
        if self._end_t is not None:
            return self._end_t
        now = self.clock() if now is None else now
        if self._paused_at is not None:
            now = self._paused_at
        return now - self._start - self._paused_total

    @property
    def paused(self) -> bool:
        return self._paused_at is not None

    def pause(self, now: Optional[float] = None):
        if self._paused_at is None and not self.finished:
            self._paused_at = self.clock() if now is None else now

    def resume(self, now: Optional[float] = None):
        if self._paused_at is not None:
            now = self.clock() if now is None else now
            self._paused_total += now - self._paused_at
            self._paused_at = None

    # ------------------------------------------------------------ cycle
    def start(self, now: Optional[float] = None):
        self._start = self.clock() if now is None else now
        if self.config.mode == SCROLL:
            # On pré-remplit la portée pour ne pas attendre la 1re note.
            interval = self.scroll_interval
            for k in range(3, 0, -1):
                self._spawn(-k * interval)
            self._last_spawn = -interval
            self._promote(0.0)
        else:
            self._new_page(0.0)

    @property
    def scroll_interval(self) -> float:
        return 60.0 / self.config.scroll_npm

    @property
    def scroll_travel(self) -> float:
        """Durée entre l'apparition d'une note et la ligne de lecture."""
        return SCROLL_VISIBLE_NOTES * self.scroll_interval

    @property
    def note_time_limit(self) -> float:
        return self.config.beats_per_note * 60.0 / self.bpm

    @property
    def current(self) -> Optional[Question]:
        source = self.questions if self.config.mode == SCROLL else self.page
        return next((q for q in source if q.status == CURRENT), None)

    def _spawn(self, at: float) -> Question:
        clef, note = self.generator.next()
        q = Question(self._next_id, clef, note, created_at=at)
        self._next_id += 1
        self.questions.append(q)
        return q

    def _new_page(self, at: float):
        size = self.config.page_size
        if self.config.mode == COUNT:
            size = min(size, self.config.note_count - self.answered_count)
        self.page = [self._spawn(at) for _ in range(size)]
        self._promote(at)

    def _promote(self, at: float):
        source = self.questions if self.config.mode == SCROLL else self.page
        if any(q.status == CURRENT for q in source):
            return
        nxt = next((q for q in source if q.status == PENDING), None)
        if nxt is not None:
            nxt.status = CURRENT
            nxt.shown_at = at
            self.slot_start = at

    def scroll_progress(self, q: Question, now: Optional[float] = None) -> float:
        """0 = apparition à droite, 1 = sur la ligne de lecture."""
        return (self.t(now) - q.created_at) / self.scroll_travel

    # ---------------------------------------------------------- compteurs
    @property
    def answered_count(self) -> int:
        return sum(1 for q in self.questions if q.resolved)

    @property
    def correct_count(self) -> int:
        return sum(1 for q in self.questions if q.first_try_correct)

    @property
    def found_count(self) -> int:
        return sum(1 for q in self.questions if q.status == CORRECT)

    def remaining_time(self, now: Optional[float] = None) -> Optional[float]:
        if self.config.mode in (TIMED, SCROLL):
            return max(0.0, self.config.duration_s - self.t(now))
        return None

    def note_time_left(self, now: Optional[float] = None) -> Optional[float]:
        """Contre-la-montre : fraction de temps restant pour la note courante."""
        if self.config.mode != TEMPO or self.current is None:
            return None
        elapsed = self.t(now) - self.current.shown_at
        return max(0.0, 1 - elapsed / self.note_time_limit)

    # ------------------------------------------------------------ actions
    def answer(self, letter: int, now: Optional[float] = None) -> Optional[AnswerEvent]:
        """Lecture : la lettre jouée au clavier (0 = Do … 6 = Si)."""
        q = self.current
        return self._judge(q is not None and letter == q.note.letter, letter, now)

    def answer_note(self, note: Note, now: Optional[float] = None) -> Optional[AnswerEvent]:
        """Écriture : la note placée sur la portée.

        Juste si c'est la même lettre (n'importe quelle octave) ou, avec
        ``exact_octave``, exactement la même hauteur.
        """
        return self._judge(self.accepts(note), note.letter, now)

    def accepts(self, note: Note) -> bool:
        """Écriture : la note placée répond-elle à la question courante ? (sans la juger)"""
        q = self.current
        if q is None:
            return False
        if self.config.exact_octave:
            return note.step == q.note.step
        return note.letter == q.note.letter

    def _judge(self, ok: bool, letter: int, now: Optional[float]) -> Optional[AnswerEvent]:
        if self.finished or self.paused:
            return None
        t = self.t(now)
        q = self.current
        if q is None:
            return None
        if ok:
            q.status = CORRECT
            q.answered_at = t
            event = AnswerEvent(q, "correct", letter)
        else:
            q.errors += 1
            self.error_count += 1
            if q.first_wrong is None:
                q.first_wrong = letter
            event = AnswerEvent(q, "wrong", letter)
            if self.config.mode == TEMPO:
                q.status = WRONG
                q.answered_at = t
                self._lose_life(t)
        if q.resolved and not self.finished:
            if self.config.mode == TEMPO:
                # On attend la pulsation suivante pour présenter la note.
                self._next_slot = q.shown_at + self.note_time_limit
            else:
                self._advance(t)
        return event

    def _lose_life(self, t: float):
        self.lives -= 1
        if self.lives <= 0:
            self._finish("gameover", t)

    def _advance(self, t: float):
        if self.finished:
            return
        mode = self.config.mode
        if mode == COUNT and self.answered_count >= self.config.note_count:
            self._finish("count", t)
            return
        if mode == SCROLL:
            self._promote(t)
            return
        if all(q.resolved for q in self.page):
            if mode == TEMPO and self.config.accelerate:
                self.bpm += TEMPO_ACCELERATION_BPM
            self._new_page(t)
        else:
            self._promote(t)

    def update(self, now: Optional[float] = None) -> list[AnswerEvent]:
        """À appeler régulièrement : gère fin de temps, dépassements, apparitions."""
        if self.finished or self.paused or self._start is None:
            return []
        t = self.t(now)
        events: list[AnswerEvent] = []
        mode = self.config.mode

        if mode == TEMPO:
            for _ in range(1000):  # rattrape plusieurs cases si l'appli a gelé
                if self.finished:
                    break
                if self._next_slot is not None and t >= self._next_slot:
                    slot, self._next_slot = self._next_slot, None
                    self._advance(slot)
                    continue
                q = self.current
                if q is not None and t - q.shown_at >= self.note_time_limit:
                    deadline = q.shown_at + self.note_time_limit
                    q.status = MISSED
                    q.answered_at = deadline
                    self.error_count += 1
                    events.append(AnswerEvent(q, "timeout"))
                    self._lose_life(deadline)
                    self._advance(deadline)
                    continue
                break

        elif mode == SCROLL:
            while self._last_spawn + self.scroll_interval <= t:
                self._last_spawn += self.scroll_interval
                self._spawn(self._last_spawn)
            for q in self.questions:
                if not q.resolved and self.scroll_progress(q, now) > 1 + SCROLL_MISS_MARGIN:
                    q.status = MISSED
                    q.answered_at = t
                    if q.shown_at is None:
                        q.shown_at = t
                    self.error_count += 1
                    events.append(AnswerEvent(q, "missed"))
            self._promote(t)

        if mode in (TIMED, SCROLL) and t >= self.config.duration_s:
            self._finish("time", min(t, self.config.duration_s))
        return events

    def quit(self, now: Optional[float] = None):
        self._finish("quit", self.t(now))

    def _finish(self, reason: str, t: float):
        if not self.finished:
            self.finished = True
            self.end_reason = reason
            self._end_t = t

    # ------------------------------------------------------------ bilan
    def summary(self) -> SessionSummary:
        resolved = [q for q in self.questions if q.resolved]
        times = [q.response_ms for q in resolved if q.status == CORRECT and q.response_ms]
        duration = self.t()
        if self.config.mode in (TIMED, SCROLL):
            duration = min(duration, self.config.duration_s)
        return SessionSummary(
            mode=self.config.mode,
            config=self.config.to_dict(),
            duration_s=duration,
            answered=len(resolved),
            correct=sum(1 for q in resolved if q.first_try_correct),
            errors=self.error_count,
            end_reason=self.end_reason or "quit",
            score=self.found_count,
            avg_response_ms=sum(times) / len(times) if times else None,
            questions=resolved,
        )
