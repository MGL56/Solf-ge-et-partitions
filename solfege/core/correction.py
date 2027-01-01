"""Quand laisser le clavier d'Android corriger ce qu'on écrit.

Le clavier corrige dans sa propre copie du texte, et l'appli n'en reçoit que des effacements et
des ajouts, appliqués là où est le curseur. Cette copie part vide à chaque ouverture du clavier.
La correction n'est donc sûre que si le champ était vide lui aussi, et si le curseur reste à la
fin : sinon elle modifierait le mauvais mot, et la touche d'effacement ne ferait plus rien.
"""


def can_correct(correcting: bool, length: int, cursor: int, selected: bool) -> bool:
    """``correcting`` : le clavier corrige déjà, et tout le texte du champ vient de lui."""
    return length == 0 or (correcting and cursor == length and not selected)
