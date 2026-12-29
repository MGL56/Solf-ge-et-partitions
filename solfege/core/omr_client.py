"""Client du serveur de conversion PDF → partition (voir ``omr_server/``).

Bibliothèque standard uniquement (``urllib``) : rien à empaqueter pour
Android à part ``certifi``, qui fournit les certificats racine pour HTTPS
(Android n'en expose pas à Python).
"""
from __future__ import annotations

import json
import os
import ssl
import uuid
from typing import Callable, Optional
from urllib import error, parse, request

from .i18n import tr


class OmrError(Exception):
    """Message lisible par l'utilisateur."""


def _ssl_context() -> ssl.SSLContext:
    try:
        import certifi  # type: ignore

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _unreachable(reason) -> str:
    return (tr("Serveur injoignable : vérifiez qu'il est allumé, son adresse (engrenage) et "
               "la connexion du téléphone ({reason})", reason=reason))


def normalize_url(url: str) -> str:
    url = (url or "").strip().rstrip("/")
    if url and "://" not in url:
        url = "https://" + url
    return url


PING_TIMEOUT = 10.0  # secondes : un serveur éteint doit se voir vite
SEND_TIMEOUT = 60.0  # secondes sans rien pouvoir envoyer ni recevoir


class _Upload:
    """Corps d'une requête, lu par morceaux pour annoncer l'avancement (0 → 1)."""

    def __init__(self, data: bytes, on_progress: Callable[[float], None]):
        self._view = memoryview(data)
        self._sent = 0
        self._on_progress = on_progress

    def read(self, size: int = -1) -> bytes:
        end = len(self._view) if size is None or size < 0 else self._sent + size
        chunk = self._view[self._sent:end].tobytes()
        self._on_progress(self._sent / max(1, len(self._view)))  # morceaux déjà partis
        self._sent += len(chunk)
        return chunk


class OmrClient:
    def __init__(self, base_url: str, token: str, timeout: float = 30.0):
        self.base_url = normalize_url(base_url)
        self.token = (token or "").strip()
        self.timeout = timeout
        if not self.base_url:
            raise OmrError(tr("Adresse du serveur de conversion non renseignée (Réglages)"))
        scheme = parse.urlparse(self.base_url).scheme
        if scheme not in ("http", "https"):
            raise OmrError(tr("L'adresse du serveur doit commencer par https://"))
        self._ctx = _ssl_context() if scheme == "https" else None

    # ---------------------------------------------------------------- HTTP
    def _open(self, method: str, path: str, body=None, content_type: Optional[str] = None,
              timeout: Optional[float] = None, length: Optional[int] = None):
        req = request.Request(self.base_url + path, data=body, method=method)
        req.add_header("Authorization", f"Bearer {self.token}")
        req.add_header("User-Agent", "lecture-de-notes")
        if content_type:
            req.add_header("Content-Type", content_type)
        if length is not None:
            req.add_header("Content-Length", str(length))
        try:
            return request.urlopen(req, timeout=timeout or self.timeout, context=self._ctx)
        except error.HTTPError as exc:
            raise OmrError(self._http_message(exc)) from exc
        except ssl.SSLError as exc:
            raise OmrError(tr("Connexion sécurisée impossible ({reason})", reason=exc.reason)) from exc
        except error.URLError as exc:
            raise OmrError(_unreachable(exc.reason)) from exc
        except (TimeoutError, OSError) as exc:
            raise OmrError(_unreachable(exc)) from exc

    @staticmethod
    def _http_message(exc: error.HTTPError) -> str:
        if exc.code == 401:
            return tr("Jeton d'accès refusé par le serveur")
        if exc.code == 404:
            return tr("Conversion introuvable sur le serveur (expirée ?)")
        try:
            detail = json.loads(exc.read().decode("utf-8")).get("detail")
            if isinstance(detail, str):
                return detail
        except (ValueError, AttributeError, OSError):
            pass
        return tr("Erreur du serveur ({code})", code=exc.code)

    def _json(self, method: str, path: str, **kw) -> dict:
        with self._open(method, path, **kw) as resp:
            try:
                return json.loads(resp.read().decode("utf-8"))
            except ValueError as exc:
                raise OmrError(tr("Réponse du serveur illisible")) from exc

    # ----------------------------------------------------------------- API
    def ping(self, timeout: Optional[float] = None) -> dict:
        return self._json("GET", "/v1/ping", timeout=timeout)

    def submit(self, path: str, filename: Optional[str] = None,
               content_type: str = "application/pdf", fields: Optional[dict] = None,
               on_progress: Callable[[float], None] = lambda _f: None) -> str:
        """Envoie un PDF (ou un MusicXML) ; renvoie l'identifiant du travail."""
        return self.submit_files([(path, filename or os.path.basename(path), content_type)],
                                 fields, on_progress)

    def submit_files(self, files: list, fields: Optional[dict] = None,
                     on_progress: Callable[[float], None] = lambda _f: None) -> str:
        """Envoie plusieurs fichiers ``[(chemin, nom, type), …]`` en un seul travail
        (photos d'une partition, une par page, dans l'ordre). ``on_progress`` reçoit la
        part déjà envoyée."""
        self.ping(PING_TIMEOUT)
        boundary = uuid.uuid4().hex
        parts = [
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'
            .encode("utf-8")
            for name, value in (fields or {}).items()]
        for path, filename, content_type in files:
            safe_name = ("".join(c for c in filename if c.isprintable() and c not in '"\\\r\n')
                         or "partition")
            with open(path, "rb") as f:
                data = f.read()
            parts.append((
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="file"; filename="{safe_name}"\r\n'
                f"Content-Type: {content_type}\r\n\r\n").encode("utf-8") + data + b"\r\n")
        body = b"".join(parts) + f"--{boundary}--\r\n".encode()
        result = self._json("POST", "/v1/jobs", body=_Upload(body, on_progress), length=len(body),
                            content_type=f"multipart/form-data; boundary={boundary}",
                            timeout=max(self.timeout, SEND_TIMEOUT))
        job_id = result.get("id")
        if not isinstance(job_id, str):
            raise OmrError(tr("Réponse du serveur illisible"))
        return job_id

    def status(self, job_id: str) -> dict:
        return self._json("GET", f"/v1/jobs/{parse.quote(job_id)}")

    def download(self, job_id: str, name: str, dest: str):
        tmp = dest + ".part"
        with self._open("GET", f"/v1/jobs/{parse.quote(job_id)}/files/{parse.quote(name)}",
                        timeout=max(self.timeout, 120)) as resp, open(tmp, "wb") as out:
            while chunk := resp.read(65536):
                out.write(chunk)
        os.replace(tmp, dest)

    def delete(self, job_id: str):
        try:
            self._open("DELETE", f"/v1/jobs/{parse.quote(job_id)}").close()
        except OmrError:
            pass  # le serveur efface de toute façon les vieux travaux
