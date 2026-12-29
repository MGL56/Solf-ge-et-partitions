"""Gammes et arpèges : notes, doigtés usuels, niveaux et suivi.

Gammes majeures et mineures harmoniques, arpèges à l'état fondamental, mains séparées ou
ensemble, sur une ou deux octaves. Un doigté est décrit par le doigt de la première note,
le doigt de chaque degré (qui se répète d'une octave à l'autre) et celui de la dernière.
Il est le même en montant et en descendant.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Optional

from . import i18n
from .i18n import Table, tr
from .keys import key_alters
from .notes import BASS, TREBLE, Note
from .practice import GOOD, due_date, next_interval

SCALE, ARPEGGIO = "scale", "arpeggio"
MAJOR, MINOR = "major", "minor"
RIGHT, LEFT, BOTH = "right", "left", "both"
HAND_TITLES = Table({RIGHT: "Main droite", LEFT: "Main gauche", BOTH: "Ensemble"})
CLEF_OF = {RIGHT: TREBLE, LEFT: BASS}

TONICS = {
    MAJOR: {0: "C", 1: "G", 2: "D", 3: "A", 4: "E", 5: "B", 6: "F#",
            -1: "F", -2: "Bb", -3: "Eb", -4: "Ab", -5: "Db"},
    MINOR: {0: "A", 1: "E", 2: "B", 3: "F#", 4: "C#",
            -1: "D", -2: "G", -3: "C", -4: "F", -5: "Bb", -6: "Eb"},
}

# (premier doigt, doigt de chaque degré, dernier doigt)
_RH = (1, (1, 2, 3, 1, 2, 3, 4), 5)
_RH_F = (1, (1, 2, 3, 4, 1, 2, 3), 4)
_RH_34 = (3, (3, 4, 1, 2, 3, 1, 2), 3)
_RH_31 = (3, (3, 1, 2, 3, 4, 1, 2), 3)
_RH_BB = (2, (4, 1, 2, 3, 1, 2, 3), 4)
_LH = (5, (1, 4, 3, 2, 1, 3, 2), 1)
_LH_B = (4, (1, 3, 2, 1, 4, 3, 2), 1)
_LH_3 = (3, (3, 2, 1, 4, 3, 2, 1), 3)
_LH_FS = (4, (4, 3, 2, 1, 3, 2, 1), 4)

SCALE_FINGERS = {  # (mode, quintes) → (main droite, main gauche)
    (MAJOR, 0): (_RH, _LH), (MAJOR, 1): (_RH, _LH), (MAJOR, 2): (_RH, _LH),
    (MAJOR, 3): (_RH, _LH), (MAJOR, 4): (_RH, _LH), (MAJOR, 5): (_RH, _LH_B),
    (MAJOR, 6): ((2, (2, 3, 4, 1, 2, 3, 1), 2), _LH_FS),
    (MAJOR, -1): (_RH_F, _LH), (MAJOR, -2): (_RH_BB, _LH_3), (MAJOR, -3): (_RH_31, _LH_3),
    (MAJOR, -4): (_RH_34, _LH_3), (MAJOR, -5): ((2, (2, 3, 1, 2, 3, 4, 1), 2), _LH_3),
    (MINOR, 0): (_RH, _LH), (MINOR, 1): (_RH, _LH), (MINOR, 2): (_RH, _LH_B),
    (MINOR, 3): (_RH_34, _LH_FS), (MINOR, 4): (_RH_34, _LH_3),
    (MINOR, -1): (_RH, _LH), (MINOR, -2): (_RH, _LH), (MINOR, -3): (_RH, _LH),
    (MINOR, -4): (_RH_F, _LH), (MINOR, -5): (_RH_BB, (2, (2, 1, 3, 2, 1, 4, 3), 2)),
    (MINOR, -6): (_RH_31, (2, (2, 1, 4, 3, 2, 1, 3), 2)),
}

_ARP_RH = (1, (1, 2, 3), 5)
_ARP_RH_BLACK = (2, (4, 1, 2), 4)
_ARP_LH4 = (5, (1, 4, 2), 1)
_ARP_LH3 = (5, (1, 3, 2), 1)
_ARP_LH_BLACK = (2, (2, 1, 4), 2)
_ARP_LH_BB = (3, (3, 2, 1), 3)
ARPEGGIO_FINGERS = {
    **{(MAJOR, f): (_ARP_RH, _ARP_LH4) for f in (0, 1, -1)},
    **{(MAJOR, f): (_ARP_RH, _ARP_LH3) for f in (2, 3, 4, 5, 6)},
    **{(MAJOR, f): (_ARP_RH_BLACK, _ARP_LH_BLACK) for f in (-3, -4, -5)},
    (MAJOR, -2): (_ARP_RH_BLACK, _ARP_LH_BB),
    **{(MINOR, f): (_ARP_RH, _ARP_LH4) for f in (0, 1, 2, -1, -2, -3, -4, -6)},
    **{(MINOR, f): (_ARP_RH_BLACK, _ARP_LH_BLACK) for f in (3, 4)},
    (MINOR, -5): ((2, (2, 3, 1), 2), _ARP_LH_BB),
}


@dataclass(frozen=True)
class ScaleNote:
    note: Note
    finger: int


@dataclass(frozen=True)
class ScaleItem:
    kind: str
    mode: str
    fifths: int
    level: int  # 0…

    @property
    def key(self) -> str:
        return f"{self.kind}:{self.mode}:{self.fifths}"

    def title(self, naming: str = "latin") -> str:
        tonic = Note.parse(TONICS[self.mode][self.fifths] + "4").name(naming)
        if self.mode == MAJOR:
            return (tr("Gamme de {tonic} majeur", tonic=tonic) if self.kind == SCALE
                    else tr("Arpège de {tonic} majeur", tonic=tonic))
        if i18n.language == "de":  # « a-Moll »
            tonic = tonic.lower()
        return (tr("Gamme de {tonic} mineur", tonic=tonic) if self.kind == SCALE
                else tr("Arpège de {tonic} mineur", tonic=tonic))

    def notes(self, hand: str, octaves: int = 1) -> list[ScaleNote]:
        """Notes montantes, tonique d'arrivée comprise, avec leur doigt."""
        root = Note.parse(TONICS[self.mode][self.fifths] + "0").step
        low = root <= 2  # Do, Ré, Mi : on part une octave plus haut que Fa, Sol, La, Si
        if hand == RIGHT:
            octave = 4 if low or octaves == 1 else 3
        else:
            octave = 3 if low and octaves == 1 else 2
        tonic = root + 7 * octave
        alters = key_alters(self.fifths)
        degrees = range(7) if self.kind == SCALE else (0, 2, 4)
        table = SCALE_FINGERS if self.kind == SCALE else ARPEGGIO_FINGERS
        first, cycle, last = table[(self.mode, self.fifths)][0 if hand == RIGHT else 1]
        out = []
        for o in range(octaves):
            for i, degree in enumerate(degrees):
                step = tonic + 7 * o + degree
                alter = alters.get(step % 7, 0)
                if self.mode == MINOR and degree == 6:
                    alter += 1  # sensible de la gamme mineure harmonique
                out.append(ScaleNote(Note(step, alter), first if not out else cycle[i]))
        top = tonic + 7 * octaves
        out.append(ScaleNote(Note(top, alters.get(top % 7, 0)), last))
        return out


# Chaque niveau : tonalités de plus en plus altérées. Les gammes d'abord, puis les arpèges.
_LEVELS = (
    ((MAJOR, 0), (MAJOR, 1), (MAJOR, -1), (MINOR, 0)),
    ((MAJOR, 2), (MAJOR, 3), (MINOR, 1), (MINOR, -1)),
    ((MAJOR, 4), (MAJOR, 5), (MAJOR, -2), (MINOR, 2), (MINOR, -2)),
    ((MAJOR, -3), (MAJOR, -4), (MINOR, -3), (MINOR, -4), (MINOR, 3)),
    ((MAJOR, -5), (MAJOR, 6), (MINOR, 4), (MINOR, -5), (MINOR, -6)),
)
LEVEL_COUNT = len(_LEVELS)
ITEMS = [ScaleItem(kind, mode, fifths, level)
         for level, keys in enumerate(_LEVELS)
         for kind in (SCALE, ARPEGGIO)
         for mode, fifths in keys]
BY_KEY = {i.key: i for i in ITEMS}


def level_items(level: int) -> list[ScaleItem]:
    return [i for i in ITEMS if i.level == level]


def key_of(note: Note) -> tuple[int, int]:
    """Touche du clavier : ``(degré de la blanche, 1 si touche noire à sa droite)``."""
    octave, semitone = divmod(note.midi - 12, 12)
    letter, black = ((0, 0), (0, 1), (1, 0), (1, 1), (2, 0), (3, 0), (3, 1), (4, 0), (4, 1),
                     (5, 0), (5, 1), (6, 0))[semitone]
    return octave * 7 + letter, black


def up_and_down(count: int, tick: int) -> int:
    """Index de la note à jouer au temps ``tick`` : on monte, on descend, on recommence."""
    pos = tick % max(1, 2 * count - 2)
    return pos if pos < count else 2 * count - 2 - pos


def pick_of_the_day(states: dict[str, dict], today: date) -> ScaleItem:
    """Une révision échue d'abord (la plus ancienne), sinon la prochaine jamais travaillée,
    dans l'ordre des niveaux, sinon celle dont la révision est la plus proche."""
    day = today.isoformat()
    seen = [i for i in ITEMS if i.key in states]
    due = [i for i in seen if states[i.key]["due"] <= day]
    if due:
        return min(due, key=lambda i: states[i.key]["due"])
    fresh = next((i for i in ITEMS if i.key not in states), None)
    return fresh or min(seen, key=lambda i: states[i.key]["due"])


class ScaleLog:
    """Suivi enregistré dans la base (table ``scale_log``)."""

    def __init__(self, storage):
        self.storage = storage

    def states(self) -> dict[str, dict]:
        """Dernière pratique de chaque gamme ou arpège."""
        rows = self.storage.db.execute(
            "SELECT * FROM scale_log WHERE id IN (SELECT MAX(id) FROM scale_log GROUP BY item)")
        return {r["item"]: dict(r) for r in rows}

    def state(self, key: str) -> Optional[dict]:
        return self.states().get(key)

    def best_bpm(self, key: str) -> Optional[int]:
        """Tempo le plus rapide jugé au moins « réussi »."""
        return self.storage.db.execute(
            "SELECT MAX(bpm) FROM scale_log WHERE item = ? AND rating >= ?",
            (key, GOOD)).fetchone()[0]

    def add(self, key: str, hands: str, octaves: int, bpm: int, rating: int, duration_s: float,
            today: Optional[date] = None):
        today = today or date.today()
        last = self.state(key)
        interval = next_interval(last["interval_days"] if last else 0, rating)
        with self.storage.db:
            self.storage.db.execute(
                "INSERT INTO scale_log(day, item, hands, octaves, bpm, rating, duration_s, due, "
                "interval_days) VALUES (?,?,?,?,?,?,?,?,?)",
                (today.isoformat(), key, hands, octaves, int(bpm), rating, duration_s,
                 due_date(today, interval), interval))
