"""Couleurs, polices et utilitaires de style."""
import os

from kivy.core.text import LabelBase
from kivy.utils import get_color_from_hex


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
HAND_IDLE = hexc("#D5D0C6")  # main au repos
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


def with_alpha(color, alpha):
    return (color[0], color[1], color[2], alpha)


def register_fonts():
    LabelBase.register("Bravura", fn_regular=os.path.join(FONTS, "Bravura.otf"))
    LabelBase.register("Icons", fn_regular=os.path.join(FONTS, "Icons.otf"))
