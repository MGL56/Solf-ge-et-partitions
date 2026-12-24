"""Garde la dernière erreur Python inattendue, pour proposer de l'envoyer.

Google Play ne voit que les plantages Java et natifs : une erreur Python ferme l'appli sans
laisser de trace. Rien n'est envoyé tout seul, c'est l'utilisateur qui partage le rapport.
"""
from __future__ import annotations

import json
import os
import sys
import threading
import traceback
from datetime import datetime
from typing import Callable, Optional

FILE = "crash.json"
MAX_TRACE = 6000  # la fin est la plus utile ; tient dans un e-mail


class CrashLog:
    def __init__(self, data_dir: str, describe: Callable[[], str] = lambda: ""):
        self.path = os.path.join(data_dir, FILE)
        self.describe = describe  # version, téléphone, écran affiché

    def install(self):
        """Écoute les erreurs du fil principal et des autres, sans changer leur effet."""
        previous, previous_thread = sys.excepthook, threading.excepthook

        def on_error(kind, exc, tb):
            self.record(kind, exc, tb, fatal=True)
            previous(kind, exc, tb)

        def on_thread_error(args):
            self.record(args.exc_type, args.exc_value, args.exc_traceback, fatal=False)
            previous_thread(args)

        sys.excepthook, threading.excepthook = on_error, on_thread_error

    def record(self, kind, exc, tb, fatal: bool):
        if not issubclass(kind, Exception):  # fermeture normale, Ctrl+C
            return
        try:
            context = self.describe()
        except Exception as failure:  # le rapport compte plus que son contexte
            context = f"(contexte indisponible : {failure})"
        report = {
            "date": datetime.now().strftime("%d/%m/%Y %H:%M"), "fatal": fatal, "context": context,
            "trace": "".join(traceback.format_exception(kind, exc, tb))[-MAX_TRACE:]}
        try:
            with open(self.path + ".tmp", "w", encoding="utf-8") as f:
                json.dump(report, f, ensure_ascii=False)
            os.replace(self.path + ".tmp", self.path)
        except OSError:  # mémoire pleine : l'erreur d'origine reste dans le journal
            pass

    def pending(self) -> Optional[dict]:
        try:
            with open(self.path, encoding="utf-8") as f:
                report = json.load(f)
            return report if isinstance(report, dict) and "trace" in report else None
        except (OSError, ValueError):
            return None

    def clear(self):
        try:
            os.remove(self.path)
        except OSError:
            pass


def as_text(report: dict) -> str:
    what = "Arrêt de l'appli" if report.get("fatal") else "Erreur en arrière-plan"
    return f"{what}, le {report.get('date')}\n{report.get('context')}\n\n{report['trace']}"
