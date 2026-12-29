"""Marges système (barre d'état, barre de navigation, encoche) et orientation sur Android.

Depuis Android 15, une appli qui cible l'API 35 est affichée « edge-to-edge » :
sa fenêtre passe sous la barre d'état et sous la barre de navigation. Il faut
donc décaler l'interface de la taille de ces barres, qui change avec
l'orientation (la barre de navigation peut passer sur le côté).
Ailleurs (desktop, Android < 15), aucune marge n'est nécessaire.
"""
from __future__ import annotations

import time

from kivy.clock import Clock
from kivy.core.window import Window
from kivy.logger import Logger
from kivy.utils import platform

from ..core.rotation import TurnWatcher

IS_ANDROID = platform == "android"
EDGE_TO_EDGE_API = 35

# WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS / _NAVIGATION_BARS
_LIGHT_BARS = 0x8 | 0x10
_TRANSIENT_BARS = 2  # WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE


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


def match_system_icons(dark: bool):
    """Icônes des barres système : claires en mode sombre, sombres sinon."""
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
                controller.setSystemBarsAppearance(0 if dark else _LIGHT_BARS, _LIGHT_BARS)

        apply()
    except Exception as exc:  # pragma: no cover
        Logger.warning(f"Affichage: couleur des barres système non modifiée ({exc})")


def hide_system_bars(hidden: bool):
    """Masque les barres d'Android (heure, navigation) ou les remet. Masquées, elles reviennent
    un instant quand on glisse depuis le bord. Sans effet sur desktop et avant Android 11."""
    if not IS_ANDROID:
        return
    try:
        if _sdk_int() < 30:
            return
        from android.runnable import run_on_ui_thread  # type: ignore
        from jnius import autoclass  # type: ignore

        bars = autoclass("android.view.WindowInsets$Type").systemBars()

        @run_on_ui_thread
        def apply():
            controller = _activity().getWindow().getInsetsController()
            if controller is None:
                return
            if hidden:
                controller.setSystemBarsBehavior(_TRANSIENT_BARS)
                controller.hide(bars)
            else:
                controller.show(bars)

        apply()
    except Exception as exc:  # pragma: no cover - dépend de l'appareil
        Logger.warning(f"Affichage: barres système non modifiées ({exc})")


# ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE / _SENSOR_PORTRAIT
_LANDSCAPE, _PORTRAIT = 6, 7
_ACCELEROMETER, _DELAY_UI = 1, 2  # Sensor.TYPE_ACCELEROMETER, SensorManager.SENSOR_DELAY_UI
_initial_orientation = None  # réglage d'origine, tant que l'orientation est imposée
_watch = None  # (gestionnaire de capteurs, écouteur) en attendant que le téléphone soit tourné


def _activity():
    from jnius import autoclass  # type: ignore

    return autoclass("org.kivy.android.PythonActivity").mActivity


def _set_orientation(value: int):
    from android.runnable import run_on_ui_thread  # type: ignore

    @run_on_ui_thread
    def apply():
        _activity().setRequestedOrientation(value)

    apply()


def rotate(landscape: bool):
    """Tourne l'écran sans attendre que le téléphone le soit (sans effet sur desktop).

    Une fois le téléphone tourné dans ce sens, l'écran le suit de nouveau tout seul. Si la
    rotation est bloquée dans Android, l'orientation choisie reste jusqu'à ``release_rotation``.
    """
    global _initial_orientation
    if not IS_ANDROID:
        return
    try:
        _stop_watch()
        if _initial_orientation is None:
            _initial_orientation = _activity().getRequestedOrientation()
        _set_orientation(_LANDSCAPE if landscape else _PORTRAIT)
        if _auto_rotation():
            _start_watch(landscape)
    except Exception as exc:  # pragma: no cover - dépend de l'appareil
        Logger.warning(f"Affichage: orientation non modifiée ({exc})")


def release_rotation():
    """Rend l'orientation au téléphone après ``rotate``."""
    global _initial_orientation
    if _initial_orientation is None:
        return
    try:
        _stop_watch()
        _set_orientation(_initial_orientation)
        _initial_orientation = None
    except Exception as exc:  # pragma: no cover
        Logger.warning(f"Affichage: orientation non rétablie ({exc})")


def _auto_rotation() -> bool:
    """Rotation automatique activée dans les réglages d'Android."""
    from jnius import autoclass  # type: ignore

    system = autoclass("android.provider.Settings$System")
    return system.getInt(_activity().getContentResolver(), "accelerometer_rotation", 0) == 1


def _start_watch(landscape: bool):
    """Appelle ``release_rotation`` quand le téléphone est tenu dans le sens demandé."""
    global _watch
    from jnius import PythonJavaClass, autoclass, cast, java_method  # type: ignore

    activity = _activity()
    turned = activity.getWindowManager().getDefaultDisplay().getRotation() % 2 == 1
    # Position normale de l'appareil : celle de l'écran, sauf s'il est tourné d'un quart.
    watcher = TurnWatcher(landscape, (Window.width > Window.height) != turned)

    class Listener(PythonJavaClass):
        __javainterfaces__ = ["android/hardware/SensorEventListener"]

        @java_method("(Landroid/hardware/SensorEvent;)V")
        def onSensorChanged(self, event):
            x, y = event.values[:2]
            if watcher.feed(x, y, time.monotonic()):
                Clock.schedule_once(lambda _dt: self._done())

        @java_method("(Landroid/hardware/Sensor;I)V")
        def onAccuracyChanged(self, sensor, accuracy):
            pass

        def _done(self):
            if _watch is not None and _watch[1] is self:  # pas de nouvel appui entre-temps
                release_rotation()

    context = autoclass("android.content.Context")
    manager = cast("android.hardware.SensorManager",
                   activity.getSystemService(context.SENSOR_SERVICE))
    sensor = manager.getDefaultSensor(_ACCELEROMETER)
    if sensor is None:
        return
    listener = Listener()
    _watch = (manager, listener)
    manager.registerListener(listener, sensor, _DELAY_UI)


def _stop_watch():
    global _watch
    if _watch is not None:
        manager, listener = _watch
        _watch = None
        manager.unregisterListener(listener)
