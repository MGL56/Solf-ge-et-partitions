"""Parcours progressif par notes repères.

Plutôt que de tirer d'emblée toutes les notes d'une étendue, on apprend d'abord quelques
*repères* (Do4, Sol4 et Do5 en clé de sol ; Do3, Fa3 et Do4 en clé de fa), puis on
ajoute leurs voisines deux par deux : chaque nouvelle note se lit par intervalle depuis un
repère déjà connu. Un niveau se débloque quand toutes les notes déjà vues sont maîtrisées
(justes **et** rapides, voir :mod:`mastery`).

L'étendue se choisit (voir :func:`track_for`) : 1 octave (la portée seule), 2 octaves
(:data:`TRACKS`, par défaut) ou 3 octaves (quatre niveaux de plus par clé). La progression
est gardée par étendue, et ce qui est acquis dans l'une compte dans les autres.

Trois pistes : clé de sol, clé de fa, puis les deux clés ensemble (débloquée quand les
deux premières sont terminées).

Une piste à part, :data:`EAR_TRACK`, entraîne l'oreille : on part de l'accord de Do
(Do4, Mi4, Sol4), toujours comparé au Do4 joué avant la note, puis on complète la gamme,
et enfin les touches noires.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Mapping, Optional

from .exercise import EAR, INTERVAL_NAMES, READ
from .i18n import ordinal, tr, translated
from .mastery import NoteMastery, note_mastery
from .notes import BASS, TOP_LINE, TREBLE, Note, note_key, position_range, staff_position

GRAND = "grand"


@translated("title", "tip", notes=True)
@dataclass(frozen=True)
class Level:
    title: str  # ``{C4}`` : nom de la note
    new: tuple[tuple[str, str], ...]  # (clef, "G4") : notes introduites par ce niveau
    tip: str  # comment lire les nouvelles notes


@translated("title")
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
              "{G4} est sur la 2e ligne, celle où s'enroule la clé. {C4} (le do central) est sur "
              "la ligne supplémentaire sous la portée, {C5} dans le 3e interligne."),
        Level("Autour du {G}", _t("F4", "A4"),
              "{F4} et {A4} sont les voisines du {G4} : l'interligne juste en dessous et juste "
              "au-dessus de la 2e ligne."),
        Level("Autour du {C5}", _t("B4", "D5"),
              "{B4} (3e ligne, au milieu de la portée) et {D5} (4e ligne) entourent le {C5}."),
        Level("Les lignes extrêmes", _t("E4", "F5"),
              "{E4} est la 1re ligne, {F5} la 5e : une tierce sous le {G4} et une quarte au-dessus "
              "du {C5}."),
        Level("Autour du do central", _t("B3", "D4"),
              "{D4} est juste sous la portée, {B3} juste sous la ligne supplémentaire du {C4}."),
        Level("Le haut de la portée", _t("E5", "G5"),
              "{E5} est le 4e interligne ; {G5} est juste au-dessus de la 5e ligne, une quinte "
              "au-dessus du {C5}."),
        Level("Au-dessus de la portée", _t("A5", "B5"),
              "{A5} est sur la 1re ligne supplémentaire au-dessus, {B5} juste au-dessus d'elle."),
    )),
    Track(BASS, "Clé de fa", (BASS,), 2, (
        Level("Les repères", _b("C3", "F3", "C4"),
              "{F3} est sur la 4e ligne, entre les deux points de la clé. {C3} est dans le "
              "2e interligne, {C4} (le do central) sur la ligne supplémentaire au-dessus."),
        Level("Autour du {F}", _b("E3", "G3"),
              "{E3} et {G3} sont les voisines du {F3} : les interlignes de part et d'autre de la "
              "4e ligne."),
        Level("Autour du {C3}", _b("B2", "D3"),
              "{B2} (2e ligne) et {D3} (3e ligne, au milieu) entourent le {C3}."),
        Level("Les lignes extrêmes", _b("G2", "A3"),
              "{G2} est la 1re ligne, {A3} la 5e : une quarte sous le {C3} et une tierce au-dessus "
              "du {F3}."),
        Level("Autour du do central", _b("B3", "D4"),
              "{B3} est juste au-dessus de la portée, sous le {C4} ; {D4} juste au-dessus du {C4}."),
        Level("Le bas de la portée", _b("A2", "F2"),
              "{A2} est le 1er interligne ; {F2} est juste sous la 1re ligne."),
        Level("Sous la portée", _b("E2", "D2"),
              "{E2} est sur la 1re ligne supplémentaire en dessous, {D2} juste en dessous d'elle."),
    )),
    Track(GRAND, "Les deux clés", (TREBLE, BASS), 2, (
        Level("Les repères des deux clés", _b("C3", "F3", "C4") + _t("C4", "G4", "C5"),
              "Le do central est le même {C4} dans les deux clés : sur la ligne supplémentaire "
              "entre les portées."),
        Level("Toutes les notes", (), "Toutes les notes des deux portées, mélangées."),
    )),
)

DEFAULT_OCTAVES = 2


def _one_octave() -> tuple[Track, ...]:
    """La portée seule : sans le do central ni les lignes supplémentaires."""
    treble, bass, grand = TRACKS
    return (
        replace(treble, octaves=1, levels=(
            Level("Les repères", _t("G4", "C5"),
                  "{G4} est sur la 2e ligne, celle où s'enroule la clé. {C5} est dans le "
                  "3e interligne, une quarte au-dessus."),
            *treble.levels[1:4],
            Level("Le dernier interligne", _t("E5"),
                  "{E5} est le 4e interligne, juste sous la 5e ligne."),
        )),
        replace(bass, octaves=1, levels=(
            Level("Les repères", _b("C3", "F3"),
                  "{F3} est sur la 4e ligne, entre les deux points de la clé. {C3} est dans le "
                  "2e interligne, une quarte en dessous."),
            *bass.levels[1:4],
            Level("Le premier interligne", _b("A2"),
                  "{A2} est le 1er interligne, juste au-dessus de la 1re ligne."),
        )),
        replace(grand, octaves=1, levels=(
            Level("Les repères des deux clés", _b("C3", "F3") + _t("G4", "C5"),
                  "Chaque clé montre son repère : {G4} sur la 2e ligne en clé de sol, {F3} sur "
                  "la 4e ligne en clé de fa."),
            grand.levels[1],
        )),
    )


def _three_octaves() -> tuple[Track, ...]:
    """Les niveaux des 2 octaves, puis jusqu'à 3 lignes supplémentaires de chaque côté."""
    treble, bass, grand = TRACKS
    return (
        replace(treble, octaves=3, levels=(
            *treble.levels,
            Level("Le {C6}, nouveau repère", _t("C6", "D6"),
                  "{C6} est sur la 2e ligne supplémentaire au-dessus, {D6} juste au-dessus d'elle."),
            Level("Tout en haut", _t("E6", "F6"),
                  "{E6} est sur la 3e ligne supplémentaire au-dessus, une tierce au-dessus du "
                  "{C6} ; {F6} juste au-dessus d'elle."),
            Level("Sous le do central", _t("A3", "G3"),
                  "{A3} est sur la 2e ligne supplémentaire en dessous, une tierce sous le {C4} ; "
                  "{G3} juste en dessous d'elle."),
            Level("Tout en bas", _t("F3", "E3"),
                  "{F3} est sur la 3e ligne supplémentaire en dessous, une quinte sous le {C4} ; "
                  "{E3} juste en dessous d'elle."),
        )),
        replace(bass, octaves=3, levels=(
            *bass.levels,
            Level("Le {C2}, nouveau repère", _b("C2", "B1"),
                  "{C2} est sur la 2e ligne supplémentaire en dessous, {B1} juste en dessous d'elle."),
            Level("Tout en bas", _b("A1", "G1"),
                  "{A1} est sur la 3e ligne supplémentaire en dessous, une tierce sous le {C2} ; "
                  "{G1} juste en dessous d'elle."),
            Level("Au-dessus du do central", _b("E4", "F4"),
                  "{E4} est sur la 2e ligne supplémentaire au-dessus, une tierce au-dessus du "
                  "{C4} ; {F4} juste au-dessus d'elle."),
            Level("Tout en haut", _b("G4", "A4"),
                  "{G4} est sur la 3e ligne supplémentaire au-dessus, une quinte au-dessus du "
                  "{C4} ; {A4} juste au-dessus d'elle."),
        )),
        replace(grand, octaves=3, levels=(
            Level("Les repères des deux clés",
                  _b("C2", "C3", "F3", "C4") + _t("C4", "G4", "C5", "C6"),
                  "{C2} et {C6} se répondent : chacun sur la 2e ligne supplémentaire, sous la clé "
                  "de fa et au-dessus de la clé de sol."),
            grand.levels[1],
        )),
    )


TRACKS_BY_OCTAVES = {1: _one_octave(), DEFAULT_OCTAVES: TRACKS, 3: _three_octaves()}

# Oreille : hors de TRACKS (autre écran, réponses enregistrées à part).
EAR_TRACK = Track(EAR, "À l'oreille", (TREBLE,), 2, (
    Level("{C}, {E}, {G}", _t("C4", "E4", "G4"),
          "Le {C4} est joué avant chaque note. Si la note est la même, c'est {C} ; sinon, "
          "chantez {C} - {E} - {G} et arrêtez-vous quand vous la retrouvez."),
    Level("De {C} à {G}", _t("D4", "F4"),
          "{D} est juste au-dessus du {C} ; {F} est entre {E} et {G}, tout près du {E}. Montez "
          "la gamme en chantant depuis le {C}."),
    Level("Jusqu'au {C} aigu", _t("A4", "C5"),
          "{A} est juste au-dessus du {G}. {C5} est le même {C}, plus haut : les deux notes "
          "semblent se confondre."),
    Level("Toute la gamme", _t("B4"),
          "{B} est tout près du {C} aigu : il donne l'impression de vouloir y monter."),
    # Une seule orthographe par touche noire : celle de notes.same_sound.
    Level("{F#} et {Bb}", _t("F#4", "Bb4"),
          "{F#} est entre {F} et {G}, tout près des deux : il tire vers le {G}. {Bb} est juste "
          "sous le {B}, un ton sous le {C} aigu. Ils se jouent sur les touches noires."),
    Level("{C#} et {Eb}", _t("C#4", "Eb4"),
          "{C#} est la note la plus proche du {C} : l'écart est très serré. {Eb} remplace le {E} "
          "dans {C} - {E} - {G} : l'accord devient mineur, plus sombre."),
    Level("{G#}, toutes les notes", _t("G#4"),
          "{G#} est entre {G} et {A}. Vous avez maintenant les douze sons, du {C} au {C} aigu."),
))
TRACKS_BY_KEY = {t.key: t for t in (*TRACKS, EAR_TRACK)}  # étendue par défaut


def track_for(key: str, octaves: int = DEFAULT_OCTAVES) -> Track:
    if key == EAR:
        return EAR_TRACK
    return next(t for t in TRACKS_BY_OCTAVES[octaves] if t.key == key)


def answers_task(config: Mapping) -> str:
    """Clé des réponses et de la progression d'une séance (``config`` : voir to_dict).

    L'oreille est une séance de lecture dont les réponses sont enregistrées à part.
    """
    return EAR if config.get("content") == EAR else config.get("task", READ)



def progress_key(task: str, octaves: int = DEFAULT_OCTAVES) -> str:
    """Réglage où est gardée la progression d'un parcours."""
    # Sans suffixe pour l'étendue par défaut : progression d'avant le choix de l'étendue.
    return f"path_{task}" if octaves == DEFAULT_OCTAVES else f"path_{task}_{octaves}"


# Maîtrise exigée pour débloquer le niveau suivant.
MIN_WEIGHT = 5.0  # réponses (pondérées par l'ancienneté) sur chaque note
MAX_ERROR_RATE = 0.2  # voir NoteMastery.error_rate (inclut la lenteur)
NEW_NOTE_BOOST = 2.5  # les nouvelles notes d'un niveau sortent plus souvent


def _parse(items) -> list[tuple]:
    return [note_key(clef, Note.parse(n)) for clef, n in items]


def level_notes(track: Track, index: int) -> list[tuple]:
    """Notes travaillées au niveau ``index`` : celles introduites jusque-là."""
    if track.key == GRAND and index == len(track.levels) - 1:
        return [n for clef in (TREBLE, BASS) for n in all_notes(track_for(clef, track.octaves))]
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


def carry_over(saved: Mapping[int, Mapping[str, int]], octaves: int) -> dict[str, int]:
    """Niveaux débloqués pour une étendue, d'après la progression de toutes les étendues.

    ``saved`` : ``{octaves: {piste: niveau}}``. Un niveau dont toutes les notes ont déjà été
    acquises avec une autre étendue n'est pas à refaire.
    """
    out = dict(saved.get(octaves, {}))
    for track in TRACKS_BY_OCTAVES[octaves]:
        passed = set()
        for other, levels in saved.items():
            if levels.get(track.key, 0):
                passed.update(level_notes(track_for(track.key, other), levels[track.key] - 1))
        index = out.get(track.key, 0)
        while index < len(track.levels) and passed.issuperset(level_notes(track, index)):
            index += 1
        if index:
            out[track.key] = index
    return out


def saved_levels(storage, task: str, octaves: int = DEFAULT_OCTAVES) -> dict[str, int]:
    """``{piste: étapes débloquées}`` pour une étendue, avec ce qui est acquis dans les autres."""
    if task == EAR:
        return dict(storage.get(progress_key(task), {}))
    return carry_over({o: storage.get(progress_key(task, o), {}) for o in TRACKS_BY_OCTAVES},
                      octaves)


def update_levels(storage, task: str, octaves: int = DEFAULT_OCTAVES) -> list[tuple[str, int]]:
    """Débloque les étapes maîtrisées. Renvoie les étapes débloquées : ``[(piste, index)]``."""
    unlocked = saved_levels(storage, task, octaves)
    mastery = note_mastery(storage.answer_rows(task=task))
    gained = []
    for state in track_states(unlocked, task, octaves):
        if not state.available:
            continue
        key = state.track.key
        new = advance(state.track, state.unlocked, mastery)
        if new > state.unlocked:
            unlocked[key] = new
            gained.extend((key, i) for i in range(state.unlocked + 1, new + 1))
    if gained:
        storage.set(progress_key(task, octaves), unlocked)
    return gained


def track_states(unlocked: Mapping[str, int], task: str = READ,
                 octaves: int = DEFAULT_OCTAVES) -> list[TrackState]:
    if task == EAR:
        return [TrackState(EAR_TRACK, unlocked.get(EAR, 0), True)]
    states = [TrackState(t, unlocked.get(t.key, 0), True)
              for t in TRACKS_BY_OCTAVES[octaves]]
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


def describe_position(position: int) -> str:
    """« 2e ligne », « 3e interligne », « 1re ligne supplémentaire en dessous »…"""
    def line(k):
        return ordinal(k, feminine=True)

    if 0 <= position <= TOP_LINE:
        k = position // 2 + 1
        return (tr("{nth} ligne", nth=line(k)) if position % 2 == 0
                else tr("{nth} interligne", nth=ordinal(k)))
    if position == -1:
        return tr("juste sous la portée")
    if position == TOP_LINE + 1:
        return tr("juste au-dessus de la portée")
    below = position < 0
    off = -position if below else position - TOP_LINE  # degrés hors de la portée
    if off % 2 == 0:
        return (tr("{nth} ligne supplémentaire en dessous", nth=line(off // 2)) if below
                else tr("{nth} ligne supplémentaire au-dessus", nth=line(off // 2)))
    k = (off - 1) // 2
    return (tr("sous la {nth} ligne supplémentaire", nth=line(k)) if below
            else tr("au-dessus de la {nth} ligne supplémentaire", nth=line(k)))


def nearest_landmark(clef: str, note: Note, octaves: int = DEFAULT_OCTAVES) -> Note:
    landmarks = LANDMARKS[clef]
    if octaves == 1:  # la portée seule : les do hors de la portée n'ont pas été appris
        low, high = position_range(1)
        landmarks = [lm for lm in landmarks if low <= staff_position(lm, clef) <= high]
    return min(landmarks, key=lambda lm: (abs(lm.step - note.step), lm.step))


def landmark_hint(clef: str, note: Note, naming: str = "latin",
                  octaves: int = DEFAULT_OCTAVES, writing: bool = False) -> str:
    """Indice qui ne donne pas la réponse : l'intervalle depuis le repère le plus proche.
    ``writing`` : on sait quelle note placer, on dit où chercher."""
    lm = nearest_landmark(clef, note, octaves)
    where = describe_position(staff_position(lm, clef))
    d = note.step - lm.step
    if d == 0:
        return tr("C'est un repère : {where}.", where=where)
    size = abs(d) + 1
    interval = INTERVAL_NAMES[size] if size in INTERVAL_NAMES else ordinal(size, feminine=True)
    values = dict(note=lm.label(naming), where=where, interval=interval)
    if writing:
        return (tr("Partez du {note} ({where}) · une {interval} au-dessus", **values) if d > 0
                else tr("Partez du {note} ({where}) · une {interval} en dessous", **values))
    return (tr("Repère : {note} ({where}) · une {interval} au-dessus", **values) if d > 0
            else tr("Repère : {note} ({where}) · une {interval} en dessous", **values))


def describe_level(track: Track, index: int, naming: str = "latin") -> str:
    notes = new_notes(track, index)
    return ", ".join(Note(*note).label(naming) for _, *note in notes)
