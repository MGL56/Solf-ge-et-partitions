"""Marges système (barre d'état, barre de navigation, encoche) et orientation sur Android.

Depuis Android 15, une appli qui cible l'API 35 est affichée « edge-to-edge » :
sa fenêtre passe sous la barre d'état et sous la barre de navigation. Il faut
donc décaler l'interface de la taille de ces barres, qui change avec
l'orientation (la barre de navigation peut passer sur le côté).
Ailleurs (desktop, Android < 15), aucune marge n'est nécessaire.
"""
from __future__ import annotations

from kivy.logger import Logger
from kivy.utils import platform

IS_ANDROID = platform == "android"
EDGE_TO_EDGE_API = 35

# WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS / _NAVIGATION_BARS
_LIGHT_BARS = 0x8 | 0x10


def _sdk_int() -> int:
    from jnius import autoclass  # type: ignore

    return autoclass("android.os.Build$VERSION").SDK_INT


def system_insets() -> tuple[int, int, int, int]:
    """Marges ``(gauche, haut, droite, bas)`` en pixels à laisser libres."""
    if not IS_ANDROID:
        return (0, 0, 0, 0)
    try:
        from jnius import autoclass  # type: ignore

        if _sdk_int() < EDGE_TO_EDGE_API:
            return (0, 0, 0, 0)  # la fenêtre s'arrête déjà aux barres système
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        insets = activity.getWindow().getDecorView().getRootWindowInsets()
        if insets is None:
            return (0, 0, 0, 0)
        types = autoclass("android.view.WindowInsets$Type")
        i = insets.getInsets(types.systemBars() | types.displayCutout())
        return (i.left, i.top, i.right, i.bottom)
    except Exception as exc:  # pragma: no cover - dépend de l'appareil
        Logger.warning(f"Affichage: marges système illisibles ({exc})")
        return (0, 0, 0, 0)


def use_dark_system_icons():
    """Icônes sombres dans les barres système (le fond de l'appli est clair)."""
    if not IS_ANDROID:
        return
    try:
        if _sdk_int() < 30:
            return
        from android.runnable import run_on_ui_thread  # type: ignore
        from jnius import autoclass  # type: ignore

        @run_on_ui_thread
        def apply():
            window = autoclass("org.kivy.android.PythonActivity").mActivity.getWindow()
            controller = window.getInsetsController()
            if controller is not None:
                controller.setSystemBarsAppearance(_LIGHT_BARS, _LIGHT_BARS)

        apply()
    except Exception as exc:  # pragma: no cover
        Logger.warning(f"Affichage: couleur des barres système non modifiée ({exc})")


# ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE / _SENSOR_PORTRAIT
_LANDSCAPE, _PORTRAIT = 6, 7
_initial_orientation = None  # réglage d'origine, tant que l'orientation est imposée


def _set_orientation(value: int):
    from android.runnable import run_on_ui_thread  # type: ignore
    from jnius import autoclass  # type: ignore

    @run_on_ui_thread
    def apply():
        autoclass("org.kivy.android.PythonActivity").mActivity.setRequestedOrientation(value)

    apply()


def rotate(landscape: bool):
    """Tourne l'écran, même si la rotation du téléphone est bloquée (sans effet sur desktop)."""
    global _initial_orientation
    if not IS_ANDROID:
        return
    try:
        if _initial_orientation is None:
            from jnius import autoclass  # type: ignore

            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            _initial_orientation = activity.getRequestedOrientation()
        _set_orientation(_LANDSCAPE if landscape else _PORTRAIT)
    except Exception as exc:  # pragma: no cover - dépend de l'appareil
        Logger.warning(f"Affichage: orientation non modifiée ({exc})")


def release_rotation():
    """Rend l'orientation au téléphone après ``rotate``."""
    global _initial_orientation
    if _initial_orientation is None:
        return
    try:
        _set_orientation(_initial_orientation)
        _initial_orientation = None
    except Exception as exc:  # pragma: no cover
        Logger.warning(f"Affichage: orientation non rétablie ({exc})")
