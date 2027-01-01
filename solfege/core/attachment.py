"""Photos et fichiers du téléphone joints à un message pour Claude.

Une photo est réduite et refaite en JPEG, ce qui retire aussi le lieu où elle a été prise. Un fichier
part tel quel, avec son nom."""
from __future__ import annotations

import os
import re

PICTURES = ("jpg", "png")
SIDE = 1800  # pixels, plus grand côté d'une photo : une page de partition reste lisible
LIMIT = 3_000_000  # octets par message : GitHub accepte 80 commentaires par minute, de 45 000 octets
HUGE = 60_000_000  # octets : au-delà, le fichier n'est même pas lu
NAME = 80


def extension(name: str) -> str:
    found = re.search(r"\.([A-Za-z0-9]{1,8})$", name or "")
    return found[1].lower() if found else "bin"


def file_extension(name: str) -> str:
    """Pour un fichier qui n'est pas une image lisible, quel que soit son nom."""
    found = extension(name)
    return "bin" if found in PICTURES else found


def is_picture(path: str) -> bool:
    return extension(path) in PICTURES


def clean_name(name: str | None) -> str:
    """Nom affichable, sur une ligne, dont l'extension est gardée s'il est coupé."""
    name = " ".join((name or "").split()) or "Fichier"
    if len(name) <= NAME:
        return name
    end = name[-9:]
    return name[:NAME - len(end) - 1] + "…" + end


def size_text(path: str) -> str:
    try:
        size = os.path.getsize(path)
    except OSError:
        return ""
    return f"{size / 1e6:.1f} Mo".replace(".", ",") if size >= 1e6 else f"{max(1, round(size / 1000))} ko"


def _reduced(data: bytes) -> bytes | None:
    """JPEG à l'endroit et réduit ; ``None`` si OpenCV ne lit pas ce format ou n'est pas là."""
    try:
        import cv2
        import numpy as np

        image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        scale = min(1, SIDE / max(image.shape))
        if scale < 1:
            image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        return cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 82])[1].tobytes()
    except Exception:
        return None


def prepare(path: str, name: str, decode=lambda _path: None) -> tuple[str, bytes]:
    """Extension et contenu à envoyer. ``decode(chemin)`` : JPEG d'une photo qu'OpenCV ne lit pas
    (HEIC), ou ``None``. Lève ``OSError`` si le fichier est illisible."""
    with open(path, "rb") as f:
        data = f.read()
    photo = _reduced(data)
    if photo is None and (data[4:8] == b"ftyp" or data[8:12] == b"WEBP" or data.startswith((b"GIF8", b"BM"))):
        decoded = decode(path)
        photo = decoded and (_reduced(decoded) or decoded)
    if photo:
        return "jpg", photo
    if data.startswith(b"\x89PNG") or data.startswith(b"\xff\xd8"):  # sans OpenCV
        return "png" if data.startswith(b"\x89PNG") else "jpg", data
    return file_extension(name), data
