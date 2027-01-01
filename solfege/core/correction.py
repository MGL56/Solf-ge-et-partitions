"""Quand laisser le clavier d'Android proposer des mots pour ce qu'on écrit.

Il ne remplace un mot que si on touche une proposition. Il le fait dans sa propre copie du texte, et
l'appli n'en reçoit que des effacements et des ajouts, appliqués là où est le curseur. On lui donne
donc le texte placé avant le curseur (``platform/keyboard.py``). Sa copie reste juste tant que la
suite du texte ne change pas : écrire et effacer ne touchent que ce qui précède. Si le curseur bouge,
il faut lui redonner le texte, sinon il modifierait le mauvais mot.
"""
from __future__ import annotations

# À couper si le clavier gêne la frappe : Kivy ouvre alors son clavier habituel, touche par touche.
ENABLED = True

# Type demandé au clavier (android.text.InputType) : des suggestions, et une majuscule en début de
# phrase. Sans TYPE_TEXT_FLAG_AUTO_CORRECT ni TYPE_TEXT_FLAG_MULTI_LINE : avec l'un ou l'autre, le
# clavier remplace lui-même les mots qu'il croit faux.
SUGGESTIONS = 0x1 | 0x4000  # TYPE_CLASS_TEXT | TYPE_TEXT_FLAG_CAP_SENTENCES


def split(text: str, cursor: int, selected: bool) -> tuple[str, str] | None:
    """Texte à donner au clavier, et suite à surveiller. ``None`` : pas de correction, car une
    sélection se remplace en entier, ce que le clavier ne sait pas."""
    return None if selected else (text[:cursor], text[cursor:])
