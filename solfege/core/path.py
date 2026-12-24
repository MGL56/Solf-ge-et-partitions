"""Parcours progressif par notes repères.

Plutôt que de tirer d'emblée toutes les notes d'une étendue, on apprend d'abord quelques
*repères* (Do4, Sol4 et Do5 en clé de sol ; Do3, Fa3 et Do4 en clé de fa), puis on
ajoute leurs voisines deux par deux : chaque nouvelle note se lit par intervalle depuis un
repère déjà connu. Un niveau se débloque quand toutes les notes déjà vues sont maîtrisées
(justes **et** rapides, voir :mod:`mastery`).

Trois pistes : clé de sol, clé de fa, puis les deux clés ensemble (débloquée quand les
deux premières sont terminées).

Une piste à part, :data:`EAR_TRACK`, entraîne l'oreille : on part de l'accord de Do
(Do4, Mi4, Sol4), toujours comparé au Do4 joué avant la note, puis on complète la gamme,
et enfin les touches noires.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Optional

from .exercise import EAR, READ
from .mastery import NoteMastery
from .notes import BASS, TOP_LINE, TREBLE, Note, note_key, staff_position

GRAND = "grand"


@dataclass(frozen=True)
class Level:
    title: str
    new: tuple[tuple[str, str], ...]  # (clef, "G4") : notes introduites par ce niveau
    tip: str  # comment lire les nouvelles notes


@dataclass(frozen=True)
class Track:
    key: str
    title: str
    clefs: tuple[str, ...]
    octaves: int  # étendue de portée affichée pendant l'exercice
    levels: tuple[Level, ...]


def _t(*names):
    return tuple((TREBLE, n) for n in names)


def _b(*names):
    return tuple((BASS, n) for n in names)


TRACKS: tuple[Track, ...] = (
    Track(TREBLE, "Clé de sol", (TREBLE,), 2, (
        Level("Les repères", _t("C4", "G4", "C5"),
              "Sol4 est sur la 2e ligne, celle où s'enroule la clé. Do4 (le do central) est sur "
              "la ligne supplémentaire sous la portée, Do5 dans le 3e interligne."),
        Level("Autour du Sol", _t("F4", "A4"),
              "Fa4 et La4 sont les voisines du Sol4 : l'interligne juste en dessous et juste "
              "au-dessus de la 2e ligne."),
        Level("Autour du Do5", _t("B4", "D5"),
              "Si4 (3e ligne, au milieu de la portée) et Ré5 (4e ligne) entourent le Do5."),
        Level("Les lignes extrêmes", _t("E4", "F5"),
              "Mi4 est la 1re ligne, Fa5 la 5e : une tierce sous le Sol4 et une quarte au-dessus "
              "du Do5."),
        Level("Autour du do central", _t("B3", "D4"),
              "Ré4 est juste sous la portée, Si3 juste sous la ligne supplémentaire du Do4."),
        Level("Le haut de la portée", _t("E5", "G5"),
              "Mi5 est le 4e interligne ; Sol5 est juste au-dessus de la 5e ligne, une quinte "
              "au-dessus du Do5."),
        Level("Au-dessus de la portée", _t("A5", "B5"),
              "La5 est sur la 1re ligne supplémentaire au-dessus, Si5 juste au-dessus d'elle."),
    )),
    Track(BASS, "Clé de fa", (BASS,), 2, (
        Level("Les repères", _b("C3", "F3", "C4"),
              "Fa3 est sur la 4e ligne, entre les deux points de la clé. Do3 est dans le "
              "2e interligne, Do4 (le do central) sur la ligne supplémentaire au-dessus."),
        Level("Autour du Fa", _b("E3", "G3"),
              "Mi3 et Sol3 sont les voisines du Fa3 : les interlignes de part et d'autre de la "
              "4e ligne."),
        Level("Autour du Do3", _b("B2", "D3"),
              "Si2 (2e ligne) et Ré3 (3e ligne, au milieu) entourent le Do3."),
        Level("Les lignes extrêmes", _b("G2", "A3"),
              "Sol2 est la 1re ligne, La3 la 5e : une quarte sous le Do3 et une tierce au-dessus "
              "du Fa3."),
        Level("Autour du do central", _b("B3", "D4"),
              "Si3 est juste au-dessus de la portée, sous le Do4 ; Ré4 juste au-dessus du Do4."),
        Level("Le bas de la portée", _b("A2", "F2"),
              "La2 est le 1er interligne ; Fa2 est juste sous la 1re ligne."),
        Level("Sous la portée", _b("E2", "D2"),
              "Mi2 est sur la 1re ligne supplémentaire en dessous, Ré2 juste en dessous d'elle."),
    )),
    Track(GRAND, "Les deux clés", (TREBLE, BASS), 2, (
        Level("Les repères des deux clés", _b("C3", "F3", "C4") + _t("C4", "G4", "C5"),
              "Le do central est le même Do4 dans les deux clés : sur la ligne supplémentaire "
              "entre les portées."),
        Level("Toutes les notes", (), "Toutes les notes des deux portées, mélangées."),
    )),
)

# Oreille : hors de TRACKS (autre écran, réponses enregistrées à part).
EAR_TRACK = Track(EAR, "À l'oreille", (TREBLE,), 2, (
    Level("Do, Mi, Sol", _t("C4", "E4", "G4"),
          "Le Do4 est joué avant chaque note. Si la note est la même, c'est Do ; sinon, "
          "chantez Do - Mi - Sol et arrêtez-vous quand vous la retrouvez."),
    Level("De Do à Sol", _t("D4", "F4"),
          "Ré est juste au-dessus du Do ; Fa est entre Mi et Sol, tout près du Mi. Montez "
          "la gamme en chantant depuis le Do."),
    Level("Jusqu'au Do aigu", _t("A4", "C5"),
          "La est juste au-dessus du Sol. Do5 est le même Do, plus haut : les deux notes "
          "semblent se confondre."),
    Level("Toute la gamme", _t("B4"),
          "Si est tout près du Do aigu : il donne l'impression de vouloir y monter."),
    # Une seule orthographe par touche noire : celle de notes.same_sound.
    Level("Fa# et Sib", _t("F#4", "Bb4"),
          "Fa# est entre Fa et Sol, tout près des deux : il tire vers le Sol. Sib est juste "
          "sous le Si, un ton sous le Do aigu. Ils se jouent sur les touches noires."),
    Level("Do# et Mib", _t("C#4", "Eb4"),
          "Do# est la note la plus proche du Do : l'écart est très serré. Mib remplace le Mi "
          "dans Do - Mi - Sol : l'accord devient mineur, plus sombre."),
    Level("Sol#, toutes les notes", _t("G#4"),
          "Sol# est entre Sol et La. Vous avez maintenant les douze sons, du Do au Do aigu."),
))
TRACKS_BY_KEY = {t.key: t for t in (*TRACKS, EAR_TRACK)}


def answers_task(config: Mapping) -> str:
    """Clé des réponses et de la progression d'une séance (``config`` : voir to_dict).

    L'oreille est une séance de lecture dont les réponses sont enregistrées à part.
    """
    return EAR if config.get("content") == EAR else config.get("task", READ)

# Maîtrise exigée pour débloquer le niveau suivant.
MIN_WEIGHT = 5.0  # réponses (pondérées par l'ancienneté) sur chaque note
MAX_ERROR_RATE = 0.2  # voir NoteMastery.error_rate (inclut la lenteur)
NEW_NOTE_BOOST = 2.5  # les nouvelles notes d'un niveau sortent plus souvent


def _parse(items) -> list[tuple]:
    return [note_key(clef, Note.parse(n)) for clef, n in items]


def level_notes(track: Track, index: int) -> list[tuple]:
    """Notes travaillées au niveau ``index`` : celles introduites jusque-là."""
    if track.key == GRAND and index == len(track.levels) - 1:
        return all_notes(TRACKS_BY_KEY[TREBLE]) + all_notes(TRACKS_BY_KEY[BASS])
    seen: list[tuple] = []
    for level in track.levels[: index + 1]:
        for item in _parse(level.new):
            if item not in seen:
                seen.append(item)
    return seen


def new_notes(track: Track, index: int) -> list[tuple]:
    if track.key == GRAND and index == len(track.levels) - 1:
        return []
    return _parse(track.levels[index].new)


def all_notes(track: Track) -> list[tuple]:
    return level_notes(track, len(track.levels) - 1)


def is_mastered(m: Optional[NoteMastery]) -> bool:
    return m is not None and m.weight >= MIN_WEIGHT and m.error_rate <= MAX_ERROR_RATE


def level_progress(track: Track, index: int,
                   mastery: Mapping[tuple, NoteMastery]) -> float:
    notes = level_notes(track, index)
    return sum(is_mastered(mastery.get(n)) for n in notes) / len(notes)


def practice_weights(track: Track, index: int, mastery: Mapping[tuple, NoteMastery]
                     ) -> dict[tuple, float]:
    """Poids de tirage : les notes mal connues et les nouvelles notes reviennent plus souvent."""
    fresh = set(new_notes(track, index))
    out = {}
    for item in level_notes(track, index):
        m = mastery.get(item)
        w = 0.4 + 6 * m.error_rate if m else 1.6
        out[item] = w * (NEW_NOTE_BOOST if item in fresh else 1.0)
    return out


@dataclass
class TrackState:
    track: Track
    unlocked: int  # dernier niveau débloqué (index)
    available: bool  # la piste elle-même est accessible

    @property
    def completed(self) -> bool:
        return self.unlocked >= len(self.track.levels)

    @property
    def current(self) -> int:
        return min(self.unlocked, len(self.track.levels) - 1)


def advance(track: Track, unlocked: int, mastery: Mapping[tuple, NoteMastery]) -> int:
    """Débloque les niveaux suivants tant que le niveau en cours est maîtrisé.

    Un niveau débloqué le reste, même si la maîtrise baisse ensuite : on ne recule pas.
    ``len(track.levels)`` signifie que la piste est terminée.
    """
    while unlocked < len(track.levels) and level_progress(track, unlocked, mastery) >= 1.0:
        unlocked += 1
    return unlocked


def track_states(unlocked: Mapping[str, int], task: str = READ) -> list[TrackState]:
    if task == EAR:
        return [TrackState(EAR_TRACK, unlocked.get(EAR, 0), True)]
    states = [TrackState(t, unlocked.get(t.key, 0), True) for t in TRACKS]
    clefs_done = all(s.completed for s in states if s.track.key != GRAND)
    for s in states:
        if s.track.key == GRAND:
            s.available = clefs_done
    return states


# --------------------------------------------------------------------- repères
LANDMARKS = {
    TREBLE: [Note.parse(n) for n in ("C4", "G4", "C5", "C6")],
    BASS: [Note.parse(n) for n in ("C2", "C3", "F3", "C4")],
}
INTERVALS = ("unisson", "seconde", "tierce", "quarte", "quinte", "sixte", "septième", "octave")


def describe_position(position: int) -> str:
    """« 2e ligne », « 3e interligne », « 1re ligne supplémentaire en dessous »…"""
    def nth(k):
        return "1re" if k == 1 else f"{k}e"

    if 0 <= position <= TOP_LINE:
        kind = "ligne" if position % 2 == 0 else "interligne"
        return f"{nth(position // 2 + 1)} {kind}"
    if position == -1:
        return "juste sous la portée"
    if position == TOP_LINE + 1:
        return "juste au-dessus de la portée"
    below = position < 0
    off = -position if below else position - TOP_LINE  # degrés hors de la portée
    if off % 2 == 0:
        return f"{nth(off // 2)} ligne supplémentaire {'en dessous' if below else 'au-dessus'}"
    k = (off - 1) // 2
    return f"{'sous' if below else 'au-dessus de'} la {nth(k)} ligne supplémentaire"


def nearest_landmark(clef: str, note: Note) -> Note:
    return min(LANDMARKS[clef], key=lambda lm: (abs(lm.step - note.step), lm.step))


def landmark_hint(clef: str, note: Note, naming: str = "latin") -> str:
    """Indice qui ne donne pas la réponse : l'intervalle depuis le repère le plus proche."""
    lm = nearest_landmark(clef, note)
    where = describe_position(staff_position(lm, clef))
    d = note.step - lm.step
    if d == 0:
        return f"C'est un repère : {where}."
    direction = "au-dessus" if d > 0 else "en dessous"
    interval = INTERVALS[abs(d)] if abs(d) < len(INTERVALS) else f"{abs(d) + 1}e"
    return f"Repère : {lm.label(naming)} ({where}) · une {interval} {direction}"


def describe_level(track: Track, index: int, naming: str = "latin") -> str:
    notes = new_notes(track, index)
    return ", ".join(Note(*note).label(naming) for _, *note in notes)
