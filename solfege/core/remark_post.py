"""Messages à Claude dans un dépôt GitHub privé, qu'il relit avec ``tools/remarques.py``.

Une issue par discussion, un commentaire par réponse. GitHub n'accepte pas d'image par son API : chaque capture est réduite, puis
écrite en base64 dans des commentaires. La clé n'a ainsi besoin que du droit d'écrire des issues,
et ne peut pas toucher au code."""
from __future__ import annotations

import base64
import json
import re
import time
from urllib import error, request

from .attachment import extension as extension_of
from .i18n import tr
from .omr_client import _ssl_context
from .talks import DELETED, FIRST_REPLY, SENDING, captures_mark

REPO = "MGL56/Pianauta-remarques"
API = f"https://api.github.com/repos/{REPO}/issues"
PART = 60000  # un commentaire est limité à 65 536 caractères
SENDS = re.compile(r"\n*<!-- envoi (\d+) -->")


class PostError(Exception):
    """Message lisible par l'utilisateur."""


def _call(method: str, url: str, key: str, data: dict | None = None):
    req = request.Request(url, None if data is None else json.dumps(data).encode(), method=method, headers={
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


def read(draft) -> list[tuple[str, bytes, str]]:
    """``(extension, contenu, nom)`` de ce qui est joint. Une capture est réduite ; une photo l'est déjà."""
    found = []
    for item, (path, name) in zip(draft.images, draft.attached()):
        with open(path, "rb") as f:
            data = f.read()
        found.append((extension_of(path), data, name) if item["name"] else (*shrink(data), ""))
    return found


def next_capture() -> int:
    """Numéro de la première capture d'un message qui n'ouvre pas la discussion."""
    return max(FIRST_REPLY, int(time.time()))


def _upload(key: str, issue: int, images: list[tuple], first: int) -> list[int]:
    for n, (extension, data, _name) in enumerate(images, first):
        for body in comments(n, extension, data):
            _call("POST", f"{API}/{issue}/comments", key, {"body": body})
    return list(range(first, first + len(images)))


def post(key: str, title: str, message: str, images: list[tuple]) -> int:
    """Ouvre une discussion et renvoie son numéro. ``images`` : voir ``read``. Bloquant, à lancer en arrière-plan, comme la suite."""
    body = message + captures_mark(range(1, len(images) + 1), [name for *_, name in images])
    number = int(_call("POST", API, key, {"title": SENDING, "body": body})["number"])
    _upload(key, number, images, 1)
    _call("PATCH", f"{API}/{number}", key, {"title": title})
    return number


def reply(key: str, number: int, message: str, images: list[tuple]):
    """Ajoute un message. Seule une modification de l'issue réveille Claude, pas un commentaire : son
    corps compte donc les envois. Les étiquettes retirées disent que Claude n'a pas encore lu."""
    body = _call("GET", f"{API}/{number}", key)["body"] or ""
    numbers = _upload(key, number, images, next_capture())
    _call("POST", f"{API}/{number}/comments", key, {"body": message + captures_mark(numbers, [name for *_, name in images])})
    found = SENDS.search(body)
    count = int(found[1]) + 1 if found else 2
    _call("PATCH", f"{API}/{number}", key, {
        "body": SENDS.sub("", body) + f"\n\n<!-- envoi {count} -->", "labels": [], "state": "open"})


def finish(key: str, number: int, delete=False) -> str:
    """Termine une discussion, ou la supprime : fermée et étiquetée, l'appli ne la montre plus. Ni le
    titre ni le corps ne changent, ce qui réveillerait Claude. Renvoie l'heure du changement."""
    change = {"state": "closed", **({"labels": [DELETED]} if delete else {})}
    return _call("PATCH", f"{API}/{number}", key, change)["updated_at"]


def fetch_talks(key: str) -> list[dict]:
    return _call("GET", f"{API}?state=all&sort=updated&per_page=100", key)


def fetch_comments(key: str, number: int, since: str = "") -> list[dict]:
    found, page = [], 1
    while True:
        part = _call("GET", f"{API}/{number}/comments?per_page=50&page={page}"
                     + (f"&since={since}" if since else ""), key)
        found += part
        if len(part) < 50:
            return found
        page += 1
