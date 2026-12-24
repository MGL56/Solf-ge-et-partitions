"""Mode test sur Android : redémarrer l'appli et ouvrir une page dans le navigateur."""
from __future__ import annotations

from kivy.logger import Logger
from kivy.utils import platform

IS_ANDROID = platform == "android"


def _activity():
    from jnius import autoclass  # type: ignore

    return autoclass("org.kivy.android.PythonActivity").mActivity


def restart() -> bool:
    """Ferme et rouvre l'appli. Renvoie faux si c'est à l'utilisateur de le faire."""
    if not IS_ANDROID:
        return False
    try:
        from jnius import autoclass  # type: ignore

        activity = _activity()
        launch = activity.getPackageManager().getLaunchIntentForPackage(activity.getPackageName())
        intent = autoclass("android.content.Intent").makeRestartActivityTask(launch.getComponent())
        activity.startActivity(intent)
        autoclass("java.lang.Runtime").getRuntime().exit(0)
        return True
    except Exception as exc:
        Logger.warning(f"Mode test : redémarrage impossible ({exc})")
        return False


def open_page(url: str) -> bool:
    try:
        if not IS_ANDROID:
            import webbrowser

            return webbrowser.open(url)
        from jnius import autoclass  # type: ignore

        intent_class = autoclass("android.content.Intent")
        uri = autoclass("android.net.Uri").parse(url)
        _activity().startActivity(intent_class(intent_class.ACTION_VIEW, uri))
        return True
    except Exception as exc:
        Logger.warning(f"Mode test : page impossible à ouvrir ({exc})")
        return False
