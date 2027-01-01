"""Dépose les remarques dans un dépôt GitHub privé, que Claude relit avec ``tools/remarques.py``.

Une issue par envoi. GitHub n'accepte pas d'image par son API : chaque capture est réduite, puis
écrite en base64 dans des commentaires. La clé n'a ainsi besoin que du droit d'écrire des issues,
et ne peut pas toucher au code."""
from __future__ import annotations

import base64
import json
from urllib import error, request

from .i18n import tr
from .omr_client import _ssl_context

REPO = "MGL56/Pianauta-remarques"
API = f"https://api.github.com/repos/{REPO}/issues"
PART = 60000  # un commentaire est limité à 65 536 caractères
SENDING = "Envoi en cours"  # titre remplacé à la fin : il signale un envoi interrompu


class PostError(Exception):
    """Message lisible par l'utilisateur."""


def _call(method: str, url: str, key: str, data: dict) -> dict:
    req = request.Request(url, json.dumps(data).encode(), method=method, headers={
        "User-Agent": "lecture-de-notes", "Accept": "application/vnd.github+json",
        "Content-Type": "application/json"})
    req.add_unredirected_header("Authorization", f"Bearer {key}")
    try:
        with request.urlopen(req, timeout=30, context=_ssl_context()) as resp:
            return json.loads(resp.read())
    except error.HTTPError as exc:
        if exc.code == 401:
            raise PostError(tr("GitHub refuse la clé : elle est fausse ou a expiré.")) from exc
        if exc.code in (403, 404):
            raise PostError(tr("La clé n'a pas accès aux remarques : il lui faut le dépôt "
                               "Pianauta-remarques, avec « Issues » en écriture.")) from exc
        raise PostError(tr("Erreur de GitHub ({code}).", code=exc.code)) from exc
    except (OSError, ValueError) as exc:
        raise PostError(tr("GitHub injoignable ({reason}).", reason=getattr(exc, "reason", exc))) from exc


def shrink(png: bytes) -> tuple[str, bytes]:
    """Extension et contenu de la capture, réduite de moitié en JPEG si OpenCV est là."""
    try:
        import cv2
        import numpy as np

        image = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
        if max(image.shape) > 1400:
            image = cv2.resize(image, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
        return "jpg", cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes()
    except Exception:
        return "png", png


def comments(number: int, extension: str, data: bytes) -> list[str]:
    text = base64.b64encode(data).decode()
    parts = [text[i:i + PART] for i in range(0, len(text), PART)]
    return [f"capture {number} {i}/{len(parts)} {extension}\n```\n{part}\n```"
            for i, part in enumerate(parts, 1)]


def post(key: str, title: str, message: str, images: list[bytes]):
    """Bloquant, à lancer en arrière-plan."""
    number = int(_call("POST", API, key, {"title": SENDING, "body": message})["number"])
    for n, png in enumerate(images, 1):
        for body in comments(n, *shrink(png)):
            _call("POST", f"{API}/{number}/comments", key, {"body": body})
    _call("PATCH", f"{API}/{number}", key, {"title": title})
