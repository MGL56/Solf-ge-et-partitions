"""Message en préparation pour Claude : un texte et plusieurs captures, gardés sur le téléphone.

La réserve de captures est aussi un ``Draft``, sans texte ni envoi."""
from __future__ import annotations

import json
import os
import shutil
from typing import Optional

FILE = "remarques.json"
DETAILS = "<!-- détails -->"  # la suite est pour Claude : l'appli ne l'affiche pas
TITLE = 60


class Draft:
    """Dans un dossier, pour survivre à une fermeture de l'appli. ``talk`` : numéro de la discussion
    à laquelle il répond, ou ``None`` pour une nouvelle."""

    def __init__(self, folder: str, talk: Optional[int] = None):
        self.folder, self._talk = folder, talk
        self.mark = ""  # bouton de Claude touché, lu par l'appli et par ``tools/remarques.py``
        self._reset()
        try:
            with open(os.path.join(folder, FILE), encoding="utf-8") as f:
                data = json.load(f)
            items = data.get("items")
            if items is None:
                self.text, self.talk, items = str(data["text"]), data["talk"], data["images"]
            elif data.get("sent"):  # ancien format, déjà envoyé
                items = []
            else:  # ancien format : un texte par capture
                self.text = "\n".join(i["text"] for i in items if i["text"])
            self.images = [{"image": i["image"], "screen": i["screen"], "version": i.get("version", "")}
                           for i in items if os.path.exists(self.path(i))]
            self.shared = list(data["shared"])
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass

    def _reset(self):
        self.images: list[dict] = []
        self.text = ""
        self.talk = self._talk
        self.shared: list[str] = []  # copies dans la galerie, à effacer au message suivant

    @property
    def empty(self) -> bool:
        return not self.images and not self.text.strip()

    def path(self, item: dict) -> str:
        return os.path.join(self.folder, item["image"])

    def paths(self) -> list[str]:
        return [self.path(i) for i in self.images]

    def new_image(self) -> str:
        """Chemin de la capture à écrire avant ``add``."""
        return self._free_image([])

    def _free_image(self, others: list[dict]) -> str:
        os.makedirs(self.folder, exist_ok=True)
        number = max((int(i["image"].split(".")[0]) for i in self.images + others), default=0) + 1
        return os.path.join(self.folder, f"{number}.png")

    def add(self, image: str, screen: str, version: str):
        self.images.append({"image": os.path.basename(image), "screen": screen, "version": version})
        self.save()

    def remove(self, index: int):
        path = self.path(self.images.pop(index))
        if os.path.exists(path):
            os.remove(path)
        self.save()

    def move(self, index: int, other: "Draft"):
        """Passe une capture à ``other`` : de la réserve à un message, ou l'inverse."""
        item, image = self.images[index], other.new_image()
        os.replace(self.path(item), image)
        del self.images[index]
        other.images.append({**item, "image": os.path.basename(image)})
        other.save()
        self.save()

    def detach(self, folder: str) -> "Draft":
        """Passe tout le message dans ``folder``, pour l'envoyer. Celui-ci est vide, prêt pour la suite."""
        if os.path.isdir(self.folder):
            os.makedirs(os.path.dirname(folder), exist_ok=True)
            os.replace(self.folder, folder)
        gone = Draft(folder, self.talk)
        gone.text, gone.images, gone.mark, gone.shared = self.text, self.images, self.mark, []
        if not gone.mark:
            gone.save()
        self.clear()
        return gone

    def absorb(self, other: "Draft"):
        """Reprend un message qui n'est pas parti, devant ce qui a été écrit depuis."""
        mine, self.images = self.images, []
        for item in other.images:
            image = self._free_image(mine)
            os.replace(other.path(item), image)
            self.images.append({**item, "image": os.path.basename(image)})
        self.images += mine
        self.text = "\n\n".join(t for t in (other.text.strip(), self.text.strip()) if t)
        if not self.empty:
            self.save()
        other.clear()

    def rename(self, folder: str, talk: int):
        """La discussion de cette réponse a maintenant son vrai numéro."""
        if os.path.isdir(self.folder):
            shutil.rmtree(folder, ignore_errors=True)
            os.replace(self.folder, folder)
        self.folder, self._talk, self.talk = folder, talk, talk
        if not self.empty:
            self.save()

    def clear(self, shared: Optional[list[str]] = None):
        """Efface le message. ``shared`` : copies de la galerie à retenir, pour les effacer plus tard."""
        kept = self.shared + (shared or [])
        shutil.rmtree(self.folder, ignore_errors=True)
        self._reset()
        self.shared = kept
        if kept:
            self.save()

    def title(self) -> str:
        line = next(iter(self.text.strip().splitlines()), "")
        if not line:
            return f"Écran « {self.images[0]['screen']} »" if self.images else "Message"
        return line if len(line) <= TITLE else line[:TITLE - 1].rstrip() + "…"

    def message(self, version: str) -> str:
        """Texte, puis l'écran et la version de chaque capture : le code a pu changer entre deux."""
        lines = [f"Capture {n} : écran « {i['screen']} »" + (f", {i['version']}" if i["version"] else "")
                 for n, i in enumerate(self.images, 1)]
        return "\n".join([self.text.strip(), "", DETAILS, *lines, f"Envoyé depuis : {version}", self.mark]).strip()

    def save(self):
        os.makedirs(self.folder, exist_ok=True)
        path = os.path.join(self.folder, FILE)
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"images": self.images, "text": self.text, "talk": self.talk,
                       "shared": self.shared}, f, ensure_ascii=False)
        os.replace(path + ".tmp", path)
