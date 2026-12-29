"""Cours de théorie : leçons courtes pour débutants, illustrées, avec quelques questions.

Tout le contenu est ici, sans dépendance à l'interface : une leçon est une suite de parties
(cartes) faites de textes et de figures (portée, clavier, rythme, signes), et un générateur
de questions. Dans les textes, ``{F#}`` ou ``{C4}`` est remplacé par le nom de la note dans la
notation choisie (Fa#, Do4 ou F#, C4) : voir ``fill``.
"""
from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Callable, Optional

from .exercise import CHORDS, COUNT, INTERVAL_NAMES, INTERVALS
from .i18n import N_, Table, note_names, ordinal, tr, translated, trn, upper_first
from .keys import FLAT_ORDER, SHARP_ORDER, displayed_accidentals, key_alters, signs_text
from .notes import BASS, LETTERS, TREBLE, Note, note_at
from .rhythm import Figure
from .scales import key_of

QUESTIONS = 5  # par leçon
PASS_MARK = 4  # bonnes réponses pour que la leçon soit acquise
PROGRESS_KEY = "theory"
THEORY = "theory"  # mode des séances enregistrées


def _note(text: str) -> Note:
    return Note.parse(text if text[-1].isdigit() else text + "4")


def fill(text: str, naming: str = "latin") -> str:
    """Remplace ``{F#}`` par le nom de la note, ``{F#4}`` par le nom et l'octave. Les signes
    doubles (« : », « ? », guillemets) restent sur la ligne du mot voisin."""
    text = re.sub(r" (?=[:?!;»])|(?<=«) ", "\u00A0", text)
    return note_names(text, naming)


def token(note: Note, octave: bool = False) -> str:
    """Nom d'une note à insérer dans un texte : ``{F#}`` ou ``{F#4}``."""
    sign = {1: "#", -1: "b", 0: ""}[note.alter]
    return "{" + LETTERS[note.letter] + sign + (str(note.octave) if octave else "") + "}"


# ------------------------------------------------------------------ figures
@translated("text")
@dataclass(frozen=True)
class Text:
    text: str


@translated("text")
@dataclass(frozen=True)
class Tip:
    """Astuce ou remarque, mise en retrait."""
    text: str


@translated("labels")
@dataclass(frozen=True)
class Staff:
    """Portée. ``notes`` : une chaîne par colonne, ``"C4"`` ou ``"C4 E4 G4"`` (superposées).

    ``labels`` : ``None`` pour les noms, sinon un texte par colonne (``""`` : rien).
    Sur les deux portées, le do central et au-dessus vont en clé de sol ; ``"bass:C4"``
    impose la portée. Seule la note du bas d'un accord peut porter une altération.
    """
    notes: tuple[str, ...] = ()
    mode: str = TREBLE
    labels: Optional[tuple[str, ...]] = None
    key: int = 0

    def columns(self) -> list[tuple[str, list[Note]]]:
        """``(clé, notes du grave à l'aigu)`` de chaque colonne."""
        out = []
        for text in self.notes:
            clef, _, names = text.rpartition(":")
            notes = sorted((Note.parse(n) for n in names.split()), key=lambda n: n.step)
            if not clef:
                clef = self.mode
                if clef == "grand":
                    clef = TREBLE if notes[0].step >= 28 else BASS
            out.append((clef, notes))
        return out

    def accidentals(self) -> list[Optional[int]]:
        return displayed_accidentals([(c, notes[0]) for c, notes in self.columns()], self.key)

    def sounds(self) -> list[tuple[int, ...]]:
        return [tuple(n.midi for n in notes) for _, notes in self.columns()]


@dataclass(frozen=True)
class Keys:
    """Clavier, de la touche blanche ``low`` à ``high``. ``marks`` : (note, texte), dans l'ordre
    où elles sont jouées ; un texte ``None`` affiche le nom de la note."""
    low: str = "C4"
    high: str = "C5"
    marks: tuple[tuple[str, Optional[str]], ...] = ()
    chord: bool = False  # les notes marquées sont jouées ensemble
    listen: bool = True

    def notes(self) -> list[Note]:
        return [Note.parse(n) for n, _ in self.marks]

    def sounds(self) -> list[tuple[int, ...]]:
        midis = [n.midi for n in self.notes()]
        return [tuple(midis)] if self.chord else [(m,) for m in midis]


@dataclass(frozen=True)
class Rhythm:
    """Mesures : ``"1 1 2 | .5 .5 r1 2~"`` (durées en noires, ``r`` silence, ``~`` lié à la suite)."""
    text: str
    beats: int = 4
    signature: bool = True
    counts: bool = True

    def measures(self) -> list[list[Figure]]:
        return [[Figure(Fraction(t.strip("r~")), t.startswith("r")) for t in m.split()]
                for m in self.text.split("|")]

    def ties(self) -> list[tuple[int, int]]:
        """(mesure, figure) de chaque note liée à la suivante."""
        return [(m, i) for m, measure in enumerate(self.text.split("|"))
                for i, t in enumerate(measure.split()) if t.endswith("~")]

    def onsets(self) -> list[tuple[Fraction, int, int]]:
        """(position en noires, mesure, figure) des notes frappées : pas les silences, ni la
        seconde note d'une liaison."""
        out, held = [], False
        for m, measure in enumerate(self.measures()):
            pos = Fraction(m * self.beats)
            for i, f in enumerate(measure):
                if not f.rest and not held:
                    out.append((pos, m, i))
                held = (m, i) in self.ties()
                pos += f.duration
        return out

    def count_marks(self) -> list[tuple[Fraction, str]]:
        """« 1 2 3 4 », ou « 1 et 2 et » s'il y a des croches."""
        half = any(f.duration.denominator > 1 for m in self.measures() for f in m)
        out = []
        for m in range(len(self.measures())):
            for b in range(self.beats):
                out.append((Fraction(m * self.beats + b), str(b + 1)))
                if half:
                    out.append((m * self.beats + b + Fraction(1, 2), tr("et")))
        return out


@translated("rows")
@dataclass(frozen=True)
class Signs:
    """Tableau de signes : (caractères Bravura, nom, explication)."""
    rows: tuple[tuple[str, str, str], ...]


@translated("title")
@dataclass(frozen=True)
class Part:
    title: str
    blocks: tuple


@translated("title")
@dataclass(frozen=True)
class Practice:
    """Exercice de l'appli conseillé après la leçon."""
    title: str
    kind: str  # exercise, path, rhythm, scales, library, pieces
    params: dict = field(default_factory=dict, hash=False)


@dataclass(frozen=True)
class Question:
    prompt: str
    choices: tuple[str, ...] = ()
    answer: int = 0
    key: Optional[Note] = None  # réponse au clavier, à n'importe quelle octave
    figure: object = None
    sounds: tuple[tuple[int, ...], ...] = ()  # à écouter avant de répondre
    explain: str = ""

    def right_key(self, step: int, alter: int) -> bool:
        white, black = key_of(self.key)
        return (step % 7, alter) == (white % 7, black)

    @property
    def solution(self) -> str:
        return token(self.key) if self.key else self.choices[self.answer]


@translated("title", "summary")
@dataclass(frozen=True)
class Lesson:
    id: str
    title: str
    summary: str
    parts: tuple[Part, ...]
    make: Callable[[random.Random], list[Question]]
    practice: Optional[Practice] = None

    def questions(self, rng: Optional[random.Random] = None, sound: bool = True) -> list[Question]:
        """Questions tirées au hasard ; sans le son, celles à écouter sont laissées de côté."""
        rng = rng or random.Random()
        pool = [q for q in self.make(rng) if sound or not q.sounds]
        picked = rng.sample(pool, QUESTIONS)
        # Une question à écouter au moins, quand la leçon en a.
        heard = [q for q in pool if q.sounds]
        if heard and not any(q.sounds for q in picked):
            picked[-1] = rng.choice(heard)
        return picked


@translated("title")
@dataclass(frozen=True)
class Chapter:
    title: str
    lessons: tuple[Lesson, ...]


# ---------------------------------------------------------------- questions
def ask(rng, prompt, right, wrong, explain="", figure=None, sounds=(), count=4) -> Question:
    """Question à choix : la bonne réponse et des mauvaises tirées dans ``wrong``. Les textes fixes
    sont traduits ici."""
    right = tr(right)
    others = [w for w in dict.fromkeys(map(tr, wrong)) if w != right]
    choices = [right, *rng.sample(others, min(count - 1, len(others)))]
    rng.shuffle(choices)
    return Question(tr(prompt), tuple(choices), choices.index(right), figure=figure,
                    sounds=tuple(sounds), explain=tr(explain))


def press(name, explain="", prompt=N_("Touchez le {note} sur le clavier.")) -> Question:
    note = _note(name)
    return Question(tr(prompt, note=token(note)), key=note, explain=tr(explain))


ALL_NAMES = ["{" + letter + "}" for letter in LETTERS]


def _name_note(rng, clef, position, octave=False) -> Question:
    note = note_at(clef, position)
    near = [Note(note.step + d) for d in (-3, -2, -1, 1, 2, 3)]
    values = dict(note=token(note, octave), nth=ordinal(position // 2 + 1, feminine=True))
    if not 0 <= position <= 8:
        explain = tr("C'est un {note} : comptez les notes depuis la ligne la plus proche.", **values)
    elif position % 2:
        explain = tr("C'est un {note}, dans l'interligne au-dessus de la {nth} ligne en partant du "
                     "bas.", **values)
    else:
        explain = tr("C'est un {note}, sur la {nth} ligne en partant du bas.", **values)
    return ask(rng, "Quelle est cette note ?", token(note, octave),
               [token(n, octave) for n in near], explain,
               Staff((f"{clef}:{LETTERS[note.letter]}{note.octave}",), clef, ("",)))


# --------------------------------------------- chapitre 1 : le clavier et la portée
def _q_keyboard(rng):
    where = Table({"C": "juste à gauche d'un groupe de deux touches noires",
             "D": "entre les deux touches noires du groupe de deux",
             "E": "juste à droite d'un groupe de deux touches noires",
             "F": "juste à gauche d'un groupe de trois touches noires",
             "G": "entre la 1re et la 2e touche noire du groupe de trois",
             "A": "entre la 2e et la 3e touche noire du groupe de trois",
             "B": "juste à droite d'un groupe de trois touches noires"})
    out = [press(n, tr("Le {note} est {where}.", note=f"{{{n}}}", where=where[n])) for n in rng.sample(LETTERS, 4)]
    for n in rng.sample(LETTERS, 3):
        out.append(ask(rng, "Quel est le nom de la touche marquée ?", f"{{{n}}}", ALL_NAMES,
                       tr("C'est un {note} : il est {where}.", note=f"{{{n}}}", where=where[n]),
                       Keys("C4", "B4", ((n + "4", "?"),), listen=False)))
    out.append(ask(rng, "Écoutez les deux notes. La seconde est…", "plus aiguë", ["plus grave"],
                   "Vers la droite du clavier, les sons deviennent plus aigus.",
                   sounds=((60,), (72,))))
    out.append(ask(rng, "Écoutez les deux notes. La seconde est…", "plus grave", ["plus aiguë"],
                   "Vers la gauche du clavier, les sons deviennent plus graves.",
                   sounds=((67,), (55,))))
    return out


def _q_treble(rng):
    out = [_name_note(rng, TREBLE, p) for p in rng.sample(range(9), 5)]
    out.append(ask(rng, "Autour de quelle ligne la clé de sol s'enroule-t-elle ?",
                   "La 2e", ["La 1re", "La 3e", "La 4e"],
                   "La 2e ligne en partant du bas : c'est celle du {G4}."))
    out.append(ask(rng, "Dans quel sens numérote-t-on les lignes de la portée ?",
                   "De bas en haut", ["De haut en bas"], "La 1re ligne est celle du bas."))
    return out


def _q_bass(rng):
    out = [_name_note(rng, BASS, p) for p in rng.sample(range(9), 5)]
    out.append(ask(rng, "Quelle note se trouve entre les deux points de la clé de fa ?",
                   "{F3}", ["{F4}", "{G3}", "{C4}"],
                   "Les deux points encadrent la 4e ligne, celle du {F3}."))
    out.append(ask(rng, "Au piano, la portée en clé de fa est le plus souvent jouée par…",
                   "la main gauche", ["la main droite"],
                   "La clé de fa sert aux notes graves, à gauche du clavier."))
    return out


def _q_ledger(rng):
    out = [_name_note(rng, clef, p, octave=True)
           for clef, p in rng.sample([(TREBLE, p) for p in (-4, -3, -2, -1, 9, 10, 11, 12)]
                                     + [(BASS, p) for p in (-2, -1, 9, 10, 11, 12)], 5)]
    out.append(ask(rng, "Quelle note vient juste après {B3} en montant ?", "{C4}",
                   ["{C3}", "{B4}", "{A3}"], "Le numéro d'octave augmente à chaque {C}."))
    out.append(ask(rng, "Où écrit-on le do central en clé de fa ?",
                   "Sur une ligne ajoutée au-dessus de la portée",
                   ["Sur une ligne ajoutée sous la portée", "Sur la ligne du milieu"],
                   "Il est juste au-dessus de la portée de fa, et juste sous la portée de sol."))
    return out


KEYBOARD = Lesson(
    "keyboard", "Les touches du piano", "Se repérer et nommer les touches",
    (Part("Sept notes qui se répètent", (
        Text("Les touches blanches portent sept noms, toujours dans le même ordre : {C}, {D}, {E}, "
             "{F}, {G}, {A}, {B}. Après le {B}, on recommence au {C}."),
        Keys("C4", "C5", tuple((n, None) for n in "C4 D4 E4 F4 G4 A4 B4 C5".split())),
        Text("Vers la droite, les sons sont plus aigus. Vers la gauche, ils sont plus graves."))),
     Part("Se repérer avec les touches noires", (
         Text("Les touches noires vont par groupes de deux et de trois. Le {C} est la touche "
              "blanche juste à gauche d'un groupe de deux."),
         Keys("C3", "B4", (("C3", None), ("C4", None))),
         Text("Le {F} est juste à gauche d'un groupe de trois."),
         Keys("C3", "B4", (("F3", None), ("F4", None))),
         Tip("Avec ces deux repères, on retrouve toutes les autres touches en comptant une ou "
             "deux touches."))),
     Part("L'octave", (
         Text("La distance d'un {C} au {C} suivant s'appelle une octave. Les deux notes se "
              "ressemblent beaucoup : l'une est simplement plus aiguë."),
         Keys("C4", "C5", (("C4", None), ("C5", None))),
         Text("Le {C} proche du milieu du piano s'appelle le do central. L'appli le note {C4}."),
         Tip("Certains livres français l'appellent Do3 : c'est la même touche, seule la "
             "numérotation change.")))),
    _q_keyboard,
    Practice("Lire ses premières notes", "path"))

TREBLE_CLEF = Lesson(
    "treble", "La portée et la clé de sol", "Lire les notes de la main droite",
    (Part("La portée", (
        Text("La musique s'écrit sur cinq lignes : la portée. Une note se pose sur une ligne ou "
             "entre deux lignes, dans un interligne. Les lignes se comptent de bas en haut."),
        Text("Plus la note est haute sur la portée, plus elle est aiguë. De la ligne à "
             "l'interligne voisin, on passe à la touche blanche voisine."),
        Staff(("E4", "F4", "G4", "A4", "B4")))),
     Part("La clé de sol", (
         Text("La clé, au début de la portée, donne le nom d'une ligne. La clé de sol s'enroule "
              "autour de la 2e ligne : une note posée là est un {G4}."),
         Staff(("G4",)),
         Text("Toutes les autres notes se déduisent de celle-ci. Au piano, la clé de sol sert "
              "surtout à la main droite."))),
     Part("Les notes de la portée", (
         Text("Sur les lignes, de bas en haut :"),
         Staff(("E4", "G4", "B4", "D5", "F5")),
         Text("Dans les interlignes, de bas en haut :"),
         Staff(("F4", "A4", "C5", "E5")),
         Tip("Inutile de tout apprendre d'un coup : retenez bien {G4} et {C5}, puis comptez à "
             "partir de la plus proche.")))),
    _q_treble,
    Practice("Lire 20 notes en clé de sol", "exercise",
             dict(mode=COUNT, note_count=20, clefs=(TREBLE,), octaves=1)))

BASS_CLEF = Lesson(
    "bass", "La clé de fa", "Lire les notes de la main gauche",
    (Part("Une clé pour les notes graves", (
        Text("Les notes graves s'écrivent avec la clé de fa. Ses deux points encadrent la "
             "4e ligne : une note posée là est un {F3}."),
        Staff(("F3",), BASS),
        Text("Au piano, elle sert surtout à la main gauche."))),
     Part("Les notes de la portée", (
         Text("Sur les lignes, de bas en haut :"),
         Staff(("G2", "B2", "D3", "F3", "A3"), BASS),
         Text("Dans les interlignes, de bas en haut :"),
         Staff(("A2", "C3", "E3", "G3"), BASS),
         Tip("Attention : une même place n'a pas le même nom dans les deux clés. La ligne du bas "
             "est un {E4} en clé de sol, un {G2} en clé de fa."))),
     Part("Les deux portées ensemble", (
         Text("Une partition de piano réunit les deux portées avec une accolade. Celle du haut est "
              "en général pour la main droite, celle du bas pour la main gauche. Ce qui est "
              "aligné verticalement se joue en même temps."),
         Staff(("C3", "E3", "G3", "C4", "E4", "G4", "C5"), "grand")))),
    _q_bass,
    Practice("Lire 20 notes en clé de fa", "exercise",
             dict(mode=COUNT, note_count=20, clefs=(BASS,), octaves=1)))

LEDGER = Lesson(
    "ledger", "Au-delà de la portée", "Lignes supplémentaires, do central et octaves",
    (Part("Les lignes supplémentaires", (
        Text("Quand une note est trop haute ou trop basse pour la portée, on ajoute de petites "
             "lignes, juste pour elle. On continue de compter ligne, interligne, ligne…"),
        Staff(("F5", "G5", "A5", "B5", "C6")),
        Staff(("E4", "D4", "C4", "B3", "A3")))),
     Part("Le do central", (
         Text("Le do central est entre les deux portées : une ligne sous la clé de sol, une ligne "
              "au-dessus de la clé de fa. C'est la même touche, écrite de deux façons."),
         Staff(("C4", "bass:C4"), "grand"))),
     Part("Le numéro d'octave", (
         Text("Le chiffre après le nom indique l'octave. Il augmente à chaque {C} : après {B3} "
              "vient {C4}."),
         Keys("G3", "F4", (("A3", None), ("B3", None), ("C4", None), ("D4", None)))))),
    _q_ledger,
    Practice("Lire 20 notes sur 2 octaves", "exercise",
             dict(mode=COUNT, note_count=20, clefs=(TREBLE, BASS), octaves=2)))


# --------------------------------------------------------- chapitre 2 : le rythme
NOTE_4, NOTE_2, NOTE_1, NOTE_8, NOTE_16 = "\uE1D2", "\uE1D3", "\uE1D5", "\uE1D7", "\uE1D9"
REST_4, REST_2, REST_1, REST_8, REST_16 = "\uE4E3", "\uE4E4", "\uE4E5", "\uE4E6", "\uE4E7"
FIGURES = ((NOTE_4, "Une ronde", "4 temps"), (NOTE_2, "Une blanche", "2 temps"),
           (NOTE_1, "Une noire", "1 temps"), (NOTE_8, "Une croche", "un demi-temps"))
RESTS = ((REST_4, "Une pause", "4 temps"), (REST_2, "Une demi-pause", "2 temps"),
         (REST_1, "Un soupir", "1 temps"), (REST_8, "Un demi-soupir", "un demi-temps"))
LENGTHS = ["4 temps", "3 temps", "2 temps", "1 temps", "un demi-temps"]


def _q_pulse(rng):
    out = [ask(rng, tr("Dans une mesure à {n}/4, combien de noires peut-on placer ?", n=n), str(n),
               ["2", "3", "4", "6"], 
                   tr("Le chiffre du haut donne le nombre de temps : {n}.", n=n))
           for n in (2, 3, 4)]
    out += [ask(rng, "Dans le chiffrage, que dit le chiffre du haut ?",
                "Le nombre de temps par mesure",
                ["Le nombre de mesures", "La vitesse du morceau", "Le doigt à utiliser"],
                "3/4 : trois temps dans chaque mesure."),
            ask(rng, "Qu'est-ce qui sépare deux mesures ?", "Une barre verticale",
                ["Une clé", "Un silence", "Un point"],
                "C'est la barre de mesure. La dernière du morceau est double, avec un trait épais."),
            ask(rng, "Quel temps est naturellement le plus appuyé ?", "Le premier",
                ["Le deuxième", "Le dernier"],
                "Le premier temps de chaque mesure est le temps fort."),
            ask(rng, "À 60 pulsations par minute, une pulsation dure…", "1 seconde",
                ["2 secondes", "une demi-seconde"], "60 pulsations en 60 secondes.")]
    return out


_MISSING = (("1 1 1", "Une noire"), ("2", "Une blanche"), ("2 1", "Une noire"),
            ("1 1", "Une blanche"), ("1 1 .5 .5", "Une noire"), (".5 .5 1", "Une blanche"),
            ("1 2 .5", "Une croche"))


def _q_values(rng):
    out = []
    for char, name, length in FIGURES:
        out.append(ask(rng, "Combien de temps dure cette note, à 4/4 ?", length, LENGTHS,
                       tr("{name} dure {length}.", name=tr(name), length=tr(length)), Signs(((char, "", ""),))))
    for text, right in rng.sample(_MISSING, 2):
        out.append(ask(rng, "Il manque une note à la fin de cette mesure à 4 temps. Laquelle ?",
                       right, [f[1] for f in FIGURES],
                       "La somme des durées doit faire 4 temps.",
                       Rhythm(text, counts=False)))
    out.append(ask(rng, "Combien de croches faut-il pour remplir une blanche ?", "4",
                   ["2", "3", "8"], "Une blanche vaut deux noires, et chaque noire deux croches."))
    return out


def _q_rests(rng):
    out = []
    for char, name, length in RESTS:
        out.append(ask(rng, "Combien de temps dure ce silence, à 4/4 ?", length, LENGTHS,
                       tr("{name} dure {length}.", name=tr(name), length=tr(length)), Signs(((char, "", ""),))))
    out.append(ask(rng, "Quel silence dure autant qu'une noire ?", "Le soupir",
                   ["La pause", "La demi-pause", "Le demi-soupir"],
                   "Noire et soupir durent 1 temps."))
    out.append(ask(rng, "Le petit rectangle posé sur une ligne est…", "une demi-pause",
                   ["une pause", "un soupir"],
                   "La demi-pause est posée sur la ligne, la pause est suspendue dessous."))
    out.append(ask(rng, "Combien de notes joue-t-on dans cette mesure ?", "2", ["1", "3", "4"],
                   "On compte les silences sans jouer.", Rhythm("1 r1 1 r1")))
    return out


def _q_dots(rng):
    return [
        ask(rng, "Combien de temps dure une blanche pointée, à 4/4 ?", "3 temps", LENGTHS,
            "2 temps, plus la moitié : 2 + 1 = 3."),
        ask(rng, "Combien de temps dure une noire pointée, à 4/4 ?", "1 temps et demi",
            ["1 temps", "2 temps", "3 temps"], "1 temps, plus la moitié : un temps et demi."),
        ask(rng, "Deux noires de même hauteur sont liées. On joue…",
            "une seule note de 2 temps",
            ["deux notes de 1 temps", "une seule note de 1 temps"],
            "La liaison de prolongation additionne les durées, sans rejouer la note."),
        ask(rng, "Quelle note complète une noire pointée pour faire 2 temps ?", "Une croche",
            ["Une noire", "Une blanche", "Une ronde"], "1 temps et demi + un demi-temps."),
        ask(rng, "Que fait le point placé à droite d'une note ?",
            "Il l'allonge de la moitié de sa durée",
            ["Il double sa durée", "Il la rend plus courte", "Il la rend plus forte"],
            "Un point au-dessus ou au-dessous de la note veut dire autre chose : la jouer piquée."),
        ask(rng, "Combien de fois appuie-t-on sur la touche ?", "3 fois",
            ["2 fois", "4 fois", "5 fois"], "Les deux notes liées ne comptent que pour un appui.",
            Rhythm("1 1 1~ 1", counts=False)),
    ]


def _q_meters(rng):
    out = [ask(rng, "Quel est le chiffrage de cette mesure ?", f"{beats}/4", ["2/4", "3/4", "4/4"],
               tr("Il y a {n} temps dans la mesure.", n=beats),
               Rhythm(text, beats, signature=False, counts=False))
           for text, beats in rng.sample([("1 1 1", 3), ("2 1", 3), ("1 .5 .5", 2), ("2 1 1", 4),
                                          ("1 1", 2), ("1 .5 .5 1", 3), ("2 2", 4)], 3)]
    out += [ask(rng, "Une valse a…", "3 temps", ["2 temps", "4 temps"],
                "Un temps fort puis deux temps légers : UN, deux, trois."),
            ask(rng, "Le signe C placé après la clé remplace…", "4/4", ["2/4", "3/4", "6/8"],
                "C, c'est la mesure à quatre temps."),
            ask(rng, "Dans une mesure à 6/8, comment groupe-t-on les croches ?", "Par trois",
                ["Par deux", "Par quatre"], "Deux temps de trois croches chacun.")]
    return out


PULSE = Lesson(
    "pulse", "La pulsation et la mesure", "Compter les temps et lire le chiffrage",
    (Part("La pulsation", (
        Text("La pulsation est le battement régulier de la musique, celui que l'on marque du pied. "
             "Chaque battement est un temps."),
        Text("Le tempo donne sa vitesse, en battements par minute (bpm). À 60 bpm, il y a un temps "
             "par seconde."),
        Rhythm("1 1 1 1"))),
     Part("La mesure", (
         Text("Les temps sont regroupés en mesures, séparées par des barres verticales. Le premier "
              "temps de chaque mesure est un peu plus appuyé."),
         Rhythm("1 1 1 | 1 1 1", 3))),
     Part("Le chiffrage", (
         Text("Au début du morceau, deux chiffres superposés indiquent la mesure. Celui du haut "
              "donne le nombre de temps. Celui du bas dit quelle note vaut un temps : 4 pour la "
              "noire."),
         Signs(((" \uE084\uE084", "4/4", "Quatre temps par mesure, le plus courant"),
                (" \uE083\uE084", "3/4", "Trois temps par mesure, comme une valse"),
                (" \uE082\uE084", "2/4", "Deux temps par mesure, comme une marche"))),
         Tip("Comptez à voix haute en jouant : 1, 2, 3, 4. C'est la meilleure façon de garder le "
             "rythme.")))),
    _q_pulse,
    Practice("Frapper un rythme simple", "rhythm", dict(bpm=60, level=1, measures=8)))

VALUES = Lesson(
    "values", "La durée des notes", "Ronde, blanche, noire et croche",
    (Part("Chaque forme a sa durée", (
        Text("La place d'une note donne sa hauteur, sa forme donne sa durée. Voici les durées "
             "quand la noire vaut un temps :"),
        Signs(((NOTE_4, "Ronde", "4 temps"), (NOTE_2, "Blanche", "2 temps"),
               (NOTE_1, "Noire", "1 temps"), (NOTE_8, "Croche", "un demi-temps"),
               (NOTE_16, "Double croche", "un quart de temps"))),
        Text("Chaque durée vaut la moitié de la précédente."))),
     Part("Rondes, blanches et noires", (
         Text("Touchez Écouter et comptez avec le métronome."),
         Rhythm("4 | 2 2"), Rhythm("1 1 1 1 | 2 1 1"))),
     Part("Les croches", (
         Text("Deux croches remplissent un temps. Quand elles se suivent, leurs crochets se "
              "rejoignent en une barre. On compte « 1 et 2 et »."),
         Rhythm("1 .5 .5 1 .5 .5")))),
    _q_values,
    Practice("Frapper des rythmes avec croches", "rhythm", dict(bpm=60, level=2, measures=8)))

REST = Lesson(
    "rests", "Les silences", "Quand il ne faut pas jouer",
    (Part("À chaque note son silence", (
        Text("Un silence se compte comme une note, mais on ne joue pas. Chaque durée a le sien :"),
        Signs(((REST_4, "Pause", "4 temps, comme la ronde"),
               (REST_2, "Demi-pause", "2 temps, comme la blanche"),
               (REST_1, "Soupir", "1 temps, comme la noire"),
               (REST_8, "Demi-soupir", "un demi-temps, comme la croche"),
               (REST_16, "Quart de soupir", "un quart de temps, comme la double croche"))),
        Tip("Pause et demi-pause se ressemblent : la pause est suspendue sous la ligne, la "
            "demi-pause est posée dessus."))),
     Part("Compter les silences", (
         Text("Continuez de compter pendant le silence, et relevez la main : le son doit "
              "s'arrêter."),
         Rhythm("1 r1 1 r1 | 2 r2"), Rhythm("1 r.5 .5 1 r1")))),
    _q_rests,
    Practice("Frapper des rythmes avec silences", "rhythm", dict(bpm=60, level=2, measures=8)))

DOTS = Lesson(
    "dots", "Le point et la liaison", "Allonger une note",
    (Part("Le point", (
        Text("Un point à droite d'une note l'allonge de la moitié de sa durée. La blanche pointée "
             "dure 2 + 1 = 3 temps."),
        Rhythm("3 1"),
        Text("La noire pointée dure un temps et demi. Elle est presque toujours suivie d'une "
             "croche, qui complète les 2 temps."),
        Rhythm("1.5 .5 1 1"))),
     Part("La liaison", (
         Text("Une courbe entre deux notes de même hauteur les relie : on joue la première et on "
              "garde la touche enfoncée pendant la durée des deux. Elle permet de tenir une note "
              "par-dessus la barre de mesure."),
         Rhythm("1 1 2~ | 1 1 2"),
         Tip("Une courbe au-dessus de notes différentes est autre chose : le legato. Il demande "
             "de les enchaîner sans coupure.")))),
    _q_dots,
    Practice("Frapper des rythmes pointés", "rhythm", dict(bpm=60, level=3, measures=8)))

METERS = Lesson(
    "meters", "Les mesures courantes", "2/4, 3/4, 4/4 et 6/8",
    (Part("Deux, trois ou quatre temps", (
        Text("Chaque mesure a son balancement. Écoutez où tombe le temps appuyé."),
        Text("À 2/4, comme une marche : UN, deux."), Rhythm("1 1 | 1 .5 .5", 2),
        Text("À 3/4, comme une valse : UN, deux, trois."), Rhythm("1 1 1 | 2 1", 3),
        Text("À 4/4, dans la plupart des chansons : UN, deux, trois, quatre."),
        Rhythm("1 1 1 1 | 2 1 1"))),
     Part("Autres écritures", (
         Signs(((" \uE08A", "C", "La même chose que 4/4"),
                (" \uE08B", "C barré", "2/2 : deux temps, la blanche vaut un temps"),
                (" \uE086\uE088", "6/8", "Six croches, groupées par trois : deux temps balancés"))),
         Text("À 6/8, on compte « 1 2 3 4 5 6 » en appuyant le 1 et le 4. Beaucoup de berceuses "
              "sont écrites ainsi.")))),
    _q_meters,
    Practice("Frapper des rythmes", "rhythm", dict(bpm=70, level=2, measures=8)))


# ---------------------------------------- chapitre 3 : dièses, bémols et tonalités
def _q_accidentals(rng):
    out = [press(n, e) for n, e in rng.sample([
        ("F#", "{F#} est la touche noire juste à droite du {F}."),
        ("C#", "{C#} est la touche noire juste à droite du {C}."),
        ("G#", "{G#} est la touche noire juste à droite du {G}."),
        ("Bb", "{Bb} est la touche noire juste à gauche du {B}."),
        ("Eb", "{Eb} est la touche noire juste à gauche du {E}."),
        ("Ab", "{Ab} est la touche noire juste à gauche du {A}.")], 3)]
    for low, high, half in rng.sample([("E", "F", True), ("C", "D", False), ("B", "C", True),
                                       ("F", "G", False), ("A", "B", False)], 2):
        top = Note(_note(low).step + 1)
        out.append(ask(rng, tr("Quelle distance y a-t-il entre {low} et le {high} qui suit ?",
                               low=f"{{{low}}}", high=f"{{{high}}}"),
                       "Un demi-ton" if half else "Un ton", ["Un demi-ton", "Un ton"],
                       "Aucune touche noire entre les deux : c'est un demi-ton." if half
                       else "Il y a une touche noire entre les deux : c'est un ton.",
                       Keys("C4", "C5", ((low + "4", None), (f"{high}{top.octave}", None)))))
    sharp, flat = rng.choice([("{F#}", "{Gb}"), ("{C#}", "{Db}"), ("{G#}", "{Ab}"), ("{A#}", "{Bb}")])
    out.append(ask(rng, tr("Quel autre nom porte la touche {note} ?", note=sharp), flat,
                   ["{Gb}", "{Db}", "{Ab}", "{Bb}"],
                   "Une touche noire est le dièse de la blanche de gauche et le bémol de celle de "
                   "droite."))
    out.append(ask(rng, "Dans une mesure, un dièse placé devant une note vaut…",
                   "jusqu'à la fin de la mesure",
                   ["seulement pour cette note", "jusqu'à la fin du morceau"],
                   "La barre de mesure annule l'altération."))
    return out


def major_scale(fifths: int) -> list[Note]:
    """Gamme majeure, de la tonique à son octave, à partir de l'octave 4."""
    tonic = _note(MAJOR_TONICS[fifths])
    alters = key_alters(fifths)
    return [Note(s, alters.get(s % 7, 0)) for s in range(tonic.step, tonic.step + 8)]


MAJOR_TONICS = {0: "C", 1: "G", 2: "D", 3: "A", 4: "E", -1: "F", -2: "Bb", -3: "Eb", -4: "Ab"}
MINOR_TONICS = {0: "A", 1: "E", 2: "B", 3: "F#", 4: "C#", -1: "D", -2: "G", -3: "C", -4: "F"}


def _q_major(rng):
    out = []
    for fifths in rng.sample([1, 2, -1, -2], 3):
        scale = major_scale(fifths)
        altered = [i for i in range(1, 7) if scale[i].alter]
        i = rng.choice(altered)
        names = [token(n) for n in scale]
        shown = " ".join("?" if k == i else n for k, n in enumerate(names))
        near = [token(Note(scale[i].step + d, a)) for d, a in ((0, 0), (1, 0), (-1, 0))]
        prompt = tr("Quelle note manque dans la gamme de {note} majeur ?", note=names[0])
        ends = dict(low=names[i], high=names[i + 1])
        out.append(ask(rng, f"{prompt}\n{shown}", names[i], near,
                       tr("Du {low} au {high}, il y a un demi-ton.", **ends) if i in (2, 6)
                       else tr("Du {low} au {high}, il y a un ton.", **ends)))
    out.append(ask(rng, "Où se trouvent les demi-tons de la gamme majeure ?",
                   "Entre 3 et 4, et entre 7 et 8",
                   ["Entre 1 et 2, et entre 5 et 6", "Entre 2 et 3, et entre 6 et 7"],
                   "Dans la gamme de {C} : entre {E} et {F}, et entre {B} et {C}."))
    out.append(ask(rng, "Quelle gamme majeure se joue uniquement sur les touches blanches ?",
                   "{C} majeur", ["{G} majeur", "{F} majeur", "{A} majeur"],
                   "Les demi-tons {E}-{F} et {B}-{C} tombent juste aux bons endroits."))
    out.append(press("F#", "Il faut un ton entre la 6e et la 7e note : {E} puis {F#}.",
                     "Touchez la 7e note de la gamme de {G} majeur."))
    return out


def _count(fifths: int) -> str:
    return signs_text(fifths) if fifths else tr("Aucun signe")


def _major(note: str) -> str:
    return tr("{note} majeur", note=f"{{{note}}}")


def _minor(note: str) -> str:
    return tr("{note} mineur", note=f"{{{note}}}")


def _q_signature(rng):
    out = []
    keys = [f for f in range(-4, 5) if f]
    for fifths in rng.sample(keys, 3):
        why = ("Montez d'un demi-ton depuis le dernier dièse." if fifths > 0 else
               "Un seul bémol : c'est {F} majeur, à retenir." if fifths == -1 else
               "C'est le nom de l'avant-dernier bémol.")
        out.append(ask(rng, "Quelle tonalité majeure a cette armure ?",
                       _major(MAJOR_TONICS[fifths]),
                       [_major(MAJOR_TONICS[k]) for k in MAJOR_TONICS],
                       f"{_count(fifths)}. {tr(why)}", Staff((), TREBLE, (), fifths)))
    n = rng.choice([1, 2, 3])
    order = [token(Note(28 + s)) for s in SHARP_ORDER]
    out.append(ask(rng, trn("Avec {n} dièse à la clé, lequel est-ce ?",
                             "Avec {n} dièses à la clé, lesquels ?", n), " ".join(order[:n]),
                   [" ".join(order[1:n + 1]), " ".join(order[2:n + 2]),
                    " ".join([order[0], *order[2:n + 1]])],
                   "Les dièses arrivent toujours dans le même ordre, en commençant par {F}."))
    flats = [token(Note(28 + s)) for s in FLAT_ORDER]
    out.append(ask(rng, "Quel est toujours le premier bémol de l'armure ?", flats[0],
                   flats[1:5], "L'ordre des bémols est celui des dièses, à l'envers."))
    out.append(ask(rng, "Il y a un {F#} à l'armure. Quels {F} joue-t-on dièse ?",
                   "Tous, à toutes les octaves",
                   ["Seulement celui de la 5e ligne", "Seulement ceux de la 1re mesure"],
                   "L'armure vaut pour tout le morceau et pour toutes les octaves."))
    return out


def natural_minor(fifths: int) -> list[Note]:
    tonic = _note(MINOR_TONICS[fifths])
    alters = key_alters(fifths)
    return [Note(s, alters.get(s % 7, 0)) for s in range(tonic.step, tonic.step + 8)]


def _q_minor(rng):
    out = []
    for fifths in rng.sample([0, 1, -1, 2, -2], 3):
        out.append(ask(rng, tr("Quelle est la relative mineure de {note} majeur ?",
                               note=f"{{{MAJOR_TONICS[fifths]}}}"),
                       _minor(MINOR_TONICS[fifths]),
                       [_minor(MINOR_TONICS[k]) for k in MINOR_TONICS],
                       "Descendez de trois demi-tons depuis la tonique majeure."))
    major = tuple((n.midi,) for n in major_scale(0))
    # Même tonique : seule la couleur change.
    minor = tuple((n.midi,) for n in natural_minor(-3))
    for scale, right in ((major, "Majeure"), (minor, "Mineure")):
        out.append(ask(rng, "Écoutez cette gamme. Est-elle majeure ou mineure ?", right,
                       ["Majeure", "Mineure"],
                       "Tout se joue sur la 3e note : plus basse d'un demi-ton en mineur.",
                       sounds=scale))
    out.append(ask(rng, "Deux tonalités relatives ont en commun…", "leur armure",
                   ["leur première note", "leur tempo"],
                   "{C} majeur et {A} mineur : aucun signe à la clé pour les deux."))
    out.append(ask(rng, "En {A} mineur harmonique, quelle note est haussée d'un demi-ton ?",
                   "{G#}", ["{C#}", "{F#}", "{D#}"], "La 7e note, pour mieux mener au {A}."))
    return out


ACCIDENTALS = Lesson(
    "accidentals", "Dièses, bémols et demi-tons", "Le rôle des touches noires",
    (Part("Le demi-ton et le ton", (
        Text("Le demi-ton est la plus petite distance du piano : d'une touche à la touche "
             "voisine, noire ou blanche. Deux demi-tons font un ton."),
        Text("De {C} à {D}, il y a une touche noire entre les deux : c'est un ton."),
        Keys("C4", "C5", (("C4", None), ("D4", None))),
        Text("De {E} à {F} et de {B} à {C}, il n'y en a pas : ce sont des demi-tons."),
        Keys("C4", "C5", (("E4", None), ("F4", None), ("B4", None), ("C5", None))))),
     Part("Les altérations", (
         Signs((("\uE262", "Dièse", "Monte la note d'un demi-ton"),
                ("\uE260", "Bémol", "Descend la note d'un demi-ton"),
                ("\uE261", "Bécarre", "Annule un dièse ou un bémol"))),
         Text("Le signe se place devant la note :"),
         Staff(("F4", "F#4", "B4", "Bb4")),
         Text("Il vaut pour toutes les notes de même hauteur jusqu'à la fin de la mesure."),
         Tip("Dans les textes, l'appli écrit # pour le dièse et b pour le bémol : {F#}, {Bb}."))),
     Part("Une touche, deux noms", (
         Text("La touche noire entre {F} et {G} s'appelle {F#} ou {Gb}, selon le morceau. Le son "
              "est le même."),
         Keys("C4", "C5", (("F#4", None),)),
         Keys("C4", "C5", (("Gb4", None),))))),
    _q_accidentals,
    Practice("Lire 20 notes avec altérations", "exercise",
             dict(mode=COUNT, note_count=20, clefs=(TREBLE,), octaves=1, accidentals=0.35)))

MAJOR_SCALE = Lesson(
    "major", "La gamme majeure", "Une recette de tons et de demi-tons",
    (Part("La gamme de {C}", (
        Text("Une gamme est une suite de notes voisines, d'une note à son octave. Sur les touches "
             "blanches, de {C} à {C}, on joue la gamme de {C} majeur."),
        Staff(("C4", "D4", "E4", "F4", "G4", "A4", "B4", "C5")),
        Text("La première note, la tonique, donne son nom à la gamme."))),
     Part("La recette", (
         Text("Toutes les gammes majeures suivent les mêmes distances : ton, ton, demi-ton, ton, "
              "ton, ton, demi-ton. Les demi-tons sont entre les notes 3 et 4, et entre 7 et 8."),
         Keys("C4", "C5", tuple(zip("C4 D4 E4 F4 G4 A4 B4 C5".split(), "12345678"))))),
     Part("La même recette ailleurs", (
         Text("En partant de {G}, il faut un {F#} pour garder un ton entre les notes 6 et 7."),
         Keys("G4", "G5", tuple(zip("G4 A4 B4 C5 D5 E5 F#5 G5".split(), "12345678"))),
         Text("En partant de {F}, il faut un {Bb} pour garder un demi-ton entre les notes 3 et 4."),
         Keys("F4", "F5", tuple(zip("F4 G4 A4 Bb4 C5 D5 E5 F5".split(), "12345678")))))),
    _q_major,
    Practice("Jouer des gammes au piano", "scales"))

SIGNATURE = Lesson(
    "signature", "L'armure et la tonalité", "Les signes placés après la clé",
    (Part("L'armure", (
        Text("Plutôt que d'écrire un dièse devant chaque {F}, on le met une fois pour toutes "
             "après la clé : c'est l'armure. Elle vaut pour tout le morceau et pour toutes les "
             "octaves."),
        Staff(("G4", "A4", "B4", "C5", "D5", "E5", "F#5", "G5"), key=1),
        Text("Ici, le {F} est dièse sans que rien ne soit écrit devant lui."))),
     Part("L'ordre des signes", (
         Text("Les dièses arrivent toujours dans cet ordre : {F}, {C}, {G}, {D}, {A}, {E}, {B}."),
         Staff((), TREBLE, (), 4),
         Text("Les bémols, dans l'ordre inverse : {B}, {E}, {A}, {D}, {G}, {C}, {F}."),
         Staff((), TREBLE, (), -4))),
     Part("Trouver la tonalité majeure", (
         Text("Sans rien à la clé : {C} majeur."),
         Text("Avec des dièses : montez d'un demi-ton depuis le dernier. {F#} et {C#} à la clé : "
              "après {C#} vient {D}, donc {D} majeur."),
         Text("Avec des bémols : c'est l'avant-dernier. {Bb}, {Eb} et {Ab} à la clé : "
              "{Eb} majeur. Avec un seul bémol : {F} majeur."),
         Tip("La dernière note du morceau, à la main gauche, est très souvent la tonique : elle "
             "permet de vérifier.")))),
    _q_signature,
    Practice("Lire 20 notes avec 2 dièses à la clé", "exercise",
             dict(mode=COUNT, note_count=20, clefs=(TREBLE,), octaves=1, key=2)))

MINOR_SCALE = Lesson(
    "minor", "Le mode mineur", "Une autre couleur, et la tonalité relative",
    (Part("Majeur ou mineur ?", (
        Text("Une gamme mineure sonne souvent plus sombre ou plus mélancolique. La différence qui "
             "s'entend le plus est la 3e note, plus basse d'un demi-ton."),
        Text("{C} majeur :"),
        Keys("C4", "C5", tuple((n, None) for n in "C4 D4 E4 F4 G4 A4 B4 C5".split())),
        Text("{C} mineur :"),
        Keys("C4", "C5", tuple((n, None) for n in "C4 D4 Eb4 F4 G4 Ab4 Bb4 C5".split())))),
     Part("Les tonalités relatives", (
         Text("À chaque tonalité majeure correspond une mineure qui a la même armure. Sa tonique "
              "est trois demi-tons plus bas : {C} majeur et {A} mineur n'ont aucun signe."),
         Staff(("A4", "B4", "C5", "D5", "E5", "F5", "G5", "A5")),
         Tip("Pour choisir entre les deux, regardez la dernière note du morceau : {C} ou {A} ?"))),
     Part("La mineure harmonique", (
         Text("Très souvent, la 7e note est montée d'un demi-ton pour mieux conduire à la "
              "tonique. C'est la gamme mineure harmonique, celle que propose l'appli dans "
              "« Gammes et arpèges »."),
         Staff(("A4", "B4", "C5", "D5", "E5", "F5", "G#5", "A5"))))),
    _q_minor,
    Practice("Jouer des gammes au piano", "scales"))


# --------------------------------------------- chapitre 4 : intervalles et accords
def _q_intervals(rng):
    out = []
    for size in rng.sample(range(2, 9), 4):
        low = Note(28 + rng.randrange(0, 5))
        high = Note(low.step + size - 1)
        out.append(ask(rng, "Quel est cet intervalle ?", upper_first(INTERVAL_NAMES[size]),
                       [upper_first(INTERVAL_NAMES[s]) for s in range(max(2, size - 2), size + 3)
                        if s in INTERVAL_NAMES],
                       tr("De {low} à {high}, on compte {n} notes, départ compris.",
                          low=token(low), high=token(high), n=size),
                       Staff((f"{LETTERS[low.letter]}{low.octave} {LETTERS[high.letter]}{high.octave}",),
                             TREBLE, ("",))))
    name = rng.choice(["C", "D", "F", "G"])
    fifth = Note(_note(name).step + 4)
    out.append(ask(rng, tr("Quelle note est une quinte au-dessus de {note} ?", note=f"{{{name}}}"), token(fifth),
                   ALL_NAMES, "Comptez cinq notes, celle de départ comprise."))
    for sounds, right in ((((60,), (62,)), "Une seconde"), (((60,), (72,)), "Une octave")):
        out.append(ask(rng, "Écoutez. Quel est cet intervalle ?", right,
                       ["Une seconde", "Une octave"],
                       "La seconde est faite de deux notes voisines. À l'octave, on croit "
                       "entendre deux fois la même note.", sounds=sounds))
    return out


MAJOR_TRIADS = ("C", "F", "G")


def _triad(root: str) -> str:
    step = _note(root).step
    return " ".join(f"{LETTERS[s % 7]}{s // 7}" for s in (step, step + 2, step + 4))


def _names(text: str) -> str:
    return " ".join(token(Note.parse(n)) for n in text.split())


def _q_triads(rng):
    out = []
    for root in rng.sample("CDEFGA", 2):
        why = (tr("Les notes sont empilées de ligne en ligne : la plus basse donne son nom.") + " "
               + (tr("C'est un accord de {note} majeur.", note=f"{{{root}}}") if root in MAJOR_TRIADS
                  else tr("C'est un accord de {note} mineur.", note=f"{{{root}}}")))
        out.append(ask(rng, "Quelle est la fondamentale de cet accord ?", f"{{{root}}}", ALL_NAMES,
                       why, Staff((_triad(root),), TREBLE, ("",))))
    root = rng.choice(MAJOR_TRIADS)
    out.append(ask(rng, tr("Quelles notes forment l'accord de {note} majeur ?", note=f"{{{root}}}"),
                   _names(_triad(root)), [_names(_triad(r)) for r in "CDEFGA"],
                   "Une note sur deux à partir de la fondamentale."))
    for sounds, right in ((((60, 64, 67),), "Majeur"), (((60, 63, 67),), "Mineur"),
                          (((57, 60, 64),), "Mineur"), (((65, 69, 72),), "Majeur")):
        out.append(ask(rng, "Écoutez cet accord. Est-il majeur ou mineur ?", right,
                       ["Majeur", "Mineur"], "La note du milieu fait la différence : plus basse "
                       "d'un demi-ton, l'accord devient mineur.", sounds=sounds))
    out.append(ask(rng, "Combien de demi-tons entre la fondamentale et la tierce d'un accord majeur ?",
                   "4", ["2", "3", "5"], "4 demi-tons en majeur, 3 en mineur."))
    out.append(press("E", "{C}, {E}, {G} : la note du milieu est {E}.",
                     "Touchez la note du milieu de l'accord de {C} majeur."))
    return out


def _q_harmony(rng):
    inversions = [("E4 G4 C5", "C"), ("G4 C5 E5", "C"), ("A4 C5 F5", "F"), ("C4 F4 A4", "F"),
                  ("D4 G4 B4", "G"), ("B3 D4 G4", "G")]
    out = [ask(rng, "Quel est cet accord renversé ?", _major(root),
               ["{C} majeur", "{F} majeur", "{G} majeur"],
               tr("Les notes sont {names} : remises une sur deux, elles partent de {note}.",
                  names=_names(text), note=f"{{{root}}}"),
               Staff((text,), TREBLE, ("",)))
           for text, root in rng.sample(inversions, 3)]
    out += [ask(rng, "Quels sont les trois accords principaux de {C} majeur ?",
                "{C}, {F} et {G}", ["{C}, {D} et {E}", "{C}, {E} et {B}", "{C}, {A} et {B}"],
                "Ceux des degrés I, IV et V."),
            ask(rng, "Quels sont les trois accords principaux de {G} majeur ?",
                "{G}, {C} et {D}", ["{G}, {A} et {B}", "{G}, {F} et {E}", "{G}, {B} et {F}"],
                "Comptez 1, 4 et 5 à partir de {G}."),
            ask(rng, "Renverser un accord, c'est…",
                "mettre une autre de ses notes à la basse",
                ["changer une de ses notes", "jouer ses notes l'une après l'autre"],
                "Les notes restent les mêmes. Jouées l'une après l'autre, c'est un arpège."),
            ask(rng, "Écoutez les deux accords. La fin semble…", "terminée",
                ["en suspens"], "V puis I : on revient à la maison.",
                sounds=((55, 59, 62), (55, 60, 64))),
            ask(rng, "Écoutez les deux accords. La fin semble…", "en suspens",
                ["terminée"], "I puis V : l'oreille attend la suite.",
                sounds=((55, 60, 64), (55, 59, 62)))]
    return out


INTERVAL = Lesson(
    "intervals", "Les intervalles", "Mesurer la distance entre deux notes",
    (Part("Compter les notes", (
        Text("Un intervalle se nomme en comptant les notes, celles de départ et d'arrivée "
             "comprises. De {C} à {E} : {C}, {D}, {E}, trois notes, une tierce."),
        Staff(("C4 D4", "C4 E4", "C4 F4", "C4 G4", "C4 A4", "C4 B4", "C4 C5"),
              labels=("2de", "3ce", "4te", "5te", "6te", "7e", "8ve")),
        Text("Seconde, tierce, quarte, quinte, sixte, septième, octave."))),
     Part("Les reconnaître d'un coup d'œil", (
         Text("Tierce, quinte et septième : les deux notes sont toutes les deux sur des lignes, ou "
              "toutes les deux dans des interlignes."),
         Staff(("E4 G4", "E4 B4", "E4 D5"), labels=("3ce", "5te", "7e")),
         Text("Seconde, quarte, sixte et octave : l'une est sur une ligne, l'autre dans un "
              "interligne."),
         Staff(("E4 F4", "E4 A4", "E4 C5", "E4 E5"), labels=("2de", "4te", "6te", "8ve")),
         Tip("Lire par intervalles va bien plus vite que nommer chaque note : la main suit la "
             "forme de la mélodie.")))),
    _q_intervals,
    Practice("Nommer 20 intervalles", "exercise",
             dict(mode=COUNT, note_count=20, clefs=(TREBLE,), octaves=1, content=INTERVALS)))

TRIADS = Lesson(
    "triads", "Les accords de trois notes", "Majeurs et mineurs",
    (Part("Empiler des tierces", (
        Text("Un accord, ce sont plusieurs notes jouées ensemble. Le plus simple en a trois, prises "
             "une sur deux : {C}, {E}, {G}. La plus basse, la fondamentale, lui donne son nom."),
        Staff(("C4 E4 G4", "F4 A4 C5", "G4 B4 D5"), labels=("{C}", "{F}", "{G}")),
        Text("Sur la portée, les trois notes se touchent : trois lignes de suite ou trois "
             "interlignes de suite."))),
     Part("Majeur et mineur", (
         Text("Dans un accord majeur, il y a 4 demi-tons entre la fondamentale et la note du "
              "milieu. Voici {C} majeur :"),
         Keys("C4", "C5", (("C4", None), ("E4", None), ("G4", None)), chord=True),
         Text("Dans un accord mineur, il n'y en a que 3. Voici {C} mineur :"),
         Keys("C4", "C5", (("C4", None), ("Eb4", None), ("G4", None)), chord=True))),
     Part("Écrits en lettres", (
         Text("Les recueils de chansons notent les accords en lettres : C pour do, D ré, E mi, "
              "F fa, G sol, A la, B si. Un petit m veut dire mineur : Am est l'accord de "
              "la mineur."),
         Staff(("A4 C5 E5", "D4 F4 A4", "E4 G4 B4"), labels=("Am", "Dm", "Em")),
         Tip("Au piano, l'accord de trois notes se joue souvent avec les doigts 1, 3 et 5.")))),
    _q_triads,
    Practice("Lire 10 accords", "exercise",
             dict(mode=COUNT, note_count=10, page_size=5, clefs=(TREBLE,), octaves=1, content=CHORDS)))

HARMONY = Lesson(
    "harmony", "Renversements et enchaînements", "Accompagner une mélodie",
    (Part("Renverser un accord", (
        Text("On peut mettre une autre note que la fondamentale en bas : l'accord est renversé. "
             "Ses notes, et donc son nom, ne changent pas."),
        Staff(("C4 E4 G4", "E4 G4 C5", "G4 C5 E5"), labels=("normal", "1er renv.", "2e renv.")),
        Text("Les renversements évitent les grands sauts : la main reste presque sur place."))),
     Part("Les trois accords principaux", (
         Text("On construit un accord sur chaque note de la gamme et on les numérote en chiffres "
              "romains. Les accords I, IV et V suffisent pour accompagner beaucoup de chansons. "
              "En {C} majeur :"),
         Staff(("C4 E4 G4", "F4 A4 C5", "G4 B4 D5"), labels=("I", "IV", "V")))),
     Part("La tension et le repos", (
         Text("L'accord V crée une attente, l'accord I la résout. Écoutez I, IV, V, I, avec des "
              "renversements :"),
         Staff(("C4 E4 G4", "C4 F4 A4", "B3 D4 G4", "C4 E4 G4"), labels=("I", "IV", "V", "I")),
         Tip("Jouées l'une après l'autre au lieu d'être ensemble, les notes d'un accord forment un "
             "arpège.")))),
    _q_harmony,
    Practice("Jouer des arpèges au piano", "scales"))


# -------------------------------------------------- chapitre 5 : lire une partition
LOUDNESS = {"pianissimo": "très doux", "piano": "doux", "mezzo piano": "assez doux",
            "mezzo forte": "assez fort", "forte": "fort", "fortissimo": "très fort"}
DYNAMICS = tuple((char, short, f"{name} : {LOUDNESS[name]}") for char, short, name in (
    ("\uE52B", "pp", "pianissimo"), ("\uE520", "p", "piano"), ("\uE52C", "mp", "mezzo piano"),
    ("\uE52D", "mf", "mezzo forte"), ("\uE522", "f", "forte"), ("\uE52F", "ff", "fortissimo")))
STACCATO, TENUTO, ACCENT, FERMATA = "\uE4A2", "\uE4A4", "\uE4A0", "\uE4C0"
REPEAT_LEFT, REPEAT_RIGHT, PEDAL, PEDAL_UP = "\uE040", "\uE041", "\uE650", "\uE655"


def _q_expression(rng):
    means = [upper_first(tr(m)) for m in LOUDNESS.values()]
    out = [ask(rng, "Que veut dire cette nuance ?", upper_first(tr(LOUDNESS[name])), means,
               tr("C'est l'abréviation de {name}.", name=name), Signs(((char, "", ""),)))
           for char, name in rng.sample(tuple(zip((d[0] for d in DYNAMICS), LOUDNESS)), 3)]
    out += [ask(rng, "Un point placé au-dessus ou au-dessous d'une note demande de la jouer…",
                "courte et détachée", ["plus longue", "plus fort", "deux fois"],
                "C'est le staccato. À droite de la note, le point l'allonge."),
            ask(rng, "Crescendo veut dire…", "de plus en plus fort",
                ["de plus en plus doux", "de plus en plus vite", "de plus en plus lent"],
                "Le contraire est decrescendo, ou diminuendo."),
            ask(rng, "Ce signe au-dessus d'une note demande de…", "tenir la note plus longtemps",
                ["la jouer très courte", "la jouer plus fort", "relever la pédale"],
                "C'est le point d'orgue.", Signs(((FERMATA, "", ""),))),
            ask(rng, "Jouer legato, c'est…", "enchaîner les notes sans coupure",
                ["détacher les notes", "jouer très doucement"],
                "Une courbe au-dessus des notes l'indique souvent.")]
    return out


def _q_reading(rng):
    return [
        ask(rng, "Quel doigt porte le numéro 1 ?", "Le pouce", ["L'index", "Le petit doigt"],
            "Le pouce est le 1 aux deux mains, le petit doigt est le 5."),
        ask(rng, "Le numéro 3 est écrit au-dessus d'une note. On la joue avec…", "le majeur",
            ["l'index", "l'annulaire", "le pouce"], "1 pouce, 2 index, 3 majeur, 4 annulaire, "
            "5 petit doigt."),
        ask(rng, "Que demande ce signe ?", "De rejouer le passage",
            ["De s'arrêter", "De jouer plus fort", "De ralentir"],
            "C'est la fin d'une reprise : on repart de la barre de reprise précédente, ou du "
            "début.", Signs(((REPEAT_RIGHT, "", ""),))),
        ask(rng, "Lequel de ces tempos est le plus rapide ?", "Presto",
            ["Andante", "Moderato", "Lento"], "Presto veut dire très vite."),
        ask(rng, "Lequel de ces tempos est le plus lent ?", "Lento",
            ["Andante", "Allegro", "Presto"], "Lento veut dire lentement."),
        ask(rng, "Da Capo (D.C.) veut dire…", "reprendre au début",
            ["finir en douceur", "changer de main"], "« Da capo » : depuis la tête, en italien."),
        ask(rng, "Avant de jouer un morceau, que regarde-t-on en premier ?",
            "Les clés, l'armure et le chiffrage", ["La dernière note", "Les doigtés"],
            "Ils disent quelles notes lire et comment compter."),
        ask(rng, "Ritardando (rit.) demande de…", "ralentir",
            ["accélérer", "jouer plus fort"], "Accelerando demande au contraire d'accélérer."),
    ]


EXPRESSION = Lesson(
    "expression", "Nuances et articulations", "Jouer fort, doux, lié ou détaché",
    (Part("Les nuances", (
        Text("Les nuances indiquent la force du son. Elles s'écrivent entre les deux portées, en "
             "abrégé de l'italien."),
        Signs(DYNAMICS),
        Text("Deux traits qui s'écartent, ou « cresc. » : de plus en plus fort. Deux traits qui se "
             "resserrent, ou « dim. » : de plus en plus doux."))),
     Part("Les articulations", (
         Signs(((STACCATO, "Staccato", "Un point dessus ou dessous : note courte, détachée"),
                (TENUTO, "Tenuto", "Note bien tenue, jusqu'au bout"),
                (ACCENT, "Accent", "Note plus appuyée que les autres"),
                (FERMATA, "Point d'orgue", "Note ou silence prolongé, à votre goût"))),
         Text("Une courbe au-dessus de plusieurs notes demande de jouer legato : chaque touche se "
              "relève au moment où la suivante s'enfonce."),
         Tip("Ne confondez pas : un point à côté de la note l'allonge, un point au-dessus ou "
             "au-dessous la raccourcit."))),
     Part("La pédale", (
         Signs(((PEDAL, "Ped.", "Enfoncer la pédale de droite : les sons se prolongent"),
                (PEDAL_UP, "Étoile", "Relever la pédale"))),))),
    _q_expression,
    Practice("Suivre une partition en l'écoutant", "library"))

READING = Lesson(
    "reading", "Aborder une partition", "Doigtés, tempo, reprises, et par où commencer",
    (Part("Les doigtés", (
        Text("Les petits chiffres près des notes indiquent les doigts. Le pouce est le 1 et le "
             "petit doigt le 5, aux deux mains."),
        Keys("C4", "G4", tuple(zip("C4 D4 E4 F4 G4".split(), "12345"))),
        Text("Main droite, les cinq doigts posés du {C} au {G}."))),
     Part("Le tempo", (
         Text("La vitesse est indiquée en haut de la partition, par un nombre de battements par "
              "minute ou un mot italien. Du plus lent au plus rapide : Lento, Andante, Moderato, "
              "Allegro, Presto."),
         Text("« rit. » demande de ralentir, « a tempo » de reprendre la vitesse de départ."))),
     Part("Les reprises", (
         Signs(((REPEAT_LEFT, "Début de reprise", "C'est d'ici que l'on repart"),
                (REPEAT_RIGHT, "Fin de reprise", "Rejouer depuis le début de reprise, ou depuis "
                                                 "le début du morceau"))),
         Text("Les crochets 1 et 2 marquent deux fins différentes : la première fois on joue la "
              "case 1, la seconde fois on la saute pour jouer la case 2. D.C. (da capo) demande de "
              "reprendre au début."))),
     Part("Par où commencer", (
         Text("1. Regardez les clés, l'armure et le chiffrage."),
         Text("2. Repérez la note de départ de chaque main."),
         Text("3. Frappez le rythme en comptant, sans jouer."),
         Text("4. Jouez quelques mesures, une main à la fois, très lentement."),
         Text("5. Réunissez les deux mains, puis accélérez peu à peu.")))),
    _q_reading,
    Practice("Apprendre un morceau passage par passage", "library"))


CHAPTERS = (
    Chapter("Le clavier et la portée", (KEYBOARD, TREBLE_CLEF, BASS_CLEF, LEDGER)),
    Chapter("Le rythme", (PULSE, VALUES, REST, DOTS, METERS)),
    Chapter("Dièses, bémols et tonalités", (ACCIDENTALS, MAJOR_SCALE, SIGNATURE, MINOR_SCALE)),
    Chapter("Intervalles et accords", (INTERVAL, TRIADS, HARMONY)),
    Chapter("Lire une partition", (EXPRESSION, READING)),
)
LESSONS = tuple(lesson for chapter in CHAPTERS for lesson in chapter.lessons)
BY_ID = {lesson.id: lesson for lesson in LESSONS}


# -------------------------------------------------------------------- suivi
class Progress:
    """Meilleur résultat de chaque leçon, enregistré dans les réglages."""

    def __init__(self, storage):
        self.storage = storage

    def best(self) -> dict[str, int]:
        return self.storage.get(PROGRESS_KEY, {})

    def done(self, lesson_id: str) -> bool:
        return self.best().get(lesson_id, 0) >= PASS_MARK

    def acquired(self) -> set[str]:
        best = self.best()
        return {lesson.id for lesson in LESSONS if best.get(lesson.id, 0) >= PASS_MARK}

    def done_count(self) -> int:
        return len(self.acquired())

    def record(self, lesson_id: str, correct: int):
        best = self.best()
        if correct > best.get(lesson_id, -1):
            best[lesson_id] = correct
            self.storage.set(PROGRESS_KEY, best)

    def next_lesson(self) -> Optional[Lesson]:
        """Première leçon pas encore acquise, dans l'ordre du cours."""
        return next((lesson for lesson in LESSONS if not self.done(lesson.id)), None)


def after(lesson: Lesson) -> Optional[Lesson]:
    i = LESSONS.index(lesson) + 1
    return LESSONS[i] if i < len(LESSONS) else None
