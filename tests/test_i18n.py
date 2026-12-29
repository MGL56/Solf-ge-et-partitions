"""Langues de l'appli : rien n'est oublié, et tout suit un changement de langue."""
import ast
import random
import re
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import translations  # noqa: E402

from solfege.core import i18n, keys, notes, planning, theory, tour  # noqa: E402
from solfege.core.i18n import Options, Table, note_names, tr, translated, trn  # noqa: E402

OTHERS = [lang for lang in i18n.LANGUAGES if lang != i18n.FRENCH]
WANTED = translations.keys()
BRACES = re.compile(r"\{[^}]*\}")


@pytest.fixture(autouse=True)
def french_again():
    yield
    i18n.set_language("fr")
    i18n.set_naming("latin")


@pytest.mark.parametrize("lang", OTHERS)
def test_every_text_is_translated(lang):
    texts = i18n.load(lang)
    assert not sorted(WANTED.keys() - texts.keys()), "textes manquants : tools/translations.py"
    assert not sorted(texts.keys() - WANTED.keys()), "traductions qui ne servent plus"


@pytest.mark.parametrize("lang", OTHERS)
def test_translations_keep_values_and_plurals(lang):
    for source, text in i18n.load(lang).items():
        assert isinstance(text, list) == bool(WANTED[source]), source
        # Au pluriel, chaque forme est comparée à la forme française correspondante.
        pairs = zip((source, WANTED[source]), text) if WANTED[source] else [(source, text)]
        for french, form in pairs:
            assert form.strip(), source
            assert set(BRACES.findall(form)) == set(BRACES.findall(french)), source


def frozen_texts(source):
    """Lignes où ``tr`` ou ``trn`` est appelé à l'import : le texte ne suivrait pas la langue."""
    found = []

    def visit(node, in_function):
        if isinstance(node, (ast.FunctionDef, ast.Lambda)):
            for default in [*node.args.defaults, *filter(None, node.args.kw_defaults)]:
                visit(default, in_function)
            for child in node.body if isinstance(node.body, list) else [node.body]:
                visit(child, True)
            return
        if (not in_function and isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id in ("tr", "trn")):
            found.append(node.lineno)
        for child in ast.iter_child_nodes(node):
            visit(child, in_function)

    visit(ast.parse(source), False)
    return found


@pytest.mark.parametrize("path", translations.app_files(), ids=lambda p: p.stem)
def test_no_text_is_frozen_at_import(path):
    assert not frozen_texts(path.read_text(encoding="utf-8"))


def test_frozen_texts_are_detected():
    assert frozen_texts("X = {1: tr('a')}") == [1]
    assert frozen_texts("def f(t=tr('a')): pass") == [1]
    assert not frozen_texts("def f(): return tr('a')")


def test_every_language_has_its_flag():
    flags = {p.stem for p in (ROOT / "assets" / "flags").glob("*.png")}
    assert flags == set(i18n.LANGUAGES)


def test_changing_language():
    table, options = Table({1: "Lecture"}), Options([(1, "Lecture")])
    assert (tr("Lecture"), table[1], list(options)) == ("Lecture", "Lecture", [(1, "Lecture")])
    i18n.set_language("de")
    assert (tr("Lecture"), table[1], list(options)) == ("Lesen", "Lesen", [(1, "Lesen")])
    i18n.set_language("xx")  # langue inconnue : le français
    assert i18n.language == "fr" and tr("Lecture") == "Lecture"


def test_plurals():
    assert [trn("{n} note", "{n} notes", n) for n in (0, 1, 2)] == ["0 note", "1 note", "2 notes"]
    i18n.set_language("en")
    assert [trn("{n} note", "{n} notes", n) for n in (0, 1, 2)] == ["0 notes", "1 note", "2 notes"]


def test_values_may_contain_braces():
    assert tr("{a} {b}", a="{b}", b="x") == "{b} x"


def test_translated_fields():
    from dataclasses import dataclass

    @translated("text", notes=True)
    @dataclass(frozen=True)
    class Thing:
        text: str

    thing = Thing("{C} majeur :")
    assert thing.text == "Do majeur :"
    i18n.set_language("en")
    i18n.set_naming("english")
    assert thing.text == "C major:"


def test_note_names_in_each_language():
    i18n.set_language("de")
    i18n.set_naming("german")
    assert note_names("{B} {Bb} {F#} {Eb} {Ab} {C4}") == "H B Fis Es As C4"
    assert keys.minor_name(0) == "a-Moll" and keys.major_name(-2) == "B-Dur"
    i18n.set_language("es")
    assert notes.letter_names("latin")[1] == "Re"
    i18n.set_language("fr")
    assert notes.letter_names("latin")[1] == "Ré"


def test_phone_language():
    assert i18n.device_language("de_AT.UTF-8") == "de"
    assert i18n.device_language("fr-CA") == "fr"
    assert i18n.device_language("ja") == i18n.device_language(None) == "en"
    assert set(i18n.NAMINGS) == set(i18n.LANGUAGES)


@pytest.mark.parametrize("lang", OTHERS)
def test_lessons_in_each_language(lang):
    i18n.set_language(lang)
    naming = i18n.NAMINGS[lang]
    for lesson in theory.LESSONS:
        for seed in range(10):
            for q in lesson.questions(random.Random(seed)):
                shown = [theory.fill(t, naming) for t in (q.prompt, q.explain, *q.choices)]
                assert not any("{" in t for t in shown), shown
                assert len(set(shown[2:])) == len(q.choices), shown  # deux réponses identiques


@pytest.mark.parametrize("lang", i18n.LANGUAGES)
def test_days_and_dates(lang):
    i18n.set_language(lang)
    assert len(planning.day_letters()) == 7
    assert "{" not in i18n.short_date(date(2026, 3, 5))
    assert all(step.title and step.text for steps in tour.TOURS.values() for step in steps)
