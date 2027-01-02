"""Apprendre une partition : découpage en passages, avec un avancement pour chaque main.

Un passage est une suite de mesures (index à partir de 0, bornes comprises).
"""
from __future__ import annotations

import json
from bisect import bisect_right
from dataclasses import replace
from datetime import date
from fractions import Fraction
from typing import Optional

from .i18n import Table
from .library import with_title
from .musicxml import Part, Score
from .practice import GOOD, HARD, due_date, next_interval

LEFT, RIGHT, BOTH = "left", "right", "both"
HAND_TITLES = Table({LEFT: "Main gauche", RIGHT: "Main droite", BOTH: "Mains ensemble"})
HAND_SHORT = Table({LEFT: "Gauche", RIGHT: "Droite", BOTH: "Ensemble"})  # onglets
NEW, LEARNING, AT_TEMPO = 0, 1, 2
STATUS_TITLES = Table({NEW: "À commencer", LEARNING: "En cours", AT_TEMPO: "Au tempo"})
DEFAULT_TEMPO = 90
DEFAULT_SIZE = 4  # mesures par passage, sans autre choix
START_RATIO = 0.6  # tempo proposé au début : 60 % du tempo visé


def split_measures(count: int, size: int) -> list[tuple[int, int]]:
    """Découpe ``count`` mesures en passages de ``size`` ; un reste trop court (moins de la
    moitié d'un passage) rejoint le passage précédent."""
    out = [(i, min(i + size, count) - 1) for i in range(0, count, size)]
    if len(out) > 1 and (out[-1][1] - out[-1][0] + 1) * 2 < size:
        out[-2:] = [(out[-2][0], out[-1][1])]
    return out


def _hand_staves(score: Score) -> dict[str, tuple[int, int]]:
    """Main → ``(partie, portée)`` ; vide si la musique n'est pas écrite sur deux portées."""
    staves = [(i, st) for i, part in enumerate(score.parts) for st in range(1, part.staves + 1)]
    return {RIGHT: staves[0], LEFT: staves[1]} if len(staves) == 2 else {}


def hand_measures(score: Score) -> dict[str, str]:
    """Pour chaque main, un caractère par mesure : ``1`` si elle a des notes, ``0`` sinon."""
    out = {}
    for hand, (part, staff) in _hand_staves(score).items():
        played = {n.measure for m in score.parts[part].measures for n in m.notes
                  if n.staff == staff and not n.rest}
        out[hand] = "".join("1" if i in played else "0" for i in range(score.measure_count))
    return out


def _only_staff(m, staff: int):
    """Mesure réduite à une portée, qui devient la première."""
    def marks(found):
        """Une nuance vaut pour les deux mains, sauf si celle-ci a la sienne au même endroit."""
        own = {mark[0] for mark in found if mark[1] == staff}
        return [(mark[0], 1, *mark[2:]) for mark in found
                if mark[1] == staff or mark[0] not in own]

    return replace(m, notes=[replace(n, staff=1) for n in m.notes if n.staff == staff],
                   clefs={1: m.clefs[staff]} if staff in m.clefs else {},
                   clef_changes=[(pos, 1, clef) for pos, st, clef in m.clef_changes
                                 if st == staff],
                   dynamics=marks(m.dynamics), wedges=marks(m.wedges))


def excerpt(score: Score, first: int, last: int, hand: str = BOTH) -> Score:
    """Partition réduite aux mesures ``first`` à ``last``, et à la portée d'une main :
    l'armure, le chiffrage et les clés en vigueur sont rappelés au début."""
    out = Score()
    only = _hand_staves(score).get(hand)
    for index, part in enumerate(score.parts):
        chosen = part.measures[first:last + 1]
        if not chosen or (only and only[0] != index):
            continue
        key = time = symbol = None
        for m in part.measures[:first + 1]:
            key = m.key if m.key is not None else key
            if m.time:
                time, symbol = m.time, m.time_symbol
        measures = []
        for i, m in enumerate(chosen):
            if only:
                m = _only_staff(m, only[1])
            notes = [replace(n, measure=i) for n in m.notes]
            m = replace(m, index=i, notes=notes)
            if i == 0:
                m.key, m.time, m.time_symbol = key, time, symbol
            measures.append(m)
        out.parts.append(Part(id=part.id, name=part.name, staves=1 if only else part.staves,
                              measures=measures))
    return out


def _beat(time: Optional[tuple]) -> Fraction:
    """Durée d'une pulsation en noires (6/8 : noire pointée ; 2/2 : blanche)."""
    beats, unit = time or (4, 4)
    if unit >= 8 and beats % 3 == 0 and beats > 3:
        return Fraction(12, unit)
    return Fraction(4, unit)


COUNT_IN = 3  # compte à rebours : 3, 2, 1
COUNT_S = 1.0  # secondes par chiffre, quel que soit le tempo


# Battement du métronome pendant qu'on joue au piano (réglage « piece_metronome »).
CLICK_OFF, CLICK_AUTO, CLICK_HALF, CLICK_QUARTER, CLICK_EIGHTH = (
    "off", "auto", "half", "quarter", "eighth")
CLICK_UNITS = {CLICK_HALF: Fraction(2), CLICK_QUARTER: Fraction(1), CLICK_EIGHTH: Fraction(1, 2)}


class PassageClock:
    """Positions d'une musique jouée une fois, comptées en noires depuis le début. Pendant le
    compte à rebours, qui ne suit pas le tempo, la position est négative.

    ``order`` : mesures dans l'ordre où on les joue, reprises comprises (``measure_order``) ; par
    défaut, celui où elles sont écrites. ``starts`` suit cet ordre, ``lengths`` l'ordre écrit."""

    def __init__(self, score: Score, order: Optional[list[int]] = None):
        measures = score.parts[0].measures if score.parts else []
        self.lengths = [score.measure_length(i) for i in range(score.measure_count)]
        self.order = list(range(len(self.lengths))) if order is None else order
        self._times, time = [], None  # mesure (chiffrage) en vigueur à chaque mesure
        for i in range(len(self.lengths)):
            time = (measures[i].time if i < len(measures) else None) or time
            self._times.append(time or (4, 4))
        self.starts = []
        q = Fraction(0)
        for i in self.order:
            self.starts.append(q)
            q += self.lengths[i]
        self.total = q

    def clicks(self, beat: str = CLICK_AUTO) -> list[tuple[Fraction, bool]]:
        """Coups du métronome : ``[(position, accent)]``, accent au début de chaque mesure.

        ``CLICK_AUTO`` suit les temps de la mesure. Une durée choisie qui n'y tombe pas juste (la
        blanche à trois temps) laisse la place aux temps : le battement reste régulier."""
        if beat == CLICK_OFF:
            return []
        out = []
        for start, i in zip(self.starts, self.order):
            count, unit = self._times[i]
            step = CLICK_UNITS.get(beat)
            if step is None or Fraction(4 * count, unit) % step:
                step = _beat(self._times[i])
            k = 0
            while k * step < self.lengths[i]:
                out.append((start + k * step, k == 0))
                k += 1
        return out

    def locate(self, q: float) -> tuple[int, float]:
        """``(mesure, position dans la mesure)``."""
        i = max(0, bisect_right(self.starts, q) - 1)
        return self.order[i], float(q - self.starts[i])


def played_once(score: Score) -> Score:
    """La même partition sans ses reprises : chaque mesure est entendue une fois."""
    return replace(score, parts=[replace(part, measures=[
        replace(m, repeat_forward=False, repeat_backward=False, endings=(), ending_start=False, ending_stop=False)
        for m in part.measures]) for part in score.parts])


def written_tempo(score: Score) -> int:
    for part in score.parts:
        for m in part.measures:
            if m.tempos:
                return max(20, min(240, round(m.tempos[0][1])))
    return DEFAULT_TEMPO


def next_status(status: int, bpm: int, target: int, rating: int) -> int:
    """Avancement après une séance : « Au tempo » dès que c'est réussi au tempo visé, et
    jusqu'à ce que le passage redevienne difficile."""
    if rating >= GOOD and (bpm >= target or status == AT_TEMPO):
        return AT_TEMPO
    return LEARNING


def progress(tracks: list[dict], target: int) -> float:
    """Avancement d'une main (0 à 1), pondéré par le nombre de mesures : un passage en cours
    compte pour la part du tempo visé déjà atteinte, sans être complet avant « Au tempo »."""
    total = done = 0.0
    for t in tracks:
        if t["silent"]:
            continue
        size = t["last"] - t["first"] + 1
        share = {NEW: 0.0, AT_TEMPO: 1.0}.get(t["status"])
        if share is None:
            share = min(0.9, (t["bpm"] or 0) / target)
        total += size
        done += size * share
    return done / total if total else 0.0


def is_due(passage: dict, today: date) -> bool:
    """Révision arrivée à échéance (un passage jamais travaillé n'en a pas)."""
    return bool(passage["due"]) and passage["due"] <= today.isoformat()


def next_track(tracks: list[dict], today: date) -> Optional[dict]:
    """Révision échue la plus ancienne, sinon première main jamais travaillée (dans l'ordre
    des passages : gauche, droite, ensemble), sinon la révision la plus proche."""
    tracks = [t for t in tracks if not t["silent"]]
    due = [t for t in tracks if is_due(t, today)]
    if due:
        return min(due, key=lambda t: (t["due"], t["status"]))
    fresh = next((t for t in tracks if not t["due"]), None)
    return fresh or min(tracks, key=lambda t: t["due"], default=None)


def _tracks(passage: dict, played: dict[str, str], states: dict) -> list[dict]:
    """Une entrée par main du passage. ``states`` : avancement enregistré de chaque main."""
    out = []
    for hand in (*(h for h in (LEFT, RIGHT) if h in played), BOTH):
        state = states.get(hand, {})
        out.append({**passage, "hand": hand, "status": state.get("status", NEW),
                    "bpm": state.get("bpm"), "due": state.get("due"),
                    "interval_days": state.get("interval_days", 0),
                    "silent": hand != BOTH
                    and "1" not in played[hand][passage["first"]:passage["last"] + 1]})
    return out


def draft_tracks(score_id: int, score: Score) -> list[dict]:
    """Passages proposés pour un morceau pas commencé : rien n'est enregistré avant le premier
    passage travaillé. Leur ``id`` est négatif (voir ``draft_id``)."""
    if not score.note_count:
        return []
    played = hand_measures(score)
    return [t for first, last in split_measures(score.measure_count, DEFAULT_SIZE)
            for t in _tracks({"id": draft_id(first), "score_id": score_id, "first": first,
                              "last": last, "name": ""}, played, {})]


def draft_id(first: int) -> int:
    return -first - 1


class Notebook:
    """Carnets enregistrés dans la base (tables ``pieces``, ``passages``,
    ``passage_hands``, ``piece_log``).
    Supprimer une partition supprime son carnet (clés étrangères)."""

    def __init__(self, storage):
        self.storage = storage

    @property
    def db(self):
        return self.storage.db

    # ------------------------------------------------------------- morceaux
    def pieces(self) -> list[dict]:
        rows = self.db.execute(
            "SELECT p.*, s.title, s.origin FROM pieces p JOIN scores s ON s.id = p.score_id "
            "ORDER BY p.created_at DESC, p.score_id DESC")
        return [with_title(r) for r in rows]

    def piece(self, score_id: int) -> Optional[dict]:
        row = self.db.execute(
            "SELECT p.*, s.title, s.origin FROM pieces p JOIN scores s ON s.id = p.score_id "
            "WHERE p.score_id = ?", (score_id,)).fetchone()
        return with_title(row) if row else None

    def create(self, score_id: int, measures: int, size: int, target: int):
        """Crée le carnet, ou refait le découpage (l'avancement repart alors de zéro)."""
        with self.db:
            self.db.execute(
                "INSERT INTO pieces(score_id, target_bpm, created_at) VALUES (?,?,?) "
                "ON CONFLICT(score_id) DO NOTHING",
                (score_id, target, date.today().isoformat()))
            self.db.execute("DELETE FROM passages WHERE score_id = ?", (score_id,))
            self.db.executemany(
                "INSERT INTO passages(score_id, first, last) VALUES (?,?,?)",
                [(score_id, a, b) for a, b in split_measures(measures, size)])

    def start(self, score_id: int, score: Score, size: int = DEFAULT_SIZE):
        """Commence un morceau : passages de ``size`` mesures, au tempo écrit."""
        self.create(score_id, score.measure_count, size, written_tempo(score))
        self.set_hands(score_id, hand_measures(score))

    def adopt(self, track: dict, score: Score) -> int:
        """Passage enregistré qui correspond à celui d'un morceau pas encore commencé, commencé
        ici s'il le faut."""
        if track["id"] >= 0:
            return track["id"]
        if not self.piece(track["score_id"]):
            self.start(track["score_id"], score)
        return next(p["id"] for p in self.passages(track["score_id"]) if p["first"] == track["first"])

    def resize(self, score_id: int, before: int, after: int):
        """Suit un morceau dont le nombre de mesures a changé : passages ajoutés pour les
        nouvelles, raccourcis ou retirés si elles n'existent plus."""
        with self.db:
            self.db.execute("DELETE FROM passages WHERE score_id = ? AND first >= ?",
                            (score_id, after))
            self.db.execute("UPDATE passages SET last = ? WHERE score_id = ? AND last >= ?",
                            (after - 1, score_id, after))
            if after > before:
                self.db.executemany(
                    "INSERT INTO passages(score_id, first, last) VALUES (?,?,?)",
                    [(score_id, before + a, before + b)
                     for a, b in split_measures(after - before, 4)])

    def set_target(self, score_id: int, bpm: int):
        with self.db:
            self.db.execute("UPDATE pieces SET target_bpm = ? WHERE score_id = ?", (bpm, score_id))

    def set_hands(self, score_id: int, hands: dict[str, str]):
        """Mesures jouées par chaque main (voir ``hand_measures``)."""
        with self.db:
            self.db.execute("UPDATE pieces SET hands = ? WHERE score_id = ?",
                            (json.dumps(hands), score_id))

    def remove(self, score_id: int):
        with self.db:
            self.db.execute("DELETE FROM pieces WHERE score_id = ?", (score_id,))

    # ------------------------------------------------------------- passages
    def passages(self, score_id: Optional[int] = None) -> list[dict]:
        sql, params = "SELECT * FROM passages", ()
        if score_id is not None:
            sql, params = sql + " WHERE score_id = ?", (score_id,)
        return [dict(r) for r in self.db.execute(sql + " ORDER BY score_id, first, last, id", params)]

    def passage(self, passage_id: int) -> Optional[dict]:
        row = self.db.execute("SELECT * FROM passages WHERE id = ?", (passage_id,)).fetchone()
        return dict(row) if row else None

    def tracks(self, score_id: Optional[int] = None) -> list[dict]:
        """Une entrée par passage et par main, avec son avancement. ``silent`` : cette main n'a
        rien à jouer. Une musique sur une seule portée n'a que « mains ensemble »."""
        hands = {r["score_id"]: json.loads(r["hands"] or "{}")
                 for r in self.db.execute("SELECT score_id, hands FROM pieces")}
        states = {}
        for r in self.db.execute("SELECT * FROM passage_hands"):
            states.setdefault(r["passage_id"], {})[r["hand"]] = dict(r)
        out = []
        for p in self.passages(score_id):
            out += _tracks(p, hands[p["score_id"]], states.get(p["id"], {}))
        return out

    def track(self, passage_id: int, hand: str = BOTH) -> Optional[dict]:
        p = self.passage(passage_id)
        tracks = self.tracks(p["score_id"]) if p else []
        return next((t for t in tracks if t["id"] == passage_id and t["hand"] == hand), None)

    def add_passage(self, score_id: int, first: int, last: int, name: str = "") -> int:
        with self.db:
            return self.db.execute(
                "INSERT INTO passages(score_id, first, last, name) VALUES (?,?,?,?)",
                (score_id, min(first, last), max(first, last), name)).lastrowid

    def edit_passage(self, passage_id: int, first: int, last: int, name: str = ""):
        with self.db:
            self.db.execute("UPDATE passages SET first = ?, last = ?, name = ? WHERE id = ?",
                            (min(first, last), max(first, last), name, passage_id))

    def delete_passage(self, passage_id: int):
        with self.db:
            self.db.execute("DELETE FROM passages WHERE id = ?", (passage_id,))

    def record(self, passage_id: int, hand: str, bpm: int, rating: int, duration_s: float,
               today: Optional[date] = None, notes: int = 0, good: int = 0):
        """Enregistre une séance sur un passage et fixe sa prochaine révision. ``good`` : notes
        justes parmi les ``notes`` écoutées (0 sans écoute du piano)."""
        today = today or date.today()
        track = self.track(passage_id, hand)
        if track is None:
            return
        target = self.piece(track["score_id"])["target_bpm"]
        status = next_status(track["status"], bpm, target, rating)
        interval = next_interval(track["interval_days"], rating)
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO passage_hands"
                "(passage_id, hand, status, bpm, due, interval_days) VALUES (?,?,?,?,?,?)",
                (passage_id, hand, status, int(bpm), due_date(today, interval), interval))
            self.db.execute(
                "INSERT INTO piece_log(score_id, passage_id, day, hand, bpm, rating, duration_s, "
                "notes, good, progress) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (track["score_id"], passage_id, today.isoformat(), hand, int(bpm), rating,
                 duration_s, notes, good, progress(self.tracks(track["score_id"]), target)))

    # -------------------------------------------------------- statistiques
    def stats(self, score_id: Optional[int] = None, since: str = "") -> dict:
        """Travail enregistré depuis le jour ``since``, pour un morceau ou tous. ``accuracy`` :
        part de notes justes, ``None`` si le piano n'a pas été écouté."""
        r = self.db.execute(
            "SELECT COUNT(*) AS sessions, COALESCE(SUM(duration_s), 0) AS seconds, "
            "MAX(day) AS last_day, SUM(good) * 1.0 / NULLIF(SUM(notes), 0) AS accuracy, "
            "MAX(CASE WHEN rating >= ? THEN bpm END) AS best_bpm "
            "FROM piece_log WHERE day >= ? AND (? IS NULL OR score_id = ?)",
            (GOOD, since, score_id, score_id)).fetchone()
        return dict(r)

    def progress_by_day(self, score_id: int) -> dict[str, float]:
        """Avancement du morceau (0 à 1) à la fin de chaque jour travaillé."""
        rows = self.db.execute("SELECT day, progress FROM piece_log WHERE score_id = ? "
                               "AND progress IS NOT NULL ORDER BY id", (score_id,))
        return {r["day"]: r["progress"] for r in rows}

    def difficult(self) -> list[dict]:
        """Passages (et mains) jugés difficiles la dernière fois, les plus souvent difficiles
        d'abord ; ``hard`` : nombre de séances difficiles."""
        last, hard = {}, {}
        for r in self.db.execute("SELECT passage_id, hand, rating FROM piece_log "
                                 "WHERE passage_id IS NOT NULL ORDER BY id"):
            key = r["passage_id"], r["hand"]
            last[key] = r["rating"]
            hard[key] = hard.get(key, 0) + (r["rating"] == HARD)
        out = [{**t, "hard": hard[t["id"], t["hand"]]} for t in self.tracks()
               if last.get((t["id"], t["hand"])) == HARD]
        return sorted(out, key=lambda t: -t["hard"])

    def next(self, today: Optional[date] = None) -> Optional[dict]:
        """Passage et main à travailler maintenant, tous morceaux confondus."""
        return next_track(self.tracks(), today or date.today())
