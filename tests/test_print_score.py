"""Impression : pages A4 d'une partition (``core.print_score``)."""
import glob
import os
import re
import xml.etree.ElementTree as ET

import pytest

from solfege.core import musicxml
from solfege.core.engrave import engrave
from solfege.core.print_score import READY_TITLE, paginate, to_html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURE = os.path.join(ROOT, "tests", "fixtures", "sample_piano.musicxml")
PIECES = sorted(glob.glob(os.path.join(ROOT, "assets", "catalogue", "*.mxl")))
LONG = os.path.join(ROOT, "assets", "catalogue", "debussy-clair-de-lune.mxl")


@pytest.mark.parametrize("path", PIECES, ids=lambda p: os.path.basename(p)[:-4])
def test_every_piece_prints(path):
    """Tous les signes ont leur contour, et chaque page est un dessin valide."""
    html = to_html(musicxml.load(path), "Titre")
    pages = re.findall(r"<svg.*?</svg>", html, re.S)
    assert pages
    for page in pages:
        ET.fromstring(page)
    defined = set(re.findall(r'<path id="(g\w+)"', html))
    assert set(re.findall(r'href="#(g\w+)"', html)) == defined


def test_pages_keep_every_system_inside():
    layout, room = engrave(musicxml.load(LONG), 106), 150
    pages = paginate(layout, room)
    assert len(pages) > 1
    assert [s for page in pages for s, _shift in page] == layout.systems
    for page in pages:
        bottoms = [0.0]
        for system, shift in page:
            assert system.top + shift >= bottoms[-1] - 1e-6  # pas de chevauchement
            bottoms.append(system.bottom + shift)
        assert bottoms[-1] <= room + 1e-6


def test_title_is_the_library_one_and_is_escaped():
    score = musicxml.load(FIXTURE)
    html = to_html(score, "Mi & <Fa>")
    assert "Mi &amp; &lt;Fa&gt;</text>" in html and "Petite pièce" not in html
    assert f"<title>{READY_TITLE}</title>" in html
    assert score.title == "Petite pièce"  # la partition affichée n'est pas modifiée


def test_page_numbers_only_when_several_pages():
    assert "1 / " not in to_html(musicxml.load(FIXTURE), "Court")
    html = to_html(musicxml.load(LONG), "Long")
    count = html.count("<svg")
    assert f">{count} / {count}</text>" in html


def test_many_staves_are_shrunk_to_fit():
    score = musicxml.load(FIXTURE)
    score.parts = score.parts * 14  # 28 portées : plus haut qu'une page à la taille normale
    html = to_html(score, "Orchestre")
    scale = float(re.search(r"translate\(12 12\) scale\(([\d.]+)\)", html).group(1))
    assert scale < 1.75
    layout = engrave(score, 186 / scale)
    assert max(s.bottom - s.top for s in layout.systems) * scale <= 297 - 24 - 6
