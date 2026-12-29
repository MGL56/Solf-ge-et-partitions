"""Morceaux libres de droits livrés avec l'appli (``assets/catalogue/``).

``catalogue.json`` décrit chaque morceau : niveau, titre, compositeur, tempo, provenance.
Ouvrir un morceau en met une copie dans la bibliothèque : il se travaille, se corrige et
se supprime ensuite comme une partition importée. Sa colonne ``origin`` permet de ne pas le
mélanger avec les partitions de l'utilisateur. Le dossier est produit par
``tools/build_catalogue.py``.
"""
from __future__ import annotations

import json
import os

from .i18n import Table
from .library import EXAMPLE, PIECE

LEVELS = Table({1: "Premiers pas", 2: "Débutant, à deux mains", 3: "Intermédiaire", 4: "Avancé"})
OPENED = "catalogue_scores"  # ancien réglage : morceau → partition, avant ``origin``
SORTED = "origins_set"  # réglage : ``sort_existing`` est passé


class Catalogue:
    def __init__(self, folder: str):
        self.folder = folder
        try:
            with open(os.path.join(folder, "catalogue.json"), encoding="utf-8") as f:
                self.pieces = json.load(f)
        except (OSError, ValueError):
            self.pieces = []

    def by_level(self) -> list[tuple[int, list[dict]]]:
        return [(level, [p for p in self.pieces if p["level"] == level]) for level in LEVELS]

    def path(self, piece: dict) -> str:
        return os.path.join(self.folder, piece["id"] + ".mxl")

    def in_library(self, library) -> dict[str, int]:
        """``{morceau: partition}`` des morceaux déjà ouverts et toujours présents."""
        return {row["origin"][len(PIECE):]: row["id"] for row in library.scores()
                if (row["origin"] or "").startswith(PIECE)}

    def open(self, library, piece: dict) -> int:
        """Identifiant de la partition du morceau, ajoutée à la bibliothèque si besoin."""
        score_id = self.in_library(library).get(piece["id"])
        if score_id is None:
            score_id = library.import_musicxml(self.path(piece), piece["title"])
            library.update(score_id, tempo=piece["tempo"], origin=PIECE + piece["id"])
        return score_id

    def sort_existing(self, library, examples_dir: str):
        """Note, une seule fois, l'origine des partitions fournies que l'utilisateur avait déjà
        (base créée avant la colonne ``origin``). Elles se reconnaissent à leur fichier."""
        storage = library.storage
        if storage.get(SORTED):
            return
        rows = {row["id"]: row for row in reversed(library.scores())}  # la plus ancienne d'abord
        opened = storage.get(OPENED) or {}
        for piece in self.pieces:
            row = rows.get(opened.get(piece["id"]))
            if row and _same_file(library, row, self.path(piece)):
                library.update(row["id"], origin=PIECE + piece["id"])
        for name in storage.get("examples_installed") or []:
            for row in rows.values():
                if _same_file(library, row, os.path.join(examples_dir, name, "score.mxl")):
                    library.update(row["id"], origin=EXAMPLE + name)
                    break
        storage.set(SORTED, True)


def _same_file(library, row: dict, source: str) -> bool:
    """La partition, ou sa version d'avant correction, est-elle le fichier ``source`` ?"""
    if not row["score_file"]:
        return False
    folder = library.folder(row["id"])
    for path in (os.path.join(folder, "original", row["score_file"]),
                 os.path.join(folder, row["score_file"])):
        try:
            with open(path, "rb") as a, open(source, "rb") as b:
                if a.read() == b.read():
                    return True
        except OSError:
            pass
    return False
