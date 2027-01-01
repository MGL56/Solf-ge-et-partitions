"""Convertit une partition de piano LilyPond (.ly) en MusicXML, en Python pur.

Prend en charge ce qu'emploient les pièces de la bibliothèque (voir
``build_catalogue.py``), pas tout LilyPond : notes relatives ou absolues, accords, voix,
changements de portée, triolets, agréments, liaisons, reprises et cases, changements de
clé, d'armure et de mesure. Nuances, doigtés et indications de texte sont laissés de côté.

La conversion se contrôle elle-même : chaque barre de mesure ``|`` et chaque
``\\barNumberCheck`` écrits dans la source doivent tomber sur un début de mesure, et les
deux portées doivent finir ensemble. Les écarts sont dans ``Converter.problems``.

    python3 tools/ly2xml.py entree.ly sortie.mxl
"""
from __future__ import annotations

import copy
import io
import os
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field
from fractions import Fraction as F

STEPS = "cdefgab"
SEMITONES = (0, 2, 4, 5, 7, 9, 11)
FIFTHS = {"c": 0, "d": 2, "e": 4, "f": -1, "g": 1, "a": 3, "b": 5}
SUFFIXES = {
    "nederlands": {"": 0, "is": 1, "isis": 2, "es": -1, "eses": -2, "s": -1, "ses": -2},
    "english": {"": 0, "s": 1, "ss": 2, "x": 2, "f": -1, "ff": -2, "sharp": 1, "flat": -1},
}
SUFFIXES["latin"] = {"": 0, "d": 1, "s": 1, "dd": 2, "ss": 2, "x": 2, "b": -1, "bb": -2}
LATIN = re.compile("(do|re|mi|fa|sol|la|si)([a-z]*)")  # langues « italiano » et « catalan »
CLEFS = {"treble": ("G", 2), "violin": ("G", 2), "G": ("G", 2), "bass": ("F", 4), "F": ("F", 4)}
TYPES = {F(2): "breve", F(1): "whole", F(1, 2): "half", F(1, 4): "quarter", F(1, 8): "eighth",
         F(1, 16): "16th", F(1, 32): "32nd", F(1, 64): "64th", F(1, 128): "128th"}
LEVELS = {"eighth": 1, "16th": 2, "32nd": 3, "64th": 4, "128th": 5}
MUSIC = {"set", "unset", "override", "revert", "new", "context", "clef", "key", "time", "once"}
GRACES = {"grace", "acciaccatura", "appoggiatura", "slashedGrace"}
# Commandes sans effet sur les notes, et sans argument.
IGNORED = set("""
 stemNeutral slurUp slurDown slurNeutral tieUp tieDown tieNeutral phrasingSlurUp
 phrasingSlurDown phrasingSlurNeutral dynamicUp dynamicDown dynamicNeutral tupletUp tupletDown
 tupletNeutral break noBreak pageBreak noPageBreak newSpacingSection once arpeggio
 arpeggioBracket arpeggioNormal sustainOn sustainOff sustainUp sustainDown fermata trill turn
 prall mordent staccato staccatissimo tenuto accent marcato espressivo cresc dim decresc
 startTextSpan stopTextSpan startTrillSpan stopTrillSpan repeatTie laissezVibrer
 mergeDifferentlyDottedOn mergeDifferentlyDottedOff mergeDifferentlyHeadedOn
 mergeDifferentlyHeadedOff p pp ppp pppp mp mf f ff fff fz sf sff sfz sfp fp rf rfz
 showStaffSwitch hideStaffSwitch autoBeamOn autoBeamOff crossStaff unfoldRepeats
 crescHairpin crescTextCresc dimHairpin dimTextDim
 noBeam prallprall downmordent upmordent downprall upprall lineprall prallmordent pralldown
 prallup reverseturn setTextCresc setTextDecresc setTextDecr setTextDim setHairpinCresc
 setHairpinDim setHairpinDecresc endcresc enddim enddecresc cr decr dimTextDecresc fine tiny small
 teeny large huge normalsize unaCorda treCorde sostenutoOn sostenutoOff textSpannerUp
 textSpannerDown textSpannerNeutral numericTimeSignature defaultTimeSignature
 compressFullBarRests expandFullBarRests phrasingSlurDashed slurDashed slurSolid slurDotted
 tieDashed tieSolid tieDotted arpeggioArrowUp arpeggioArrowDown dotsUp dotsDown dotsNeutral
 textLengthOn textLengthOff shiftOn shiftOff shiftOnn shiftOnnn harmonic flageolet
""".split())


class LyError(ValueError):
    pass


# ------------------------------------------------------------------ lecture
class Parser:
    def __init__(self, path: str):
        self.dir = os.path.dirname(path)
        self.vars: dict = {}
        self.scores: list = []
        self.language = "nederlands"
        self.version = (2, 18)
        self.duration = (F(1, 4), 0, F(1))
        self.last_chord = None
        self.unknown: set = set()
        self.file(path)

    # -- texte
    def file(self, path: str):
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
        text = text.replace("\ufeff", "")
        text = re.sub(r"%\{.*?%\}", " ", text, flags=re.S)
        lines = []
        for line in text.splitlines():  # « % » dans une chaîne n'est pas un commentaire
            m = re.match(r'((?:[^"%]|"(?:\\.|[^"\\])*")*)%', line)
            lines.append(m[1] if m else line)
        saved = getattr(self, "s", ""), getattr(self, "i", 0)
        self.s, self.i = "\n".join(lines), 0
        self.top()
        self.s, self.i = saved

    def ws(self):
        while self.i < len(self.s) and self.s[self.i].isspace():
            self.i += 1

    def look(self, pattern: str):
        self.ws()
        return re.compile(pattern).match(self.s, self.i)

    def eat(self, pattern: str):
        m = self.look(pattern)
        if m:
            self.i = m.end()
        return m

    def need(self, pattern: str):
        m = self.eat(pattern)
        if not m:
            line = self.s.count("\n", 0, self.i) + 1
            raise LyError(f"ligne {line} : {pattern} attendu, lu {self.s[self.i:self.i + 40]!r}")
        return m

    def balanced(self, open_: str, close: str):
        self.need(re.escape(open_))
        depth = 1
        while depth:
            m = re.compile(r'"(?:\\.|[^"\\])*"|[^"]', re.S).match(self.s, self.i)
            if not m:
                raise LyError("bloc non fermé")
            self.i = m.end()
            depth += {open_: 1, close: -1}.get(m[0], 0)

    def scheme(self):
        self.need(r"[#$]")
        self.eat(r"['`]")
        if self.look(r"\("):
            self.balanced("(", ")")
        elif self.eat(r"\{"):
            self.i = self.s.index("#}", self.i) + 2
        else:
            self.need(r'"(?:\\.|[^"\\])*"|#?[^\s(){}]+')

    def markup(self):
        while True:
            if self.look(r"#"):
                self.scheme()
            elif self.eat(r"\\override\s*(?=#'\()"):  # réglage d'un texte, pas de la musique
                pass
            elif (m := self.look(r"\\([a-zA-Z-]+)")) and m[1] not in MUSIC:
                self.i = m.end()
                if m[1] in self.vars:  # un texte déjà défini : il est complet
                    return
            else:
                break
        if self.look(r"\{"):
            self.balanced("{", "}")
        elif self.look(r'["\w]'):
            self.need(r'"(?:\\.|[^"\\])*"|[^\s{}"]+')

    def value(self):
        """Valeur d'un réglage, ignorée."""
        if self.look(r"#"):
            self.scheme()
        elif self.eat(r"\\markup\b"):
            self.markup()
        else:
            self.need(r'"(?:\\.|[^"\\])*"|\\[a-zA-Z]+|-?[\d.]+(\s*\\(cm|mm|in|pt)\b)?|[\w-]+')

    # -- fichier
    def top(self):
        while True:
            self.ws()
            if self.i >= len(self.s):
                return
            if self.eat(r"\\version"):
                self.version = tuple(map(int, self.need(r'"(\d+)\.(\d+)[^"]*"').groups()))
            elif self.eat(r"\\encoding"):
                self.need(r'"[^"]*"')
            elif self.eat(r"\\language"):
                self.set_language(self.need(r'"([^"]*)"')[1])
            elif self.eat(r"\\include"):
                name = self.need(r'"([^"]*)"')[1]
                if os.path.exists(os.path.join(self.dir, name)):
                    self.file(os.path.join(self.dir, name))
                else:
                    self.set_language(name.split(".")[0])
            elif self.eat(r"\\(header|paper|layout|midi)\b"):
                self.balanced("{", "}")
            elif self.eat(r"\\score\b"):
                self.score()
            elif self.eat(r"\\book(part)?\b"):
                self.need(r"\{")
            elif self.eat(r"\}"):
                pass
            elif self.look(r"[#$]"):
                self.scheme()
            elif self.look(r"\\parallelMusic\b"):
                self.need(r"\\parallelMusic")
                self.parallel()
            elif m := self.eat(r'"?([a-zA-Z][a-zA-Z_-]*)"?\s*='):
                self.assign(m[1])
            elif self.look(r"[\\{<]"):
                self.scores.append(self.music())
            else:
                self.need(r"une définition")

    def set_language(self, name: str):
        if name not in ("english", "nederlands", "deutsch", "italiano", "catalan"):
            raise LyError(f"langue ou fichier inconnu : {name}")
        self.language = name

    def assign(self, name: str):
        if self.eat(r"\\markup\b"):
            self.markup()
            self.vars[name] = {"t": "nop"}
        elif self.look(r'[#"\d-]'):
            self.value()
            self.vars[name] = {"t": "nop"}
        else:
            self.vars[name] = self.music()

    def score(self):
        self.need(r"\{")
        music, layout, blocks = None, False, False
        while not self.eat(r"\}"):
            if m := self.eat(r"\\(header|paper|layout|midi)\b"):
                layout |= m[1] == "layout"
                blocks = True
                self.balanced("{", "}")
            else:
                music = self.music()
        if music and (layout or not blocks):  # une version « midi » seule fait doublon
            self.scores.append(music)

    def parallel(self):
        names = self.need(r"#'\(([^)]*)\)")[1].split()
        body = self.music()
        bars, bar = [], []
        for item in body["m"]:
            bar.append(item)
            if item["t"] == "bar":
                bars.append(bar)
                bar = []
        if any(_has_notes(i) or i["t"] == "rest" for i in bar):
            bars.append(bar)
        if len(bars) % len(names):
            raise LyError("parallelMusic : nombre de mesures inégal")
        for k, name in enumerate(names):
            items = [i for b in bars[k::len(names)] for i in b]
            self.vars[name] = {"t": "seq", "m": items}

    # -- musique
    def pitch_word(self, word: str):
        """(degré, altération) d'un nom de note, ou None."""
        if self.language in ("italiano", "catalan"):
            m = LATIN.fullmatch(word)
            if not m or m[2] not in SUFFIXES["latin"]:
                return None
            return ("do", "re", "mi", "fa", "sol", "la", "si").index(m[1]), SUFFIXES["latin"][m[2]]
        if not word or word[0] not in "abcdefgh":
            return None
        letter, suffix = word[0], word[1:]
        if self.language == "english":
            table = SUFFIXES["english"]
        else:
            table = SUFFIXES["nederlands"]
            if self.language == "deutsch":
                if word == "b":
                    return 6, -1
                if letter == "h":
                    letter = "b"
            if suffix in ("s", "ses") and letter not in "ae":
                return None
        if letter == "h" or suffix not in table:
            return None
        return STEPS.index(letter), table[suffix]

    def pitch(self):
        m = self.look(r"([a-z]+)([',]*)[!?]*(=[',]*)?[!?]*")
        if not m:
            return None
        found = self.pitch_word(m[1])
        if found is None:
            return None
        self.i = m.end()
        return [found[0], found[1], m[2].count("'") - m[2].count(",")]

    def read_duration(self):
        m = self.eat(r"(\d+|\\breve)\s*(\.*)")
        if m:
            base = F(2) if m[1] == "\\breve" else F(1, int(m[1]))
            self.duration = (base, len(m[2]), F(1))
        first = True
        while mul := self.eat(r"\*\s*(\d+)(?:/(\d+))?"):
            ratio = F(int(mul[1]), int(mul[2] or 1))
            base, dots, old = self.duration
            self.duration = (base, dots, ratio if first and m else old * ratio)
            first = False
        self.eat(r":\d+")  # trémolo sur la hampe : la note est tenue
        return self.duration

    def post(self, node: dict):
        """Ce qui suit une note : liaisons, ligatures, articulations."""
        while True:
            if self.eat(r"[-^_](?=\s*(\\[()<>!]|[()\[\]~]))"):
                continue
            if self.eat(r"[-^_]"):
                if self.eat(r"[-.>^_+|!]|\d|\"(?:\\.|[^\"\\])*\""):
                    continue
                if self.eat(r"\\(markup|finger)\b"):
                    self.markup()
                    continue
                if self.eat(r"\\tweak\b"):
                    self.need(r"[\w.-]+|#'[\w-]+")
                    self.value()
                    continue
                if self.look(r"\{"):  # ancienne écriture d'un texte
                    self.balanced("{", "}")
                    continue
                self.need(r"\\([a-zA-Z]+|[<>!])")
            elif self.eat(r"\\rest\b"):
                node["rest"] = True
            elif self.eat(r"~"):
                node["tie"] = True
            elif m := self.eat(r"\\?[()]|[\[\]]"):
                node["post"].append(m[0])
            elif self.eat(r"\\[<>!]"):
                pass
            elif self.eat(r"\\finger\b"):
                self.value()
            elif (m := self.look(r"\\([a-zA-Z]+)")) and self.is_mark(m[1]):
                self.i = m.end()
            else:
                return node

    def is_mark(self, name: str) -> bool:
        """Commande sans argument qui n'a pas d'effet ici (nuance, ornement...)."""
        return self.vars[name]["t"] == "nop" if name in self.vars else name in IGNORED

    def music(self) -> dict:
        if self.eat(r"\{"):
            items = []
            while not self.eat(r"\}"):
                items.append(self.music())
            return {"t": "seq", "m": items}
        if self.eat(r"<<"):
            items, voices = [], False
            group = []
            while not self.eat(r">>"):
                if self.eat(r"\\\\"):
                    voices = True
                    items.append({"t": "seq", "m": group} if len(group) != 1 else group[0])
                    group = []
                else:
                    group.append(self.music())
            if voices:
                items.append({"t": "seq", "m": group} if len(group) != 1 else group[0])
            else:
                items = group
            return {"t": "sim", "m": items, "voices": voices}
        if self.eat(r"<"):
            pitches, ties = [], []
            while not self.eat(r">"):
                if p := self.pitch():
                    pitches.append(p)
                elif self.eat(r"~"):
                    ties.append(len(pitches) - 1)
                elif self.eat(r"[-^_]"):
                    if self.look("#"):
                        self.scheme()
                    elif self.look(r"\{"):  # ancienne écriture d'un texte
                        self.balanced("{", "}")
                    elif self.eat(r"\\markup\b"):
                        self.markup()
                    elif self.eat(r"~"):
                        ties.append(len(pitches) - 1)
                    else:
                        self.need(r"\d|\\[a-zA-Z]+|[.>^_-]")
                elif self.eat(r"\\[<>!]"):
                    pass
                elif self.eat(r"\\finger\b"):
                    self.value()
                elif self.eat(r"\\tweak\b"):
                    self.need(r"[\w.-]+|#'[\w-]+")
                    self.value()
                else:
                    self.need(r"\\[a-zA-Z]+")
            node = {"t": "note", "p": pitches, "d": self.read_duration(), "post": [],
                    "ties": ties}
            self.last_chord = node
            return self.post(node)
        if self.eat(r"\|"):
            return {"t": "bar"}
        if m := self.eat(r"\\([a-zA-Z]+)"):
            return self.command(m[1])
        if self.look(r"[#$]"):
            self.scheme()
            return {"t": "nop"}
        if self.eat(r"\\[<>!]|\\[()]|[()\[\]~]|[-^_]([.>^_+-]|\d)"):
            raise LyError("signe sans note devant : " + self.s[self.i - 20:self.i + 10])
        if self.eat(r"q(?![a-z])"):
            if not self.last_chord:
                raise LyError("q sans accord")
            node = {"t": "note", "q": self.last_chord, "d": self.read_duration(), "post": []}
            return self.post(node)
        if p := self.pitch():
            node = {"t": "note", "p": [p], "d": self.read_duration(), "post": []}
            return self.post(node)
        if m := self.eat(r"([rRs])(?![a-z])"):
            node = {"t": "rest", "k": m[1], "d": self.read_duration(), "post": []}
            return self.post(node)
        self.need(r"de la musique")

    def command(self, name: str) -> dict:
        nop = {"t": "nop"}
        if name in self.vars:
            node = copy.deepcopy(self.vars[name])
            return self.post(node) if node["t"] == "note" else node
        if name == "relative":
            start = self.pitch()
            if start is None and self.version < (2, 18):  # autrefois, partait du do central
                start = [0, 0, 1]
            return {"t": "rel", "start": start, "m": self.music()}
        if name == "transpose":
            a, b = self.pitch(), self.pitch()
            return {"t": "transpose", "a": a, "b": b, "m": self.music()}
        if name in ("new", "context"):
            kind = self.need(r"[A-Za-z]+")[0]
            label = self.eat(r'=\s*(?:"([^"]*)"|([\w-]+))')
            if self.eat(r"\\with\b"):
                self.balanced("{", "}")
            return {"t": "ctx", "kind": kind, "new": name == "new",
                    "name": (label[1] or label[2]) if label else None, "m": self.music()}
        if name == "change":
            label = self.need(r'Staff\s*=\s*(?:"([^"]*)"|([\w-]+))')
            return {"t": "change", "to": label[1] or label[2]}
        if name == "repeat":
            kind = self.need(r'"?([a-z]+)"?')[1]
            times = int(self.need(r"\d+")[0])
            node = {"t": "repeat", "kind": kind, "n": times, "m": self.music(), "alts": []}
            if kind == "tremolo":  # joué note à note
                node["kind"] = "unfold"
            if self.eat(r"\\alternative\b"):
                node["alts"] = [a for a in self.music()["m"] if a["t"] != "nop"]
            return node
        if name in ("tuplet", "times"):
            m = self.need(r"(\d+)\s*/\s*(\d+)")
            a, b = int(m[1]), int(m[2])
            actual, normal = (a, b) if name == "tuplet" else (b, a)
            if name == "tuplet":
                self.eat(r"\d+\.*(?=\s*\{)")
            return {"t": "tuplet", "actual": actual, "normal": normal, "m": self.music()}
        if name == "afterGrace":  # petites notes de fin de trille, laissées de côté
            self.eat(r"\d+/\d+")
            return {"t": "first", "m": [self.music(), self.music()]}  # elles comptent dans \\relative
        if name in ("lyricmode", "lyrics", "addlyrics"):
            self.balanced("{", "}")
            return nop
        if name in ("omit", "hide"):
            self.need(r"[\w.-]+")
            return nop
        if name in GRACES:
            saved = self.duration
            node = {"t": "grace", "slash": name in ("acciaccatura", "slashedGrace"),
                    "m": self.music()}
            self.duration = saved if self.look(r"[a-z<]\S*?(?=\s)") is None else self.duration
            return node
        if name == "key":
            p = self.pitch()
            return {"t": "key", "p": p, "mode": self.need(r"\\(major|minor)")[1]}
        if name == "time":
            m = self.need(r"(\d+)\s*/\s*(\d+)")
            return {"t": "time", "v": (int(m[1]), int(m[2]))}
        if name == "clef":
            return {"t": "clef", "v": self.need(r'"?(\w+)"?')[1]}
        if name in ("partial", "skip"):
            saved = self.duration
            d = self.read_duration()
            self.duration = saved
            if name == "skip":
                return {"t": "rest", "k": "s", "d": d, "post": []}
            return {"t": "partial", "d": d}
        if name == "bar":
            return {"t": "barline", "v": self.need(r'"([^"]*)"')[1]}
        if name == "barNumberCheck":
            return {"t": "number", "v": int(self.need(r"#?(\d+)")[1])}
        if name == "tempo":
            if self.eat(r"\\markup\b"):
                self.markup()
            else:
                self.eat(r'"[^"]*"|[A-Za-z]\w*')
            self.eat(r"\d+\s*\.*\s*=\s*\d+(\s*-\s*\d+)?")
            return nop
        if name == "mark":
            if self.eat(r"\\markup\b"):
                self.markup()
            else:
                self.value()
            return nop
        if name in ("override", "set"):
            self.need(r"[\w.-]+(\s*#'([\w-]+|\([^)]*\)))*\s*=")
            self.value()
            return nop
        if name == "after":  # signe placé pendant la note
            saved = self.duration
            self.read_duration()
            self.duration = saved
            self.need(r"\\[a-zA-Z]+|\\[<>!]")
            return self.music()
        if name == "overrideProperty":
            self.need(r'#"[^"]*"|[\w.-]+')
            self.eat(r"(#'[\w-]+\s*)+(?=#)")
            self.value()
            return nop
        if name == "applyMusic" and self.eat(r"#unfold-?repeats\b|#unfoldRepeats\b"):
            return self.music()
        if name in ("revert", "unset"):
            self.need(r"[\w.-]+(\s*#'[\w-]+)*")
            return nop
        if name == "shape":
            self.scheme()
            self.need(r"[\w.]+")
            return nop
        if name == "tweak":
            self.need(r"[\w.-]+|#'[\w-]+")
            self.value()
            return nop
        if name in ("ottava", "accidentalStyle", "tupletSpan"):
            if self.look("#"):
                self.scheme()
            else:
                self.need(r'"[^"]*"|[\w.-]+')
            return nop
        if name in ("stemUp", "stemDown", "voiceOne", "voiceTwo", "voiceThree", "voiceFour",
                    "oneVoice"):
            up = {"stemUp": "up", "voiceOne": "up", "voiceThree": "up", "oneVoice": None}
            return {"t": "stem", "v": up.get(name, "down")}
        if name in ("hideNotes", "unHideNotes"):
            return {"t": "hide", "v": name == "hideNotes"}
        if name == "stemNeutral":
            return {"t": "stem", "v": None}
        if name == "finger":
            self.value()
            return nop
        if name == "markup":
            self.markup()
            return nop
        if name not in IGNORED:
            self.unknown.add(name)
        return nop


# --------------------------------------------------------- hauteurs relatives
def _absolute(p):
    """Hauteur écrite sans ``\\relative`` : ``c'`` est le do central (octave 4)."""
    return [p[0] + 7 * (3 + p[2]), p[1]]


def _nearest(p, ref):
    step = p[0] + 7 * ((ref - p[0] + 3) // 7)  # à une quarte au plus de la précédente
    return [step + 7 * p[2], p[1]]


def resolve(node, ref=None):
    """Rend toutes les hauteurs absolues ``[degré, altération]`` ; ``ref`` est le degré de
    la note précédente dans ``\\relative``. Renvoie le degré de la dernière note."""
    t = node["t"]
    if t == "rel":
        start = node["start"]
        resolve(node["m"], _absolute(start)[0] if start else 7 * 3 + 3)
        return ref
    if t == "transpose":
        resolve(node["m"], None)
        a, b = _absolute(node["a"]), _absolute(node["b"])
        _transpose(node["m"], b[0] - a[0], _midi(b) - _midi(a))
        return ref
    if t == "note":
        if "q" in node:
            return ref
        out, first, current = [], ref, ref
        for p in node["p"]:
            done = _absolute(p) if ref is None else _nearest(p, current)
            current = done[0]
            if not out:
                first = current
            out.append(done)
        node["p"] = out
        return ref if ref is None else first
    children = node.get("m")
    if children is None:
        return ref
    for child in (children if isinstance(children, list) else [children]) + node.get("alts", []):
        ref = resolve(child, ref)
    return ref


def _midi(p):
    octave, step = divmod(p[0], 7)
    return 12 * (octave + 1) + SEMITONES[step] + p[1]


def _transpose(node, steps, semitones):
    if node["t"] == "note" and "p" in node:
        for p in node["p"]:
            target = _midi(p) + semitones
            p[0] += steps
            p[1] = 0
            p[1] = target - _midi(p)
    children = node.get("m")
    if children is not None:
        for child in (children if isinstance(children, list) else [children]):
            _transpose(child, steps, semitones)


def _has_notes(node) -> bool:
    if node["t"] == "note":
        return True
    children = node.get("m")
    if children is None:
        return False
    return any(_has_notes(c) for c in
               (children if isinstance(children, list) else [children]) + node.get("alts", []))


# ------------------------------------------------------------ interprétation
@dataclass
class Event:
    start: F
    length: F
    staff: str
    voice: int
    pitches: list  # vide pour un silence
    base: F
    dots: int
    factor: F  # facteur de durée écrit (« *3/2 »)
    kind: str = "note"  # note, r, R
    stem: str = None
    ties: set = field(default_factory=set)
    tie_stops: set = field(default_factory=set)
    marks: list = field(default_factory=list)
    slurs: list = field(default_factory=list)
    tuplet: tuple = None  # (notes jouées, à la place de)
    tuplet_mark: str = None
    graces: list = field(default_factory=list)
    rest_step: int = None

    @property
    def end(self):
        return self.start + self.length


@dataclass
class Context:
    staff: str = None
    voice: int = 0
    stem: str = None
    hidden: bool = False


class Performance:
    """Déroule la musique dans le temps, reprises non dépliées."""

    def __init__(self, music):
        self.events: list[Event] = []
        self.staves: list[str] = []
        self.homes: dict[int, str] = {}
        self.clefs, self.keys, self.times, self.partials = {}, {}, {}, {}
        self.checks, self.numbers, self.barlines, self.repeats = set(), set(), {}, []
        self.graces: list = []
        self.scale, self.tuplet = F(1), None
        self.voice_count = 0
        self.run(music, F(0), Context(voice=self.new_voice(None)))
        self.ends = {s: max((e.end for e in self.events if e.staff == s), default=F(0))
                     for s in self.staves}
        self.end = max(self.ends.values(), default=F(0))

    def new_voice(self, staff):
        self.voice_count += 1
        self.homes[self.voice_count] = staff
        return self.voice_count

    def run(self, node, t, ctx) -> F:
        return getattr(self, "do_" + node["t"])(node, t, ctx)

    def do_nop(self, node, t, ctx):
        return t

    def do_seq(self, node, t, ctx):
        for child in node["m"]:
            t = self.run(child, t, ctx)
        return t

    def do_first(self, node, t, ctx):
        return self.run(node["m"][0], t, ctx)

    def do_rel(self, node, t, ctx):
        return self.run(node["m"], t, ctx)

    do_transpose = do_rel

    def do_sim(self, node, t, ctx):
        branches = [_has_notes(c) for c in node["m"]]
        ends, first = [t], True
        for i, child in enumerate(node["m"]):
            sub = copy.copy(ctx)
            if branches[i] and not first:
                sub.voice = self.new_voice(ctx.staff)
            if node["voices"] and sum(branches) > 1:
                sub.stem = "down" if i % 2 else "up"
            if branches[i]:
                first = False
            ends.append(self.run(child, t, sub))
        return max(ends)

    def do_ctx(self, node, t, ctx):
        sub = copy.copy(ctx)
        if node["kind"] == "Staff":
            if node["new"] or ctx.staff is None or node["name"]:
                name = node["name"] or f"#{len(self.staves)}"
                if name not in self.staves:
                    self.staves.append(name)
                sub = Context(staff=name, voice=self.new_voice(name))
            end = self.run(node["m"], t, sub)
            return end
        if node["kind"] == "RhythmicStaff":  # pédales dessinées à part
            return t
        return self.run(node["m"], t, sub)

    def do_change(self, node, t, ctx):
        ctx.staff = node["to"]
        return t

    def do_stem(self, node, t, ctx):
        ctx.stem = node["v"]
        return t

    def do_hide(self, node, t, ctx):
        ctx.hidden = node["v"]
        return t

    def do_key(self, node, t, ctx):
        step, alter, _ = node["p"]
        self.keys[t] = FIFTHS[STEPS[step]] + 7 * alter - (3 if node["mode"] == "minor" else 0)
        return t

    def do_time(self, node, t, ctx):
        self.times[t] = node["v"]
        return t

    def do_clef(self, node, t, ctx):
        self.clefs[(ctx.staff, t)] = CLEFS[node["v"]]
        return t

    def do_partial(self, node, t, ctx):
        self.partials[t] = _length(node["d"])
        return t

    def do_bar(self, node, t, ctx):
        self.checks.add(t)
        return t

    def do_number(self, node, t, ctx):
        self.numbers.add((t, node["v"]))
        return t

    def do_barline(self, node, t, ctx):
        self.barlines[t] = node["v"]
        return t

    def do_repeat(self, node, t, ctx):
        if node["kind"] == "unfold":
            alts, n = node["alts"], node["n"]
            for i in range(n):
                t = self.run(node["m"], t, ctx)
                if alts:  # s'il en manque, la première case sert plusieurs fois
                    t = self.run(alts[max(0, i - (n - len(alts)))], t, ctx)
            return t
        if node["kind"] != "volta":
            raise LyError(f"reprise {node['kind']} non prise en charge")
        start = t
        t = self.run(node["m"], t, ctx)
        body_end, alts = t, []
        for alt in node["alts"]:
            begin, t = t, self.run(alt, t, ctx)
            alts.append((begin, t))
        if node["n"]:  # « volta 1 », ancienne écriture : barres de reprise aussi
            found = (start, body_end, tuple(alts))
            if found not in self.repeats:
                self.repeats.append(found)
        return t

    def do_tuplet(self, node, t, ctx):
        saved = self.scale, self.tuplet
        self.scale *= F(node["normal"], node["actual"])
        self.tuplet = (node["actual"], node["normal"])
        first = len(self.events)
        t = self.run(node["m"], t, ctx)
        self.scale, self.tuplet = saved
        events = [e for e in self.events[first:] if e.tuplet]
        group = []
        for e in events:
            group.append(e)
            done = e is events[-1]
            if node["actual"] == 3 and (e.end - group[0].start) % F(1, 4) == 0:
                done = True
            if done:
                if len(group) > 1:
                    group[0].tuplet_mark, group[-1].tuplet_mark = "start", "stop"
                group = []
        return t

    def do_grace(self, node, t, ctx):
        saved, self.events = self.events, []
        self.run(node["m"], F(0), copy.copy(ctx))
        graces, self.events = self.events, saved
        for g in graces:
            g.marks = []
        self.graces = [(g, node["slash"]) for g in graces if g.pitches]
        return t

    def _triplet(self, factor):
        """Un triolet peut s'écrire « 8*2/3 », sans ``\\tuplet``."""
        if factor == F(2, 3) and (self.tuplet is None or self.tuplet[0] == self.tuplet[1]):
            return (3, 2), F(1)
        return self.tuplet, factor

    def do_rest(self, node, t, ctx):
        length = _length(node["d"]) * self.scale
        if node["k"] != "s" and not ctx.hidden and ctx.staff is not None:  # hors portée : des nuances
            base, dots, factor = node["d"]
            tuplet, factor = self._triplet(factor)
            self.events.append(Event(t, length, ctx.staff, ctx.voice, [], base, dots, factor,
                                     kind=node["k"], tuplet=tuplet, marks=node["post"]))
        return t + length

    def do_note(self, node, t, ctx):
        pitches = node["q"]["p"] if "q" in node else node["p"]
        length = _length(node["d"]) * self.scale
        if ctx.hidden:
            return t + length
        base, dots, factor = node["d"]
        tuplet, factor = self._triplet(factor)
        event = Event(t, length, ctx.staff, ctx.voice, [tuple(p) for p in pitches], base, dots,
                      factor, stem=ctx.stem, tuplet=tuplet, marks=list(node["post"]))
        if node.get("rest"):
            event.kind, event.rest_step, event.pitches = "r", pitches[0][0], []
        elif node.get("tie"):
            event.ties = set(event.pitches)
        else:
            event.ties = {event.pitches[i] for i in node.get("ties", [])}
        event.graces, self.graces = self.graces, []
        self.events.append(event)
        return t + length


def _length(d) -> F:
    base, dots, factor = d
    return base * (2 - F(1, 2 ** dots)) * factor


# ------------------------------------------------------------------- mesures
@dataclass
class Bar:
    start: F
    end: F
    pos: F  # position du début dans la mesure théorique (levée, mesure coupée)
    full: F  # durée théorique


class Converter:
    def __init__(self, path: str):
        parser = Parser(path)
        self.problems: list[str] = []
        if parser.unknown:
            self.problems.append("commandes inconnues : " + ", ".join(sorted(parser.unknown)))
        self.movements = []
        for music in parser.scores:
            if _has_notes(music):
                resolve(music)
                self.movements.append(self._movement(Performance(music)))
        if not self.movements:
            raise LyError("aucune partition dans ce fichier")

    # -- analyse
    def _movement(self, perf: Performance):
        if len(perf.staves) != 2:
            raise LyError(f"deux portées attendues : {perf.staves}")
        ends = {perf.ends[s] for s in perf.staves}
        if len(ends) != 1:
            self.problems.append(f"portées de durées différentes : {perf.ends}")
        bars = self._bars(perf)
        starts = {b.start for b in bars} | {bars[-1].end}
        for t in sorted(perf.checks - starts):
            self.problems.append(f"barre écrite au milieu d'une mesure, à {t} (ronde = 1)")
        self._ties(perf)
        self._slurs(perf)
        return perf, bars

    def _bars(self, perf) -> list[Bar]:
        cuts, resets, times = set(), {}, dict(perf.times)
        for start, body_end, alts in perf.repeats:
            cuts |= {start, body_end} | {t for alt in alts for t in alt}
            for begin, _end in alts[1:]:
                resets[begin] = body_end
        length = F(1)
        t, pos, positions, bars = F(0), F(0), {}, []
        while t < perf.end:
            if t in times:
                length = F(*times[t])
                pos = F(0)
            if t in perf.partials:
                pos = length - perf.partials[t]
            if t in resets:
                pos = positions[resets[t]]
            pos %= length
            positions[t] = pos
            end = min([t + length - pos, perf.end]
                      + [c for c in cuts | set(times) | set(perf.partials) if c > t])
            bars.append(Bar(t, end, pos, length))
            pos += end - t
            t = end
        return bars

    def _ties(self, perf):
        starting: dict = {}
        for e in perf.events:
            for p in e.pitches:
                starting.setdefault((e.start, p), []).append(e)
        # La 2e case d'une reprise s'enchaîne aussi avec la fin du corps.
        for e in perf.events:
            for p in list(e.ties):
                follow = starting.get((e.end, p))
                if not follow:
                    e.ties.discard(p)
                    continue
                follow.sort(key=lambda f: (f.voice != e.voice, f.staff != e.staff))
                follow[0].tie_stops.add(p)

    def _slurs(self, perf):
        voices: dict = {}
        for e in perf.events:
            if e.pitches:
                voices.setdefault(e.voice, []).append(e)
        for events in voices.values():
            events.sort(key=lambda e: e.start)
            for number, opening, closing in (("1", "(", ")"), ("2", "\\(", "\\)")):
                open_ = None
                for e in events:
                    if closing in e.marks and open_ and open_ is not e:
                        if open_.staff == e.staff:  # illisible en travers des portées
                            open_.slurs.append((number, "start"))
                            e.slurs.append((number, "stop"))
                        open_ = None
                    if opening in e.marks:
                        open_ = e

    # -- écriture
    def tree(self, title: str, composer: str, tempo, rights: str = "", source: str = ""):
        """``tempo`` : noires par minute, ou une valeur par mouvement."""
        root = ET.Element("score-partwise", version="4.0")
        _sub(_sub(root, "work"), "work-title", title)
        ident = _sub(root, "identification")
        _sub(ident, "creator", composer, type="composer")
        if rights:
            _sub(ident, "rights", rights)
        if source:
            _sub(ident, "source", source)
        part_list = _sub(root, "part-list")
        _sub(_sub(part_list, "score-part", id="P1"), "part-name", "Piano")
        part = _sub(root, "part", id="P1")
        tempos = tempo if isinstance(tempo, (list, tuple)) else [tempo] * len(self.movements)
        self.divisions = self._divisions()
        number = 0
        for (perf, bars), bpm in zip(self.movements, tempos):
            writer = _Writer(self, perf, bars, bpm)
            for i in range(len(bars)):
                number += 1
                part.append(writer.measure(i, number))
        return root

    def _divisions(self) -> int:
        from math import lcm
        values = [1]
        for perf, bars in self.movements:
            values += [(x * 4).denominator for e in perf.events for x in (e.start, e.length)]
            values += [(b.start * 4).denominator for b in bars]
        return lcm(*values)

    def write(self, path: str, *args, **kw):
        with open(path, "wb") as f:
            f.write(to_mxl(self.tree(*args, **kw)))


def to_mxl(root) -> bytes:
    """Archive .mxl, identique d'une fois sur l'autre (dates fixes)."""
    container = ('<?xml version="1.0" encoding="UTF-8"?>\n<container><rootfiles>'
                 '<rootfile full-path="score.xml"/></rootfiles></container>')
    ET.indent(root, " ")
    data = b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="utf-8")
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, content in (("META-INF/container.xml", container), ("score.xml", data)):
            info = zipfile.ZipInfo(name, (2000, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, content)
    return out.getvalue()


def _sub(parent, tag, text=None, **attrs):
    el = ET.SubElement(parent, tag, {k.replace("_", "-"): v for k, v in attrs.items()})
    if text is not None:
        el.text = str(text)
    return el


def _figure(length: F):
    """Figure et points d'une durée, si elle s'écrit d'un seul signe."""
    for dots in (0, 1, 2):
        base = length / (2 - F(1, 2 ** dots))
        if base in TYPES:
            return TYPES[base], dots
    return None


def _split(length: F) -> list[F]:
    """Durées écrivables dont la somme vaut ``length``, la plus longue d'abord."""
    if _figure(length):
        return [length]
    for candidate in sorted((b * (2 - F(1, 2 ** d)) for b in TYPES for d in (0, 1, 2)),
                            reverse=True):
        if candidate < length:
            return [candidate] + _split(length - candidate)
    raise LyError(f"durée impossible à écrire : {length}")


@dataclass
class Piece:
    """Partie d'un événement contenue dans une mesure."""
    event: Event
    start: F
    length: F
    type: str
    dots: int
    first: bool
    last: bool
    beams: dict = field(default_factory=dict)


class _Writer:
    def __init__(self, conv: Converter, perf: Performance, bars: list[Bar], tempo: float):
        self.div, self.perf, self.bars, self.tempo = conv.divisions, perf, bars, tempo
        self.staff_no = {name: i + 1 for i, name in enumerate(perf.staves)}
        self.voice_no = self._number_voices()
        self.pieces = [[] for _ in bars]
        for e in perf.events:
            self._place(e)

    def _number_voices(self):
        """1 à 4 sur la portée du haut, 5 à 8 en bas ; deux voix qui ne se croisent
        jamais dans une mesure partagent le même numéro."""
        numbers, used = {}, {}
        spans: dict = {}
        for e in self.perf.events:
            for i, b in enumerate(self.bars):
                if b.start < e.end and e.start < b.end:
                    spans.setdefault(e.voice, set()).add(i)
        for voice in sorted(spans):
            staff = self.staff_no[self.perf.homes[voice] or self.perf.staves[0]]
            number = 1 + 4 * (staff - 1)
            while used.setdefault(number, set()) & spans[voice]:
                number += 1
            used[number] |= spans[voice]
            numbers[voice] = number
        return numbers

    def _place(self, e: Event):
        parts = []
        for i, b in enumerate(self.bars):
            start, end = max(e.start, b.start), min(e.end, b.end)
            if start < end:
                parts.append((i, start, end - start))
        out = []
        for i, start, length in parts:
            if len(parts) == 1 and e.factor == 1:
                out.append((i, start, length, TYPES[e.base], e.dots))
                continue
            ratio = F(e.tuplet[0], e.tuplet[1]) if e.tuplet else F(1)
            for piece in _split(length * ratio):
                kind, dots = _figure(piece)
                out.append((i, start, piece / ratio, kind, dots))
                start += piece / ratio
        for k, (i, start, length, kind, dots) in enumerate(out):
            self.pieces[i].append(Piece(e, start, length, kind, dots, k == 0,
                                        k == len(out) - 1))

    def _beams(self, bar: Bar, pieces: list[Piece]):
        compound = bar.full.denominator == 8 and bar.full.numerator % 3 == 0
        groups, group, manual = [], [], False
        def close():
            nonlocal group
            if len(group) > 1:
                groups.append(group)
            group = []
        for p in pieces:
            if not p.event.pitches or p.type not in LEVELS:
                if not manual or p.type not in LEVELS:
                    close()
                    manual = False
                continue
            marks = p.event.marks
            pos = bar.pos + p.start - bar.start
            if "[" in marks:
                close()
                manual = True
            elif not manual:
                fast = LEVELS[p.type] > 1 or any(LEVELS[g.type] > 1 for g in group)
                if compound:
                    unit = F(3, 8)
                elif fast or p.event.tuplet or any(g.event.tuplet for g in group):
                    unit = F(1, 4)
                else:
                    unit = F(1, 2) if bar.full in (F(1), F(1, 2)) else bar.full
                if group and pos // unit != (bar.pos + group[-1].start - bar.start) // unit:
                    close()
            group.append(p)
            if "]" in marks:
                close()
                manual = False
        close()
        for group in groups:
            for level in range(1, max(LEVELS[p.type] for p in group) + 1):
                for k, p in enumerate(group):
                    if LEVELS[p.type] < level:
                        continue
                    before = k > 0 and LEVELS[group[k - 1].type] >= level
                    after = k + 1 < len(group) and LEVELS[group[k + 1].type] >= level
                    p.beams[level] = ("continue" if before and after else "end" if before else
                                      "begin" if after else
                                      "backward hook" if k else "forward hook")

    def _ticks(self, length: F) -> str:
        return str(int(length * 4 * self.div))

    def measure(self, i: int, number: int):
        perf, bar = self.perf, self.bars[i]
        el = ET.Element("measure", number=str(number))
        short = bar.end - bar.start < bar.full
        if short:
            el.set("implicit", "yes")
        self._left(el, bar)
        self._attributes(el, bar, i == 0)
        if i == 0 and self.tempo:
            direction = _sub(el, "direction", placement="above")
            metro = _sub(_sub(direction, "direction-type"), "metronome")
            _sub(metro, "beat-unit", "quarter")
            _sub(metro, "per-minute", self.tempo)
            _sub(direction, "sound", tempo=str(self.tempo))
        clefs = sorted((t, self.staff_no[s], c) for (s, t), c in perf.clefs.items()
                       if bar.start < t < bar.end)
        voices: dict = {}
        for p in self.pieces[i]:
            voices.setdefault(self.voice_no[p.event.voice], []).append(p)
        now = bar.start
        order = sorted(voices) or [1]
        for rank, voice in enumerate(order):
            pieces = sorted(voices.get(voice, []), key=lambda p: p.start)
            self._beams(bar, pieces)
            now = self._move(el, now, bar.start)
            for p in pieces:
                if rank == 0:
                    while clefs and clefs[0][0] <= p.start:
                        t, staff, clef = clefs.pop(0)
                        now = self._move(el, now, t)
                        self._clef(_sub(el, "attributes"), staff, clef)
                now = self._move(el, now, p.start)
                self._note(el, p, voice, bar)
                now = p.start + p.length
            now = self._move(el, now, bar.end) if now < bar.end else now
            if rank == 0:
                for t, staff, clef in clefs:
                    now = self._move(el, now, t)
                    self._clef(_sub(el, "attributes"), staff, clef)
                now = self._move(el, now, bar.end)
        self._right(el, bar, i == len(self.bars) - 1)
        return el

    def _move(self, el, now: F, target: F) -> F:
        if target < now:
            _sub(_sub(el, "backup"), "duration", self._ticks(now - target))
        elif target > now:
            _sub(_sub(el, "forward"), "duration", self._ticks(target - now))
        return target

    def _clef(self, attributes, staff, clef):
        c = _sub(attributes, "clef", number=str(staff))
        _sub(c, "sign", clef[0])
        _sub(c, "line", clef[1])

    def _attributes(self, el, bar: Bar, first: bool):
        perf, t = self.perf, bar.start
        clefs = [(self.staff_no[s], c) for (s, at), c in perf.clefs.items() if at == t]
        if first:
            clefs = sorted({1: CLEFS["treble"], 2: CLEFS["bass"], **dict(clefs)}.items())
        key = perf.keys.get(t, 0 if first else None)
        time = perf.times.get(t, (4, 4) if first else None)
        if not (first or clefs or key is not None or time):
            return
        a = _sub(el, "attributes")
        if first:
            _sub(a, "divisions", self.div)
        if key is not None:
            _sub(_sub(a, "key"), "fifths", key)
        if time:
            node = _sub(a, "time")
            _sub(node, "beats", time[0])
            _sub(node, "beat-type", time[1])
        if first:
            _sub(a, "staves", 2)
        for staff, clef in sorted(clefs):
            self._clef(a, staff, clef)

    def _left(self, el, bar: Bar):
        for start, _body_end, alts in self.perf.repeats:
            for k, (begin, _end) in enumerate(alts):
                if begin == bar.start:
                    b = _sub(el, "barline", location="left")
                    _sub(b, "ending", number=str(k + 1), type="start")
            if start == bar.start:
                b = _sub(el, "barline", location="left")
                _sub(b, "bar-style", "heavy-light")
                _sub(b, "repeat", direction="forward")

    def _right(self, el, bar: Bar, last: bool):
        style, ending, back = None, None, False
        written = self.perf.barlines.get(bar.end)
        if written == "|." or last:
            style = "light-heavy"
        elif written == "||":
            style = "light-light"
        for _start, body_end, alts in self.perf.repeats:
            if not alts and body_end == bar.end:
                back = True
            for k, (_begin, end) in enumerate(alts):
                if end == bar.end:
                    final = k == len(alts) - 1
                    ending = (str(k + 1), "discontinue" if final else "stop")
                    back = back or not final
        if back:
            style = "light-heavy"
        if not (style or ending):
            return
        b = _sub(el, "barline", location="right")
        if style:
            _sub(b, "bar-style", style)
        if ending:
            _sub(b, "ending", number=ending[0], type=ending[1])
        if back:
            _sub(b, "repeat", direction="backward")

    def _note(self, el, p: Piece, voice: int, bar: Bar):
        e = p.event
        staff = str(self.staff_no[e.staff])
        if not e.pitches:
            note = _sub(el, "note")
            rest = _sub(note, "rest")
            if e.kind == "R" or (p.start == bar.start and p.length == bar.end - bar.start
                                 and p.length == bar.full):
                rest.set("measure", "yes")
            if e.rest_step is not None:
                _sub(rest, "display-step", STEPS[e.rest_step % 7].upper())
                _sub(rest, "display-octave", e.rest_step // 7)
            _sub(note, "duration", self._ticks(p.length))
            _sub(note, "voice", voice)
            self._shape(note, p)
            _sub(note, "staff", staff)
            self._notations(note, p, voice, [])
            return
        if p.first:
            for g, slash in e.graces:
                for k, pitch in enumerate(sorted(g.pitches)):
                    note = _sub(el, "note")
                    _sub(note, "grace", **({"slash": "yes"} if slash else {}))
                    if k:
                        _sub(note, "chord")
                    self._pitch(note, pitch)
                    _sub(note, "voice", voice)
                    _sub(note, "type", TYPES[g.base])
                    _sub(note, "staff", str(self.staff_no[g.staff]))
        for k, pitch in enumerate(sorted(set(e.pitches), key=_midi)):
            note = _sub(el, "note")
            if k:
                _sub(note, "chord")
            self._pitch(note, pitch)
            _sub(note, "duration", self._ticks(p.length))
            ties = []
            if not p.first or pitch in e.tie_stops:
                ties.append("stop")
            if not p.last or pitch in e.ties:
                ties.append("start")
            for kind in ties:
                _sub(note, "tie", type=kind)
            _sub(note, "voice", voice)
            self._shape(note, p)
            if e.stem and TYPES[F(1)] != p.type:
                _sub(note, "stem", e.stem)
            _sub(note, "staff", staff)
            if not k:
                for level, state in sorted(p.beams.items()):
                    _sub(note, "beam", state, number=str(level))
            self._notations(note, p, voice, ties, main=not k)

    def _shape(self, note, p: Piece):
        _sub(note, "type", p.type)
        for _ in range(p.dots):
            _sub(note, "dot")
        if p.event.tuplet:
            tm = _sub(note, "time-modification")
            _sub(tm, "actual-notes", p.event.tuplet[0])
            _sub(tm, "normal-notes", p.event.tuplet[1])

    def _notations(self, note, p: Piece, voice: int, ties, main=True):
        e = p.event
        slurs = [s for s in e.slurs if (p.last if s[1] == "start" else p.first)] if main else []
        tuplet = main and e.tuplet_mark
        if not (ties or slurs or tuplet):
            return
        n = _sub(note, "notations")
        for kind in ties:
            _sub(n, "tied", type=kind)
        for number, kind in slurs:  # numéros propres à chaque voix : elles se chevauchent
            _sub(n, "slur", number=str(2 * (voice - 1) + int(number)), type=kind)
        if tuplet:
            _sub(n, "tuplet", type=e.tuplet_mark)

    def _pitch(self, note, pitch):
        el = _sub(note, "pitch")
        _sub(el, "step", STEPS[pitch[0] % 7].upper())
        if pitch[1]:
            _sub(el, "alter", pitch[1])
        _sub(el, "octave", pitch[0] // 7)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    converter = Converter(sys.argv[1])
    for problem in converter.problems:
        print("ATTENTION :", problem)
    stem = os.path.splitext(os.path.basename(sys.argv[2]))[0]
    converter.write(sys.argv[2], stem, "", 100)
