"""Ce qui change entre l'APK et la version Play Store.

Google Play interdit de télécharger du code : la version Play Store est compilée sans
``launcher.py``, ``core/dev_code.py`` ni ``ui/dev_card.py`` (voir .github/android/compile.sh).
Le serveur de conversion n'y est pas proposé non plus : le téléphone lit les photos lui-même.
"""
PRIVACY_URL = "https://mgl56.github.io/Solf-ge-et-partitions/confidentialite/"


def _dev_module():
    try:
        from . import dev_code as module
    except ImportError:
        return None
    return module


def play_store() -> bool:
    return _dev_module() is None


def dev_code():
    """Mode test de l'appli installée, ``None`` sur ordinateur et dans la version Play Store."""
    module = _dev_module()
    return module.current() if module else None


def privacy_url(language: str) -> str:
    """Politique de confidentialité, en français ou en anglais."""
    return PRIVACY_URL + ("" if language == "fr" else "#en")
