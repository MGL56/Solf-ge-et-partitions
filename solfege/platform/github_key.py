"""Clé d'accès GitHub collée dans les Réglages : gardée sur le téléphone, hors de toute sauvegarde."""
from __future__ import annotations

import os
import re

from kivy.utils import platform

FILE = "github.key"
# Formulaire de GitHub prérempli. Seul le choix des dépôts reste à faire à la main.
PAGE = ("https://github.com/settings/personal-access-tokens/new?name=Pianauta&target_name=MGL56"
        "&expires_in=366&contents=read&pull_requests=read&issues=write")


def _path() -> str:
    if platform == "android":
        from jnius import autoclass  # type: ignore

        # Dossier qu'Android exclut de la sauvegarde sur Google Drive.
        folder = autoclass("org.kivy.android.PythonActivity").mActivity.getNoBackupFilesDir()
        return os.path.join(folder.getAbsolutePath(), FILE)
    from kivy.app import App

    return os.path.join(App.get_running_app().data_dir, FILE)


def read() -> str:
    try:
        with open(_path(), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def clean(text: str) -> str:
    """La clé sans les espaces ni retours à la ligne d'un collage, ``""`` si ce n'en est pas une."""
    key = "".join(text.split())
    return key if re.fullmatch(r"(github_pat|ghp)_[A-Za-z0-9_]+", key) else ""


def save(key: str):
    descriptor = os.open(_path(), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with open(descriptor, "w", encoding="utf-8") as f:
        f.write(key)
