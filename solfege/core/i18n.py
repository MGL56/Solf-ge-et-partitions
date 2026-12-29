"""Langue de l'appli : les textes sont écrits en français dans le code, et traduits à l'affichage.

- ``tr("Bonjour {name}", name=n)`` : texte dans la langue choisie, ``{name}`` remplacé.
- ``trn("{n} note", "{n} notes", n)`` : selon le nombre.
- ``Table({...})`` : dictionnaire de textes dont les valeurs sont traduites à la lecture.
- ``Options([(valeur, texte), …])`` : même chose pour les choix d'un sélecteur.
- ``N_("texte")`` : constante traduite plus tard par ``tr``.
- ``@translated("title")`` : même chose pour les champs d'une dataclass.

Les traductions sont dans ``solfege/lang/<langue>.json``, avec le texte français pour clé (le
singulier pour ``trn``). Un texte absent reste en français : ``tests/test_i18n.py`` vérifie qu'il
n'en manque pas. Ajouter une langue : son fichier, et une ligne dans ``LANGUAGES``.

``{C4}`` ou ``{F#}`` dans un texte est le nom d'une note : ``note_names`` l'écrit dans la notation
choisie, une fois le texte traduit.

La langue change pendant que l'appli tourne : ``tr`` s'appelle donc à la création d'un widget,
jamais à l'import (constante de module, valeur par défaut) ; ``Table`` sert à cela.
"""
from __future__ import annotations

import json
import os
import re
from typing import Optional

FRENCH = "fr"
# Dans l'ordre proposé, chaque langue écrite dans la sienne.
LANGUAGES = {FRENCH: "Français", "en": "English", "de": "Deutsch", "it": "Italiano",
             "es": "Español"}
SETTING = "language"
# Notation la plus courante dans chaque langue, tant que l'utilisateur n'en a pas choisi une.
NAMINGS = {FRENCH: "latin", "en": "english", "de": "german", "it": "latin", "es": "latin"}

FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lang")

language = FRENCH
naming = "latin"  # tenu à jour par l'appli, pour les noms de notes dans les textes
_texts: dict = {}
sources: set = set()  # textes français des ``Table`` et des champs ``translated`` (tests)

LABELLED = "{name} : {value}"
_NOTE = re.compile(r"\{([A-G][#b]?\d?)\}")


def load(lang: str) -> dict:
    if lang == FRENCH:
        return {}
    with open(os.path.join(FOLDER, f"{lang}.json"), encoding="utf-8") as f:
        return json.load(f)


def set_language(lang: Optional[str]):
    """Choisit la langue ; une langue inconnue ou absente donne le français."""
    global language, _texts
    language = lang if lang in LANGUAGES else FRENCH
    try:
        _texts = load(language)
    except (OSError, ValueError):
        language, _texts = FRENCH, {}


def set_naming(name: str):
    global naming
    naming = name


def device_language(code: Optional[str]) -> str:
    """Langue à proposer pour celle du téléphone (``de_AT``, ``it``…), l'anglais à défaut."""
    lang = (code or "").replace("-", "_").split("_")[0].lower()
    return lang if lang in LANGUAGES else "en"


def _fill(text: str, values: dict) -> str:
    # Une valeur peut contenir des accolades (titre d'une partition) : tout est remplacé d'un coup.
    if values:
        pattern = "|".join(map(re.escape, values))
        text = re.sub(r"\{(%s)\}" % pattern, lambda m: str(values[m.group(1)]), text)
    return text


def note_names(text: str, notation: Optional[str] = None) -> str:
    """Remplace ``{F#}`` par le nom de la note, ``{F#4}`` par le nom et l'octave."""
    from .notes import Note

    def name(match):
        token = match.group(1)
        octave = token[-1].isdigit()
        note = Note.parse(token if octave else token + "4")
        return (note.label if octave else note.name)(notation or naming)

    return _NOTE.sub(name, text)


def tr(text: str, **values) -> str:
    found = _texts.get(text, text)
    if isinstance(found, list):  # aussi utilisé avec ``trn``
        found = found[0]
    return _fill(found, values)


def trn(one: str, many: str, n, **values) -> str:
    """Texte au singulier ou au pluriel. En français, zéro est au singulier."""
    single = n < 2 if language == FRENCH else n == 1
    forms = _texts.get(one)
    if not isinstance(forms, list):
        forms = (one, many)
    return _fill(forms[0 if single else 1], {"n": n, **values})


def labelled(name: str, value: str) -> str:
    """« Nom : valeur », avec la ponctuation de la langue."""
    return tr(LABELLED, name=name, value=value)


def ordinal(n: int, feminine: bool = False) -> str:
    """« 1re », « 2e » ; « 1st », « 2nd »…"""
    if language == "en":
        return str(n) + {1: "st", 2: "nd", 3: "rd"}.get(n, "th")
    if language == "de":
        return f"{n}."
    if language == "it":
        return f"{n}{'ª' if feminine else '°'}"
    if language == "es":
        return f"{n}.{'ª' if feminine else 'º'}"
    return ("1re" if feminine else "1er") if n == 1 else f"{n}e"


def decimal(value: float) -> str:
    text = f"{value:g}"
    return text if language == "en" else text.replace(".", ",")


def short_date(day) -> str:
    return tr("{day}/{month}", day=day.day, month=day.month)


def lower_first(text: str) -> str:
    """Texte repris au milieu d'une phrase : sans majuscule, sauf en allemand où elle peut être
    celle d'un nom."""
    return text if language == "de" else text[:1].lower() + text[1:]


def upper_first(text: str) -> str:
    return text[:1].upper() + text[1:]


def N_(text: str) -> str:
    """Marque un texte à traduire plus tard par ``tr`` (constante de module)."""
    sources.add(text)
    return text


def _deep(value):
    if isinstance(value, str):
        return tr(value)
    return tuple(map(_deep, value)) if isinstance(value, tuple) else value


def _note_sources(value):
    if isinstance(value, str):
        if value:
            sources.add(value)
    elif isinstance(value, tuple):
        for v in value:
            _note_sources(v)


class Table(dict):
    """Dictionnaire de textes (ou de tuples de textes), traduits quand on les lit."""

    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        for value in super().values():
            _note_sources(value)

    def __getitem__(self, key):
        return _deep(super().__getitem__(key))

    def get(self, key, default=None):
        return self[key] if key in self else default

    def values(self):
        return [self[k] for k in self]

    def items(self):
        return [(k, self[k]) for k in self]


class Options(list):
    """Choix d'un sélecteur, ``[(valeur, texte), …]`` : les textes sont traduits à la lecture."""

    def __init__(self, options):
        super().__init__(options)
        _note_sources(tuple(text for _, text in options))

    def __iter__(self):
        return ((value, tr(text)) for value, text in super().__iter__())


class _Translated:
    def __init__(self, name, notes):
        self.name, self.notes = name, notes

    def __get__(self, obj, owner=None):
        if obj is None:
            raise AttributeError(self.name)  # pas de valeur par défaut, pour ``dataclass``
        text = _deep(obj.__dict__[self.name])
        return note_names(text) if self.notes else text

    def __set__(self, obj, value):
        _note_sources(value)
        obj.__dict__[self.name] = value


def translated(*names, notes=False):
    """Les champs ``names`` d'une dataclass sont traduits quand on les lit. ``notes`` : ``{C4}`` y
    est aussi remplacé par le nom de la note."""
    def wrap(cls):
        for name in names:
            setattr(cls, name, _Translated(name, notes))
        return cls
    return wrap
