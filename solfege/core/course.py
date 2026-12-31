"""Le parcours de solfège : 100 petits niveaux, une seule chose à faire dans chacun.

Ils sont rangés en dix parties de dix niveaux. Un niveau est une leçon, une ou deux notes de plus
à lire ou à écrire (une étape de ``path.py``), ou un exercice de rapidité sur ce qui est déjà
appris. Chacun s'appuie sur les précédents. ``levels.py`` mesure ce qui est réussi et
``journey.py`` choisit l'exercice.

Ajouter ou déplacer un niveau : les niveaux passés sans les faire sont enregistrés par leur rang
(``levels.SKIPPED_KEY``), il faut alors convertir ce réglage.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from . import i18n, theory
from .exercise import (
    CHORDS, CONTENT_TITLES, INTERVALS, MODE_TITLES, READ, SCROLL, TEMPO, TIMED, WRITE,
)
from .exercise import NOTES as NOTES_CONTENT
from .i18n import Table, lower_first, tr
from .keys import major_name
from .notes import BASS, TREBLE, Note
from .path import GRAND, level_notes, new_notes, track_for

# Ce que travaille un niveau.
LESSON, NOTES, SPEED = "lesson", "notes", "speed"
ANSWERS = "answers"  # unité : réponses par minute (intervalles, accords)

PART_SIZE = 10
PARTS = Table(enumerate((
    "Premières notes en clé de sol", "Premières notes en clé de fa", "Les deux clés ensemble",
    "Autour du do central", "Lire deux octaves", "Écrire en clé de sol", "Écrire en clé de fa",
    "Intervalles et accords", "Loin de la portée", "Lire avec aisance")))
RANGES = Table({2: "Deux octaves", 3: "Trois octaves"})

# Leçon à connaître avant de lire dans une clé.
CLEF_LESSONS = {TREBLE: "treble", BASS: "bass"}


@dataclass(frozen=True)
class Level:
    """Un niveau du parcours. Mêmes champs que ``levels.Goal`` pour ce qui sert à l'affichage."""
    id: str  # enregistré : ne pas changer
    kind: str
    total: int
    unit: str
    needs: tuple[str, ...] = ()  # leçons à connaître avant
    lesson: str = ""
    task: str = READ
    clefs: tuple[str, ...] = ()
    octaves: int = 1
    track: str = ""  # piste de ``path.py`` ; rapidité : vide pour toute l'étendue
    step: int = 0  # étape de cette piste
    mode: str = ""  # rapidité : TIMED, SCROLL ou TEMPO (survie)
    content: str = NOTES_CONTENT  # rapidité : notes, intervalles ou accords
    key: int = 0  # rapidité : armure
    accidentals: float = 0.0  # rapidité : part des notes altérées

    def count(self, facts) -> float:
        """Résultat à comparer à ``total``. ``facts`` : voir ``levels.Facts``."""
        if self.kind == LESSON:
            return int(self.lesson in facts.lessons)
        if self.kind == NOTES:
            return len(facts.notes(self.task).intersection(self.notes))
        return facts.speed(self)

    @property
    def notes(self) -> list[tuple]:
        return level_notes(track_for(self.track, self.octaves), self.step)

    @property
    def last_step(self) -> int:
        return len(track_for(self.track, self.octaves).levels) - 1

    @property
    def _clef(self) -> str:
        return track_for(GRAND if len(self.clefs) > 1 else self.clefs[0], self.octaves).title

    @property
    def _step_title(self) -> str:
        return track_for(self.track, self.octaves).levels[self.step].title

    @property
    def title(self) -> str:
        if self.kind == LESSON:
            return theory.BY_ID[self.lesson].title
        if self.kind == NOTES:
            title = self._step_title
            return tr("Écrire : {title}", title=lower_first(title)) if self.task == WRITE else title
        if self.content != NOTES_CONTENT:
            return f"{CONTENT_TITLES[self.content]} · {lower_first(self._clef)}"
        if self.key:
            what = major_name(self.key)
        elif self.accidentals:
            what = tr("dièses et bémols")
        else:
            what = lower_first(self._step_title if self.track else self._clef)
        return f"{MODE_TITLES[self.mode]} · {what}"

    @property
    def hint(self) -> str:
        """Une ligne sous le titre : la clé et les nouvelles notes, ou l'objectif."""
        if self.kind == LESSON:
            return theory.BY_ID[self.lesson].summary
        where = self._clef
        if self.octaves in RANGES:
            where += f", {lower_first(RANGES[self.octaves])}"
        if self.kind == NOTES:
            names = ", ".join(Note(step).label(i18n.naming) for _, step in NEW_NOTES[self.id])
            return f"{where} · {names}"
        if self.mode == TIMED:
            goal = (tr("{n} notes par minute", n=self.total) if self.unit == SPEED
                    else tr("{n} réponses par minute", n=self.total))
        elif self.mode == SCROLL:
            goal = tr("{n} notes par minute", n=self.total)
        else:
            goal = tr("{n} notes avec trois vies", n=self.total)
        return f"{where} · {goal}"


def _lesson(lesson: str) -> Level:
    return Level(f"lesson_{lesson}", LESSON, 1, LESSON, lesson=lesson)


def _needs(clefs: Iterable[str], octaves: int) -> tuple[str, ...]:
    return (*(CLEF_LESSONS[c] for c in clefs), *(("ledger",) if octaves > 1 else ()))


def _notes(clef: str, octaves: int, step: int, task: str = READ) -> Level:
    level = Level(f"{task}_{clef}_{octaves}_{step}", NOTES, 0, NOTES, _needs((clef,), octaves),
                  task=task, clefs=(clef,), octaves=octaves, track=clef, step=step)
    return Level(**{**vars(level), "total": len(level.notes)})


def _write(clef: str, step: int) -> Level:
    return _notes(clef, 1, step, WRITE)


def _speed(mode: str, clef: str, octaves: int, total: int, step: int = -1, needs: str = "",
           **what) -> Level:
    """``step`` : seulement les notes vues jusqu'à cette étape ; toutes à défaut."""
    clefs = (TREBLE, BASS) if clef == GRAND else (clef,)
    name = "_".join(map(str, (mode, clef, octaves, *(("step", step) if step >= 0 else ()),
                              *(x for pair in what.items() for x in pair), total)))
    unit = NOTES if mode == TEMPO else ANSWERS if "content" in what else SPEED
    return Level(name, SPEED, total, unit, (*_needs(clefs, octaves), *((needs,) if needs else ())),
                 clefs=clefs, octaves=octaves, track=clef if step >= 0 else "", step=max(step, 0),
                 mode=mode, **what)


ALTERED = dict(accidentals=0.25, needs="accidentals")
LEVELS: tuple[Level, ...] = (
    # 1 à 10 : premières notes en clé de sol
    _lesson("keyboard"),
    _lesson("treble"),
    _notes(TREBLE, 1, 0),
    _notes(TREBLE, 1, 1),
    _speed(TIMED, TREBLE, 1, 10, step=1),
    _notes(TREBLE, 1, 2),
    _speed(TIMED, TREBLE, 1, 12, step=2),
    _notes(TREBLE, 1, 3),
    _notes(TREBLE, 1, 4),
    _speed(TIMED, TREBLE, 1, 15),
    # 11 à 20 : premières notes en clé de fa
    _lesson("bass"),
    _notes(BASS, 1, 0),
    _notes(BASS, 1, 1),
    _speed(TIMED, BASS, 1, 10, step=1),
    _notes(BASS, 1, 2),
    _speed(TIMED, BASS, 1, 12, step=2),
    _notes(BASS, 1, 3),
    _notes(BASS, 1, 4),
    _speed(TIMED, BASS, 1, 15),
    _speed(SCROLL, TREBLE, 1, 15),
    # 21 à 30 : les deux clés ensemble, et le rythme
    _lesson("pulse"),
    _speed(TIMED, GRAND, 1, 12, step=0),
    _speed(SCROLL, BASS, 1, 15),
    _lesson("values"),
    _speed(TIMED, GRAND, 1, 15),
    _speed(SCROLL, TREBLE, 1, 20),
    _speed(SCROLL, BASS, 1, 20),
    _lesson("rests"),
    _speed(SCROLL, GRAND, 1, 20),
    _speed(TEMPO, GRAND, 1, 15),
    # 31 à 40 : autour du do central
    _lesson("ledger"),
    _notes(TREBLE, 2, 0),
    _notes(TREBLE, 2, 4),
    _speed(TIMED, TREBLE, 2, 15, step=4),
    _lesson("dots"),
    _notes(BASS, 2, 0),
    _notes(BASS, 2, 4),
    _speed(TIMED, BASS, 2, 15, step=4),
    _lesson("meters"),
    _speed(TIMED, GRAND, 2, 15, step=0),
    # 41 à 50 : lire deux octaves
    _notes(TREBLE, 2, 5),
    _notes(TREBLE, 2, 6),
    _speed(TIMED, TREBLE, 2, 18),
    _notes(BASS, 2, 5),
    _notes(BASS, 2, 6),
    _speed(TIMED, BASS, 2, 18),
    _speed(TIMED, GRAND, 2, 18),
    _speed(SCROLL, GRAND, 2, 20),
    _speed(TIMED, GRAND, 2, 20),
    _speed(TEMPO, GRAND, 2, 20),
    # 51 à 60 : écrire en clé de sol, dièses et bémols
    _lesson("accidentals"),
    _write(TREBLE, 0),
    _write(TREBLE, 1),
    _speed(TIMED, TREBLE, 1, 12, **ALTERED),
    _write(TREBLE, 2),
    _lesson("major"),
    _write(TREBLE, 3),
    _speed(TIMED, BASS, 1, 12, **ALTERED),
    _write(TREBLE, 4),
    _speed(TIMED, GRAND, 1, 15, **ALTERED),
    # 61 à 70 : écrire en clé de fa, tonalités
    _lesson("signature"),
    _write(BASS, 0),
    _speed(TIMED, GRAND, 1, 15, needs="signature", key=1),
    _write(BASS, 1),
    _speed(TIMED, GRAND, 1, 15, needs="signature", key=-1),
    _write(BASS, 2),
    _lesson("minor"),
    _write(BASS, 3),
    _speed(TIMED, GRAND, 1, 18, needs="signature", key=2),
    _write(BASS, 4),
    # 71 à 80 : intervalles et accords
    _lesson("intervals"),
    _speed(TIMED, TREBLE, 1, 8, needs="intervals", content=INTERVALS),
    _speed(TIMED, BASS, 1, 8, needs="intervals", content=INTERVALS),
    _speed(SCROLL, GRAND, 2, 25),
    _speed(TIMED, GRAND, 1, 10, needs="intervals", content=INTERVALS),
    _lesson("triads"),
    _speed(TIMED, TREBLE, 1, 5, needs="triads", content=CHORDS),
    _speed(TIMED, BASS, 1, 5, needs="triads", content=CHORDS),
    _lesson("harmony"),
    _speed(TIMED, GRAND, 2, 25),
    # 81 à 90 : loin de la portée
    _notes(TREBLE, 3, 7),
    _notes(TREBLE, 3, 8),
    _notes(TREBLE, 3, 9),
    _notes(TREBLE, 3, 10),
    _speed(TIMED, TREBLE, 3, 18),
    _notes(BASS, 3, 7),
    _notes(BASS, 3, 8),
    _notes(BASS, 3, 9),
    _notes(BASS, 3, 10),
    _speed(TIMED, BASS, 3, 18),
    # 91 à 100 : lire avec aisance
    _lesson("expression"),
    _speed(TIMED, GRAND, 3, 20, step=0),
    _speed(TIMED, GRAND, 3, 25),
    _speed(TIMED, GRAND, 2, 25, needs="signature", key=-2),
    _lesson("reading"),
    _speed(SCROLL, GRAND, 2, 35),
    _speed(TEMPO, GRAND, 2, 40),
    _speed(SCROLL, GRAND, 3, 35),
    _speed(TIMED, GRAND, 3, 35),
    _speed(SCROLL, GRAND, 3, 45),
)
BY_ID = {level.id: level for level in LEVELS}
RANK = {level.id: i for i, level in enumerate(LEVELS)}


def _new_notes() -> dict[str, list[tuple]]:
    """Notes vues pour la première fois à chaque niveau, en lecture et en écriture."""
    out, seen = {}, {READ: set(), WRITE: set()}
    for level in LEVELS:
        if level.kind == NOTES:
            notes = new_notes(track_for(level.track, level.octaves), level.step)
            out[level.id] = [n for n in notes if n not in seen[level.task]]
            seen[level.task].update(notes)
    return out


NEW_NOTES = _new_notes()


def label(level_id: str) -> str:
    """« Niveau 4 · Autour du Sol », ou un texte vide hors du parcours."""
    if level_id not in RANK:
        return ""
    return tr("Niveau {number} · {title}", number=RANK[level_id] + 1, title=BY_ID[level_id].title)


# ------------------------------------------------- parcours d'avant les 100 niveaux
def _was_read(clef: str, octaves: int) -> set[str]:
    return {x.id for x in LEVELS if x.kind == NOTES and x.task == READ and x.clefs == (clef,)
            and x.octaves <= octaves}


def _was_speed(octaves: int, total: int, clefs: int) -> set[str]:
    return {x.id for x in LEVELS if x.kind == SPEED and x.content == NOTES_CONTENT and not x.key
            and not x.accidentals and x.octaves <= octaves and x.total <= total
            and len(x.clefs) <= clefs}


# Ce que chaque objectif des cinq anciens niveaux demandait déjà, avec les nouveaux.
FORMER: dict[str, set[str]] = {
    **{f"theory{i}": {f"lesson_{lesson.id}" for lesson in chapter.lessons}
       for i, chapter in enumerate(theory.CHAPTERS, 1)},
    **{f"landmarks_{clef}": {f"{READ}_{clef}_1_0"} for clef in (TREBLE, BASS)},
    **{f"read{o}_{clef}": _was_read(clef, o) for o in (1, 2, 3) for clef in (TREBLE, BASS)},
    "write": {x.id for x in LEVELS if x.task == WRITE},
}
FORMER_LEVELS: tuple[set[str], ...] = (
    FORMER["theory1"] | FORMER["landmarks_treble"] | FORMER["landmarks_bass"],
    FORMER["theory2"] | FORMER["read1_treble"] | FORMER["read1_bass"] | _was_speed(1, 20, 1),
    FORMER["theory3"] | FORMER["read2_treble"] | FORMER["read2_bass"] | _was_speed(2, 25, 2),
    FORMER["theory4"] | FORMER["write"] | _was_speed(2, 40, 2),
    FORMER["theory5"] | FORMER["read3_treble"] | FORMER["read3_bass"] | _was_speed(3, 45, 2),
)
