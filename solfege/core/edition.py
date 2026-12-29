"""Ce qui change entre l'APK et la version Play Store.

Google Play interdit de télécharger du code : la version Play Store est compilée sans
``launcher.py``, ``core/dev_code.py`` ni ``ui/dev_card.py`` (voir .github/android/compile.sh).
"""


def dev_code():
    """Mode test de l'appli installée, ``None`` sur ordinateur et dans la version Play Store."""
    try:
        from . import dev_code as module
    except ImportError:
        return None
    return module.current()
