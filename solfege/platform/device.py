"""Réglages du téléphone utiles à l'appli."""
from __future__ import annotations

import os

from kivy.logger import Logger
from kivy.utils import platform


def language() -> str:
    """Langue du téléphone (``fr``, ``de``…), ou de la session sur ordinateur."""
    if platform != "android":
        return os.environ.get("LC_ALL") or os.environ.get("LANG") or ""
    try:
        from jnius import autoclass  # type: ignore

        return autoclass("java.util.Locale").getDefault().getLanguage()
    except Exception as exc:  # pragma: no cover - dépend de l'appareil
        Logger.warning(f"Langue du téléphone illisible ({exc})")
        return ""
