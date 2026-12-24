"""Morceaux libres de droits livrés avec l'appli (``assets/catalogue/``).

``catalogue.json`` décrit chaque morceau : niveau, titre, compositeur, tempo, provenance.
Ouvrir un morceau en met une copie dans la bibliothèque : il se travaille, se corrige et
se supprime ensuite comme une partition importée. Le dossier est produit par
``tools/build_catalogue.py``.
"""
from __future__ import annotations

import json
import os

LEVELS = {1: "Premiers pas", 2: "Débutant, à deux mains", 3: "Intermédiaire", 4: "Avancé"}
OPENED = "catalogue_scores"  # réglage : morceau → partition de la bibliothèque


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
        known = {row["id"] for row in library.scores()}
        opened = library.storage.get(OPENED) or {}
        return {key: score_id for key, score_id in opened.items() if score_id in known}

    def open(self, library, piece: dict) -> int:
        """Identifiant de la partition du morceau, ajoutée à la bibliothèque si besoin."""
        opened = self.in_library(library)
        if piece["id"] not in opened:
            score_id = library.import_musicxml(self.path(piece), piece["title"])
            library.update(score_id, tempo=piece["tempo"])
            opened[piece["id"]] = score_id
            library.storage.set(OPENED, opened)
        return opened[piece["id"]]
