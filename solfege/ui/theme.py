"""Couleurs, polices et utilitaires de style."""
import os

from kivy.core.text import LabelBase
from kivy.utils import get_color_from_hex, get_hex_from_color


def hexc(value):
    return tuple(get_color_from_hex(value))


ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FONTS = os.path.join(ROOT, "assets", "fonts")

PAPER = hexc("#F7F4EE")  # fond « papier »
CARD = hexc("#FFFFFF")
BORDER = hexc("#E4DFD5")
INK = hexc("#1F1F24")  # encre des portées et du texte
MUTED = hexc("#6E6C69")
FAINT = hexc("#B9B4AA")
ACCENT = hexc("#2F5DA8")  # note courante, boutons principaux
ACCENT_SOFT = hexc("#E3EAF6")
PLUM = hexc("#93386A")  # couleurs des rubriques, avec ACCENT
PLUM_SOFT = hexc("#F6E4EE")
TEAL = hexc("#0F6E68")
TEAL_SOFT = hexc("#DDEFEC")
OCHRE = hexc("#85560B")
OCHRE_SOFT = hexc("#F6EBD3")
GREY = hexc("#55524C")
GREY_SOFT = hexc("#ECE8DF")
GOOD = hexc("#2E8B57")
GOOD_SOFT = hexc("#DCEFE3")
WARN = hexc("#C98A12")
BAD = hexc("#C8463C")
BAD_SOFT = hexc("#F6DEDB")
WHITE = (1, 1, 1, 1)
BLUE, BLUE_SOFT = ACCENT, ACCENT_SOFT  # main gauche, morceaux, notes nouvelles
ON_ACCENT = WHITE  # texte sur ACCENT, GOOD ou BAD
KEY, KEY_LABEL = INK, MUTED  # touches noires et lettres du clavier, identiques en sombre
DARK = False

_DARK = {
    "PAPER": "#10121C", "CARD": "#1C2030", "BORDER": "#343A50",
    "INK": "#F2F0EA", "MUTED": "#A5A9BB", "FAINT": "#656B82",
    "ACCENT": "#F7B23B", "ACCENT_SOFT": "#3A3222", "ON_ACCENT": "#17161C",
    "BLUE": "#7DA6FF", "BLUE_SOFT": "#212E50",
    "PLUM": "#F08CC0", "PLUM_SOFT": "#3C2438",
    "TEAL": "#5FD3C4", "TEAL_SOFT": "#17383A",
    "OCHRE": "#FFC765", "OCHRE_SOFT": "#40331A",
    "GREY": "#C3C6D4", "GREY_SOFT": "#2E3346",
    "GOOD": "#5AD08A", "GOOD_SOFT": "#1A3B2B", "WARN": "#FF9D5C",
    "BAD": "#FF6B66", "BAD_SOFT": "#472328",
    "KEY": "#05060A",
}


def use_dark():
    """Mode sombre. À appeler avant d'importer les écrans : ils copient les couleurs à l'import,
    un changement de mode demande donc de redémarrer l'appli."""
    globals().update({name: hexc(value) for name, value in _DARK.items()}, DARK=True)


def markup(color):
    """Couleur pour ``[color=…]`` dans un texte."""
    return get_hex_from_color(color[:3])[1:]


def with_alpha(color, alpha):
    return (color[0], color[1], color[2], alpha)


def register_fonts():
    LabelBase.register("Bravura", fn_regular=os.path.join(FONTS, "Bravura.otf"))
    LabelBase.register("Icons", fn_regular=os.path.join(FONTS, "Icons.otf"))
