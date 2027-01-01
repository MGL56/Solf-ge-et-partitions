"""Messages à Claude en cours d'envoi : ils partent l'un après l'autre, pendant qu'on écrit la suite.

Chaque message quitte la barre de saisie pour un dossier à lui : elle est libre aussitôt, et rien ne se
perd si l'envoi échoue ou si l'appli se ferme. Une discussion pas encore créée sur GitHub a un numéro
provisoire, négatif ; les messages écrits à sa suite attendent le vrai."""
from __future__ import annotations

import os
import time
from dataclasses import dataclass

from .feedback import Draft


@dataclass
class Parcel:
    page: int  # discussion, ou numéro provisoire
    draft: Draft
    title: str
    body: str

    def shown(self) -> dict:
        """Message affiché dans la discussion, sans heure tant qu'il n'est pas parti."""
        return {"claude": False, "text": self.draft.text.strip(), "time": ""}


class Outbox:
    def __init__(self, folder: str):
        self.folder = folder
        self.parcels: list[Parcel] = []  # le premier est en train de partir
        self._last_page = 0

    def add(self, draft: Draft, version: str) -> Parcel:
        """Prend le message de ``draft``, qui se retrouve vide."""
        if draft.talk is None:
            self._last_page -= 1
        page = self._last_page if draft.talk is None else draft.talk
        title, body = draft.title(), draft.message(version)
        parcel = Parcel(page, draft.detach(os.path.join(self.folder, str(time.time_ns()))), title, body)
        self.parcels.append(parcel)
        return parcel

    def of(self, page) -> list[Parcel]:
        return [p for p in self.parcels if p.page == page]

    def sent(self, number: int):
        """Le premier est parti dans la discussion ``number`` : les suivants de la même page l'y suivent."""
        first = self.parcels.pop(0)
        for parcel in self.of(first.page):
            parcel.page = number
        first.draft.clear()

    def give_back(self, draft_of):
        """Après un échec, rend tout ce qui n'est pas parti. ``draft_of(numéro ou None)`` : message en
        préparation de cette discussion, ou nouveau message."""
        left, self.parcels = self.parcels, []
        for parcel in reversed(left):  # chacun se place devant ce qui le suit
            if parcel.draft.mark:  # un bouton de Claude : il suffit de le toucher à nouveau
                parcel.draft.clear()
            else:
                draft_of(parcel.page if parcel.page > 0 else None).absorb(parcel.draft)

    def recover(self, draft_of):
        """Au démarrage, rend les messages dont l'envoi a été interrompu."""
        names = sorted(os.listdir(self.folder), reverse=True) if os.path.isdir(self.folder) else []
        for name in names:
            draft = Draft(os.path.join(self.folder, name))
            draft_of(draft.talk if (draft.talk or 0) > 0 else None).absorb(draft)
