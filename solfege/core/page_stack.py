"""Pages réunies avant la lecture d'une partition : photos prises ou choisies en plusieurs fois."""
from __future__ import annotations

import os
import shutil

from .i18n import tr
from .library import MAX_PHOTOS, PHOTOS, import_kind
from .omr_client import OmrError

THUMB_SIDE = 240  # px, plus grand côté d'une vignette


class PageStack:
    """Copies des photos dans ``folder``, dans l'ordre de lecture (``pages``)."""

    def __init__(self, folder: str):
        self.folder = folder
        self.pages: list[str] = []
        self._count = 0
        self.clear()

    def add(self, paths: list[str]) -> int:
        """Ajoute des photos à la suite ; renvoie le nombre de celles qui dépassent la limite.
        Lève ``OmrError`` si un fichier n'est pas une photo : rien n'est alors ajouté."""
        if import_kind(paths) != PHOTOS:
            raise OmrError(tr("Choisissez des photos (JPEG ou PNG), une par page."))
        kept = paths[:MAX_PHOTOS - len(self.pages)]
        os.makedirs(self.folder, exist_ok=True)
        for path in kept:
            self._count += 1
            self.pages.append(shutil.copyfile(
                path, os.path.join(self.folder, f"photo{self._count:03d}")))
        return len(paths) - len(kept)

    @property
    def full(self) -> bool:
        return len(self.pages) >= MAX_PHOTOS

    def move_up(self, page: str):
        i = self.pages.index(page)
        if i:
            self.pages[i - 1:i + 1] = [page, self.pages[i - 1]]

    def remove(self, page: str):
        self.pages.remove(page)
        for path in (page, page + ".png"):
            if os.path.exists(path):
                os.remove(path)

    def clear(self):
        self.pages = []
        shutil.rmtree(self.folder, ignore_errors=True)


def thumbnail(page: str) -> str | None:
    """Petite image d'une photo (PNG à côté d'elle), ou ``None``. Une photo entière prendrait
    des dizaines de Mo à l'écran."""
    target = page + ".png"
    if os.path.exists(target):
        return target
    try:
        import cv2
        image = cv2.imread(page, cv2.IMREAD_REDUCED_COLOR_8)  # suit l'orientation de la photo
        if image is None:
            return None
        scale = THUMB_SIDE / max(image.shape[:2])
        if scale < 1:
            image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        done, data = cv2.imencode(".png", image)
        if not done:
            return None
        with open(target + ".part", "wb") as f:
            f.write(data.tobytes())
        os.replace(target + ".part", target)
        return target
    except Exception:  # OpenCV absent d'un ancien APK, photo retirée entre-temps…
        return None
