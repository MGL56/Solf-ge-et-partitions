"""Maîtrise des notes : justesse, vitesse, oubli, et confusions fréquentes.

Une note est *maîtrisée* quand elle est trouvée juste **et** vite : une réponse juste
mais lente compte en partie comme une erreur (on déchiffre au lieu de reconnaître).
Les réponses anciennes pèsent moins (demi-vie de quelques semaines) : une note réussie
il y a longtemps redevient incertaine et revient plus souvent dans le mode adaptatif.

Les erreurs enregistrées (``wrong_given`` : 1re lettre donnée à tort) révèlent des
confusions typiques : lire la clé de fa comme une clé de sol (ou l'inverse), ou
confondre une note avec sa voisine (ligne / interligne).
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from typing import Iterable, Mapping, Optional

from .i18n import Table, note_names, tr
from .notes import BASS, TREBLE, Note, note_key, note_range, same_sound

# (clef, step, day ISO, correct 0/1, response_ms, wrong_given, task, alter, wrong_alter)
# Les deux derniers champs (altération de la note et de la réponse) sont facultatifs.
AnswerRow = tuple


def _alters(row) -> tuple[int, int]:
    return (row[7] or 0, row[8] or 0) if len(row) > 8 else (0, 0)

HALF_LIFE_DAYS = 21.0
PRIOR = 3.0  # poids d'une note jamais vue (tire vers PRIOR_ERROR)
PRIOR_ERROR = 0.2
SLOW_PENALTY = 0.6  # part d'erreur d'une réponse juste mais très lente
# Temps de réponse (ms) : en dessous de « fluent », reconnue ; au-delà de « slow », déchiffrée.
SPEED_TARGETS = {"read": (1500.0, 4000.0), "write": (2500.0, 6000.0),
                 # Oreille : le temps comprend l'écoute du Do de référence et de la note.
                 "ear": (3500.0, 8000.0)}


@dataclass
class NoteMastery:
    clef: str
    step: int
    weight: float  # nombre de réponses, pondéré par l'ancienneté
    accuracy: float  # justesse pondérée (sans le lissage)
    avg_ms: Optional[float]  # temps moyen des réponses justes
    error_rate: float  # 0 = maîtrisée, 1 = jamais trouvée (avec lissage et vitesse)
    alter: int = 0  # oreille seulement

    @property
    def score(self) -> float:
        return 1.0 - self.error_rate


def recency(day: str, today: date) -> float:
    age = max(0, (today - date.fromisoformat(day)).days)
    return 0.5 ** (age / HALF_LIFE_DAYS)


def slowness(ms: Optional[float], task: str = "read") -> float:
    """0 si la réponse est fluide, 1 si elle est franchement lente."""
    if ms is None:
        return 0.0
    fluent, slow = SPEED_TARGETS.get(task, SPEED_TARGETS["read"])
    return min(1.0, max(0.0, (ms - fluent) / (slow - fluent)))


def note_mastery(rows: Iterable[AnswerRow], today: Optional[date] = None) -> dict[tuple, NoteMastery]:
    """Maîtrise par note. En lecture et en écriture, une note altérée compte avec sa note
    naturelle (même place sur la portée) ; à l'oreille, chaque son compte à part."""
    today = today or date.today()
    acc = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0, 0.0])  # poids, justes, erreur, ms*w, w(ms)
    for row in rows:
        clef, step, day, correct, ms, _given, task = row[:7]
        w = recency(day, today)
        heard = same_sound(Note(step, _alters(row)[0])) if task == "ear" else Note(step)
        a = acc[note_key(clef, heard)]
        a[0] += w
        if correct:
            a[1] += w
            a[2] += w * SLOW_PENALTY * slowness(ms, task)
            if ms is not None:
                a[3] += w * ms
                a[4] += w
        else:
            a[2] += w
    out = {}
    for key, (w, ok, err, ms_sum, ms_w) in acc.items():
        out[key] = NoteMastery(
            key[0], key[1], w, ok / w if w else 0.0, ms_sum / ms_w if ms_w else None,
            (err + PRIOR * PRIOR_ERROR) / (w + PRIOR), *key[2:],
        )
    return out


def mastery_weights(rows: Iterable[AnswerRow], today: Optional[date] = None) -> dict[tuple, float]:
    """Poids du mode adaptatif : 1 pour une note jamais vue, de 0,4 (maîtrisée) à 6,4."""
    return {k: 0.4 + 6 * m.error_rate for k, m in note_mastery(rows, today).items()}


WEAK_ERROR_RATE = 0.25  # taux d'erreur au-delà duquel une note est « à renforcer »


def weakest(mastery: Mapping[tuple, NoteMastery], limit: int = 3,
            allowed: Optional[set] = None) -> list[tuple]:
    """Notes naturelles les moins bien lues, la plus fragile d'abord (``allowed`` : parmi celles-ci)."""
    weak = sorted((-m.error_rate, k) for k, m in mastery.items()
                  if m.error_rate > WEAK_ERROR_RATE and (allowed is None or k in allowed))
    return [k for _, k in weak[:limit]]


def weak_group(mastery: Mapping[tuple, NoteMastery], limit: int = 3) -> list[tuple]:
    """Notes à renforcer qui tiennent sur une seule portée : la clé de la plus fragile.
    Rangées du grave à l'aigu."""
    first = weakest(mastery, 1)
    if not first:
        return []
    same_clef = {k for k in mastery if k[0] == first[0][0]}
    return sorted(weakest(mastery, limit, same_clef))


FOCUS_WEIGHT = 4.0  # une note à renforcer revient quatre fois plus que ses voisines


def focus_weights(focus: Iterable[tuple], octaves: int) -> dict[tuple, float]:
    """Exercice ciblé : les notes à renforcer, mêlées à leurs voisines pour qu'on les lise
    au lieu de les deviner."""
    focus = {tuple(f) for f in focus}
    near = {(clef, step + d) for clef, step in focus for d in (-1, 1)}
    known = {(clef, n.step) for clef in {c for c, _ in focus} for n in note_range(clef, octaves)}
    return {k: FOCUS_WEIGHT if k in focus else 1.0 for k in sorted(focus | (near & known))}


# ------------------------------------------------------------------ confusions
@dataclass
class Confusion:
    clef: str
    note: Note
    given: int  # lettre donnée (0 = Do … 6 = Si)
    count: int
    attempts: int
    given_alter: int = 0

    @property
    def kind(self) -> Optional[str]:
        return error_kind(self.clef, self.note.step, self.given, alter=self.note.alter,
                          given_alter=self.given_alter)


def confusions(rows: Iterable[AnswerRow], limit: int = 5, min_count: int = 2) -> list[Confusion]:
    """Les couples (note, réponse donnée à tort) les plus fréquents."""
    pairs: dict[tuple, int] = defaultdict(int)
    attempts: dict[tuple, int] = defaultdict(int)
    for row in rows:
        clef, step, _day, correct, _ms, given, _task = row[:7]
        alter, given_alter = _alters(row)
        attempts[(clef, step, alter)] += 1
        if not correct and given is not None:
            pairs[(clef, step, alter, given, given_alter)] += 1
    ranked = sorted(pairs.items(), key=lambda kv: (-kv[1], -kv[0][1]))
    return [
        Confusion(clef, Note(step, alter), given, n, attempts[(clef, step, alter)], given_alter)
        for (clef, step, alter, given, given_alter), n in ranked[:limit] if n >= min_count
    ]


CLEF_SWAP = "clef_swap"
NEIGHBOR = "neighbor"
OCTAVE = "octave"
ACCIDENTAL = "accidental"  # bonne lettre, altération oubliée ou fausse


def error_kind(clef: str, step: int, given: int, task: str = "read", alter: int = 0,
               given_alter: int = 0) -> Optional[str]:
    """Nature d'une erreur, d'après l'écart entre la lettre donnée et la bonne.

    La 1re ligne est un Mi en clé de sol et un Sol en clé de fa : lire une note de clé
    de fa comme en clé de sol donne la lettre deux degrés plus bas (l'inverse pour la clé
    de sol). En écriture, on place la note comme dans l'autre clé : le décalage s'inverse.
    """
    diff = (given - step) % 7
    if diff == 0:
        # Bonne lettre : altération fausse, ou (hauteur exacte exigée) mauvaise octave.
        return ACCIDENTAL if given_alter != alter else OCTAVE
    if diff in (1, 6):
        return NEIGHBOR
    swap = 5 if clef == BASS else 2  # -2 ou +2 modulo 7
    if task != "read":
        swap = 7 - swap
    if diff == swap:
        return CLEF_SWAP
    return None


@dataclass
class Diagnosis:
    kind: str
    clef: str
    count: int
    errors: int  # erreurs de cette clé
    message: str


def diagnose(rows: Iterable[AnswerRow], min_count: int = 3, min_share: float = 0.3) -> list[Diagnosis]:
    """Conseils tirés des erreurs : confusion de clé, confusion ligne/interligne."""
    errors: dict[str, int] = defaultdict(int)
    kinds: dict[tuple[str, str], int] = defaultdict(int)
    for row in rows:
        clef, step, _day, correct, _ms, given, task = row[:7]
        if correct or given is None:
            continue
        errors[clef] += 1
        alter, given_alter = _alters(row)
        kind = error_kind(clef, step, given, task or "read", alter, given_alter)
        if kind:
            kinds[(kind, clef)] += 1
    out = []
    for (kind, clef), n in sorted(kinds.items(), key=lambda kv: -kv[1]):
        if n < min_count or n / errors[clef] < min_share:
            continue
        total = errors[clef]
        if kind == CLEF_SWAP:
            if clef == BASS:
                msg = tr("En clé de fa, {n} de vos erreurs sur {total} viennent d'une lecture comme "
                         "en clé de sol. Repère : en clé de fa, la 4e ligne est le {F3} (sous le do "
                         "central).", n=n, total=total)
            else:
                msg = tr("En clé de sol, {n} de vos erreurs sur {total} viennent d'une lecture comme "
                         "en clé de fa. Repère : en clé de sol, la 2e ligne est le {G4} (au-dessus "
                         "du do central).", n=n, total=total)
        elif kind == ACCIDENTAL:
            msg = tr("En {clef}, {n} de vos erreurs sur {total} sont la bonne note avec la mauvaise "
                     "altération : pensez à l'armure, et une altération vaut pour toute la mesure.",
                     clef=CLEF_NAMES[clef], n=n, total=total)
        elif kind == OCTAVE:
            msg = tr("En {clef}, {n} de vos erreurs sur {total} sont la bonne note à la mauvaise "
                     "octave. Repère : le do central ({C4}) est sur la ligne supplémentaire entre "
                     "les deux portées.", clef=CLEF_NAMES[clef], n=n, total=total)
        else:
            msg = tr("En {clef}, {n} de vos erreurs sur {total} donnent la note voisine : vérifiez "
                     "si la note est sur une ligne ou dans un interligne.",
                     clef=CLEF_NAMES[clef], n=n, total=total)
        out.append(Diagnosis(kind, clef, n, total, note_names(msg)))
    return out


CLEF_NAMES = Table({TREBLE: "clé de sol", BASS: "clé de fa"})
