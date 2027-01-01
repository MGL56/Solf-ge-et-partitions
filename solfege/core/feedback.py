"""Remarques notées en testant l'appli : une capture et un texte chacune, envoyées ensemble."""
from __future__ import annotations

import json
import os
import shutil
from typing import Optional

FILE = "remarques.json"


class Remarks:
    """Gardées dans un dossier, pour survivre à une fermeture de l'appli. Une fois envoyées, elles
    restent là pour un nouvel essai, jusqu'à la remarque suivante."""

    def __init__(self, folder: str):
        self.folder = folder
        self.items: list[dict] = []
        self.sent = False
        self.shared: list[str] = []  # copies faites pour l'envoi, à effacer ensuite
        try:
            with open(os.path.join(folder, FILE), encoding="utf-8") as f:
                data = json.load(f)
            self.items = [i for i in data["items"] if os.path.exists(self.path(i))]
            self.sent, self.shared = bool(data["sent"]), list(data["shared"])
        except (OSError, ValueError, KeyError, TypeError):
            pass

    def path(self, item: dict) -> str:
        return os.path.join(self.folder, item["image"])

    @property
    def waiting(self) -> int:
        """Nombre de remarques pas encore envoyées."""
        return 0 if self.sent else len(self.items)

    def new_image(self) -> str:
        """Chemin de la capture à écrire avant ``add``."""
        os.makedirs(self.folder, exist_ok=True)
        number = max((int(i["image"].split(".")[0]) for i in self.items), default=0) + 1
        return os.path.join(self.folder, f"{number}.png")

    def add(self, image: str, screen: str, text: str):
        self.items.append({"image": os.path.basename(image), "screen": screen, "text": text.strip()})
        self._save()

    def mark_sent(self, shared: Optional[list[str]] = None):
        self.sent = True
        self.shared += shared or []
        self._save()

    def clear(self) -> list[str]:
        """Efface tout. Renvoie les copies faites pour l'envoi."""
        shared, self.items, self.sent, self.shared = self.shared, [], False, []
        shutil.rmtree(self.folder, ignore_errors=True)
        return shared

    def title(self, number: int) -> str:
        item = self.items[number - 1]
        return f"{number}. Écran « {item['screen']} »" + (f" : {item['text']}" if item["text"] else "")

    def message(self, version: str) -> str:
        lines = [self.title(n) for n in range(1, len(self.items) + 1)]
        return "\n\n".join(["Remarques sur l'appli, une capture pour chacune, dans l'ordre :", *lines,
                            version])

    def _save(self):
        os.makedirs(self.folder, exist_ok=True)
        path = os.path.join(self.folder, FILE)
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"items": self.items, "sent": self.sent, "shared": self.shared}, f,
                      ensure_ascii=False)
        os.replace(path + ".tmp", path)
