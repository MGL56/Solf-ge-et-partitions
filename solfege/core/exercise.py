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

Dans les ``FINISH_STAFF_MODES``, la fin du temps ne coupe pas l'exercice : on finit les notes
déjà affichées, sans en ajouter. La durée du bilan est alors la durée réelle, pour que les notes
par minute restent comparables d'une séance à l'autre.
"""
from __future__ import annotations

import time as _time
from dataclasses import asdict, dataclass, field
from typing import Optional

from .i18n import Table, tr, trn
from .keys import alter_note
from .notes import Note, NoteGenerator

TIMED, SCROLL, COUNT, TEMPO = "timed", "scroll", "count", "tempo"
MODES = (TIMED, SCROLL, COUNT, TEMPO)
MODE_TITLES = Table({
    TIMED: "Chrono",
    SCROLL: "Notes qui défilent",
    COUNT: "Série de notes",
    TEMPO: "Survie",
    "rhythm": "Lecture rythmique",  # écran à part (screens/rhythm.py), hors de MODES
    "scale": "Gammes et arpèges",  # travail au piano (core/practice.py)
    "piece": "Travail d'un morceau",
    "theory": "Théorie",  # leçon de la séance du jour (core/theory.py)
})
MODE_DESCRIPTIONS = Table({
    TIMED: "Un maximum de notes dans le temps choisi.",
    SCROLL: "Trouvez-les avant la ligne de lecture.",
    COUNT: "Un nombre de notes fixé, le plus vite possible.",
    TEMPO: "Un temps limité par note et un nombre de vies.",
})

# Lecture : on lit la note et on la joue au clavier.
# Écriture : on lit le nom et on place la note sur la portée.
READ, WRITE = "read", "write"
TASK_TITLES = Table({READ: "Lecture", WRITE: "Écriture", "rhythm": "Rythme"})
WRITE_MODES = (TIMED, COUNT, TEMPO)  # le défilement n'a pas de sens en écriture
WRITE_DESCRIPTIONS = Table({
    TIMED: "Un maximum de notes à écrire en temps limité.",
    COUNT: "Un nombre de notes à écrire, le plus vite possible.",
    TEMPO: "Chaque note à temps, avec un nombre de vies.",
})

# Contenu de la lecture : notes isolées, intervalles (deux notes superposées, on nomme
# l'intervalle) ou accords (trois notes superposées, on joue chaque note).
# Oreille : la note est jouée sans être montrée ; elle apparaît sur la portée une fois trouvée.
NOTES, INTERVALS, CHORDS, EAR = "notes", "intervals", "chords", "ear"
CONTENTS = (NOTES, INTERVALS, CHORDS, EAR)
CONTENT_TITLES = Table({NOTES: "Notes", INTERVALS: "Intervalles", CHORDS: "Accords", EAR: "Oreille"})
REFERENCE_MIDI = 60  # Do4, joué avant chaque note si ``reference``
INTERVAL_NAMES = Table({2: "seconde", 3: "tierce", 4: "quarte", 5: "quinte", 6: "sixte",
                  7: "septième", 8: "octave"})
INTERVAL_SHORT = Table({2: "2de", 3: "3ce", 4: "4te", 5: "5te", 6: "6te", 7: "7e", 8: "8ve"})

# Défilement : nombre de notes visibles entre l'apparition et la ligne de lecture.
SCROLL_VISIBLE_NOTES = 5
# Une note est manquée quand elle dépasse la ligne de lecture de cette fraction.
SCROLL_MISS_MARGIN = 0.12
# Tempo du défilement (notes par minute), réglable avant et pendant l'exercice.
SCROLL_MIN_NPM, SCROLL_MAX_NPM, SCROLL_NPM_STEP = 10, 120, 5
# Accélération du contre-la-montre : +N bpm à chaque page terminée.
TEMPO_ACCELERATION_BPM = 4

# Modes à durée fixée (``timed``, ``scroll``) où l'on finit la portée affichée une fois le temps écoulé.
FINISH_STAFF_MODES = (SCROLL,)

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
    exact_octave: bool = False  # la hauteur exacte est exigée (pas seulement la lettre)
    key: int = 0  # armure (lecture) : nombre de quintes, +2 = 2 dièses, -3 = 3 bémols
    accidentals: float = 0.0  # lecture : part des notes portant une altération accidentelle
    content: str = NOTES  # lecture : notes, intervalles ou accords
    melodic: bool = False  # lecture de notes : mouvement mélodique (groupes conjoints)
    reference: bool = False  # oreille : le Do4 est joué avant chaque note
    score_id: int = 0  # exercice tiré d'une partition de la bibliothèque (0 = non)
    score_order: int = 0  # partition : 0 au hasard, 1 main droite / 2 main gauche dans l'ordre
    path: str = ""  # parcours : piste (voir path.TRACKS), vide hors parcours
    level: int = 0  # parcours : niveau travaillé
    goal: str = ""  # « Mon parcours » : objectif travaillé (voir levels.GOALS)
    focus: tuple = ()  # notes à renforcer (clé, degré) : elles et leurs voisines seulement

    def to_dict(self) -> dict:
        data = asdict(self)
        data["clefs"] = list(self.clefs)
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "ExerciseConfig":
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        if "clefs" in known:
            known["clefs"] = tuple(known["clefs"])
        if "focus" in known:
            known["focus"] = tuple(tuple(f) for f in known["focus"])
        return cls(**known)


def changed_options(cfg: ExerciseConfig) -> list[str]:
    """Paramètres avancés de l'exercice qui ne sont plus ceux du départ, affichés quand ils sont
    repliés (les réglages communs : voir ``common_options``)."""
    base = ExerciseConfig()
    out = []
    if cfg.mode == TEMPO:
        if cfg.beats_per_note != base.beats_per_note:
            out.append(trn("{n} temps par note", "{n} temps par note", cfg.beats_per_note))
        if cfg.max_errors != base.max_errors:
            out.append(trn("{n} vie", "{n} vies", cfg.max_errors))
        if cfg.accelerate:
            out.append(tr("Accélération"))
    return out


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
    first_wrong_alter: Optional[int] = None  # et son altération (touche noire)
    others: tuple = ()  # intervalle / accord : notes au-dessus de ``note`` (même clé)
    beat: float = 0.0  # défilement : rang d'apparition, en notes défilées depuis le début
    found: frozenset = frozenset()  # accord : index des notes déjà jouées (0 = ``note``)

    @property
    def notes(self) -> tuple:
        return (self.note, *self.others)

    @property
    def interval(self) -> Optional[int]:
        """Intervalle (2 = seconde … 8 = octave) entre les deux notes d'un intervalle."""
        if len(self.others) != 1:
            return None
        return abs(self.others[0].step - self.note.step) + 1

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
        self._last_beat = 0.0  # défilement : apparition de la dernière note
        self._tempo_from = (0.0, 0.0)  # dernier changement de tempo : (temps, notes défilées)
        self._tempo_changed = False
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
            for beat in (-3, -2, -1):
                self._spawn(beat * self.scroll_interval, beat)
            self._last_beat = -1
            self._promote(0.0)
        else:
            self._new_page(0.0)

    @property
    def scroll_interval(self) -> float:
        return 60.0 / self.config.scroll_npm

    def _scrolled(self, t: float) -> float:
        """Notes défilées depuis le début, à chaque tempo choisi."""
        since, beats = self._tempo_from
        return beats + (t - since) / self.scroll_interval

    def set_scroll_npm(self, npm: int, now: Optional[float] = None):
        """Change le tempo du défilement, même en cours de route : les notes déjà affichées
        continuent d'où elles sont."""
        npm = max(SCROLL_MIN_NPM, min(SCROLL_MAX_NPM, int(npm)))
        if npm == self.config.scroll_npm or self.finished:
            return
        t = self.t(now)
        self._tempo_from = (t, self._scrolled(t))
        self._tempo_changed = True
        self.config.scroll_npm = npm

    @property
    def note_time_limit(self) -> float:
        return self.config.beats_per_note * 60.0 / self.bpm

    @property
    def current(self) -> Optional[Question]:
        source = self.questions if self.config.mode == SCROLL else self.page
        return next((q for q in source if q.status == CURRENT), None)

    def _spawn(self, at: float, beat: float = 0.0) -> Question:
        clef, note = self.generator.next()
        others: tuple = ()
        content = self.config.content
        if content in (INTERVALS, CHORDS):
            note, others = self._stack(clef, note, content)
        if (self.config.key or self.config.accidentals) and not self.config.score_id:
            rng, key, rate = self.generator.rng, self.config.key, self.config.accidentals
            note = alter_note(note, key, rate, rng)
            others = tuple(alter_note(n, key, rate, rng) for n in others)
        q = Question(self._next_id, clef, note, created_at=at, others=others, beat=beat)
        self._next_id += 1
        self.questions.append(q)
        return q

    def _stack(self, clef: str, note: Note, content: str) -> tuple[Note, tuple]:
        """Intervalle ou accord (tierces superposées) bâti sur ``note``, dans l'étendue."""
        steps = [n.step for c, n in self.generator.pool if c == clef]
        low, high = min(steps), max(steps)
        rng = self.generator.rng
        if content == INTERVALS:
            span = rng.randint(1, min(7, high - low))  # 1 = seconde … 7 = octave
            offsets = (span,)
        else:
            offsets = (2, 4)
            span = 4
        base = note.step
        if base + span > high:  # trop haut : on bâtit vers le bas
            base = max(low, high - span)
        return Note(base), tuple(Note(base + o) for o in offsets)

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
        return (self._scrolled(self.t(now)) - q.beat) / SCROLL_VISIBLE_NOTES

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

    def finishing(self, now: Optional[float] = None) -> bool:
        """Temps écoulé : il ne reste qu'à finir la portée affichée."""
        return (not self.finished and self.config.mode in FINISH_STAFF_MODES
                and self.t(now) >= self.config.duration_s)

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

    @property
    def uses_alterations(self) -> bool:
        return bool(self.config.key or self.config.accidentals
                    or getattr(self.generator, "has_alterations", False))

    def answer_key(self, step: int, alter: int = 0, now: Optional[float] = None
                   ) -> Optional[AnswerEvent]:
        """Lecture au clavier : touche blanche ``(step, 0)`` ou noire ``(step, +1)``.

        Juste si c'est le même son (une touche noire vaut pour le dièse et le bémol), à
        n'importe quelle octave ou, avec ``exact_octave``, à la même hauteur.
        """
        q = self.current
        pressed = Note(step, alter)
        if q is not None and q.others:
            return self._answer_chord(q, pressed, now)
        if q is None:
            ok = False
        elif self.config.exact_octave:
            ok = pressed.midi == q.note.midi
        else:
            ok = (pressed.midi - q.note.midi) % 12 == 0
        given = spell(pressed, q.note) if q is not None else pressed
        return self._judge(ok, given.letter, now, given.alter)

    def _same(self, pressed: Note, target: Note) -> bool:
        if self.config.exact_octave:
            return pressed.midi == target.midi
        return (pressed.midi - target.midi) % 12 == 0

    def _answer_chord(self, q: Question, pressed: Note, now: Optional[float]):
        """Accord, ou intervalle joué au piano : chaque note jouée (dans n'importe quel ordre)
        est retenue ; il est trouvé quand toutes l'ont été. Une autre touche est une erreur."""
        if self.finished or self.paused:
            return None
        match = next((i for i, n in enumerate(q.notes) if i not in q.found and self._same(pressed, n)),
                     None)
        if match is None:
            if any(self._same(pressed, n) for n in q.notes):
                return AnswerEvent(q, "repeat", pressed.letter)  # déjà jouée : sans effet
            given = spell(pressed, q.note)
            if q.interval:  # comme ``answer_interval`` : l'erreur retient une taille
                size = abs(given.step - q.note.step) % 7 + 1
                return self._judge(False, max(2, size), now)
            return self._judge(False, given.letter, now, given.alter)
        q.found = q.found | {match}
        if len(q.found) < len(q.notes):
            return AnswerEvent(q, "partial", pressed.letter)
        return self._judge(True, pressed.letter, now)

    def answer_interval(self, size: int, now: Optional[float] = None) -> Optional[AnswerEvent]:
        """Intervalles : ``size`` = 2 (seconde) … 8 (octave). L'erreur retient ``size``."""
        q = self.current
        ok = q is not None and q.interval == size
        return self._judge(ok, size, now)

    def answer_note(self, note: Note, now: Optional[float] = None) -> Optional[AnswerEvent]:
        """Écriture : la note placée sur la portée ; lecture « hauteur exacte » : la touche.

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

    def _judge(self, ok: bool, letter: int, now: Optional[float], alter: int = 0
               ) -> Optional[AnswerEvent]:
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
                q.first_wrong_alter = alter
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
        source = self.questions if mode == SCROLL else self.page
        if mode in FINISH_STAFF_MODES and t >= self.config.duration_s and all(q.resolved for q in source):
            self._finish("time", t)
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
            scrolled = self._scrolled(t)
            while self._last_beat + 1 <= scrolled:
                at = t - (scrolled - self._last_beat - 1) * self.scroll_interval
                if at >= self.config.duration_s:
                    break  # temps écoulé : plus de nouvelle note
                self._last_beat += 1
                self._spawn(at, self._last_beat)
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
            if mode not in FINISH_STAFF_MODES:
                self._finish("time", self.config.duration_s)
            elif mode == SCROLL and all(q.resolved for q in self.questions):
                end = self.config.duration_s
                if events:  # la dernière note vient de passer la ligne (l'appli a pu geler)
                    late = self._scrolled(t) - self._last_beat - SCROLL_VISIBLE_NOTES * (1 + SCROLL_MISS_MARGIN)
                    end = max(end, t - late * self.scroll_interval)
                self._finish("time", end)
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
        if self.config.mode == TIMED and TIMED not in FINISH_STAFF_MODES:
            duration = min(duration, self.config.duration_s)
        config = self.config.to_dict()
        if self._tempo_changed:
            # ``scroll_npm`` est le dernier tempo choisi, repris la fois suivante ; les objectifs
            # comptent le tempo moyen, sinon accélérer à la dernière seconde suffirait.
            config["scroll_average"] = (round(60 * self._scrolled(duration) / duration) if duration
                                        else self.config.scroll_npm)
        return SessionSummary(
            mode=self.config.mode,
            config=config,
            duration_s=duration,
            answered=len(resolved),
            correct=sum(1 for q in resolved if q.first_try_correct),
            errors=self.error_count,
            end_reason=self.end_reason or "quit",
            score=self.found_count,
            avg_response_ms=sum(times) / len(times) if times else None,
            questions=resolved,
        )


def spell(pressed: Note, target: Note) -> Note:
    """Nom de la touche appuyée le plus proche de la note attendue.

    Une touche noire est un dièse de la note du dessous ou un bémol de celle du dessus :
    on garde le nom dont la lettre est la plus proche de la cible (fa♯ pour un fa, sol♭
    pour un sol), pour reconnaître une altération oubliée.
    """
    if pressed.alter == 0:
        return pressed
    flat = Note(pressed.step + 1, -1) if pressed.alter == 1 else Note(pressed.step - 1, 1)
    options = [pressed, flat]

    def distance(n):
        d = abs(n.step - target.step) % 7
        return min(d, 7 - d)

    return min(options, key=lambda n: (distance(n), n.alter != 1))
