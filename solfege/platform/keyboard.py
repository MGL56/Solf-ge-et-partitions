"""Clavier d'Android : correction et suggestions, et place qu'il prend à l'écran."""
from __future__ import annotations

import time

from kivy.logger import Logger
from kivy.utils import platform

from ..core.correction import SUGGESTIONS
from ..core.keyboard_room import KeyboardRoom, hidden_by

# android.text.InputType
_KEYS_ONLY = 0  # TYPE_NULL, le choix de Kivy : touche par touche, sans suggestions

_EDGE_TO_EDGE = 35  # Android 15 : la fenêtre occupe tout l'écran
_ADJUST_RESIZE = 0x10  # WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE
_HARD_KEYBOARD_OPEN = 1  # Configuration.HARDKEYBOARDHIDDEN_NO

room = KeyboardRoom()
_SDL = []  # classes Java, lues une seule fois


def set_correction(before: str | None):
    """Le clavier ouvert repart du texte ``before``, placé avant le curseur, et propose
    des mots. ``None`` : sans suggestions."""
    if platform != "android":
        return
    try:
        from jnius import autoclass  # type: ignore

        activity = autoclass("org.kivy.android.PythonActivity")
        if before:
            from android.runnable import run_on_ui_thread  # type: ignore

            sdl = _sdl_classes()  # ici : plus sûr que dans le fil de l'interface
            run_on_ui_thread(_restart_with)(activity, sdl, SUGGESTIONS, before)
            return
        # Le clavier ne redémarre que si le type change : on repasse toujours par _KEYS_ONLY.
        activity.changeKeyboard(_KEYS_ONLY)
        if before is not None:
            activity.changeKeyboard(SUGGESTIONS)
    except Exception as exc:  # pragma: no cover - dépend de l'appareil
        Logger.warning(f"Clavier: correction impossible à régler ({exc})")


def _sdl_classes():
    """Classes de SDL, décrites à la main : ``autoclass`` lirait toutes les méthodes de ``View``."""
    from jnius import JavaClass, JavaField, JavaStaticField, MetaJavaClass, autoclass  # type: ignore

    if not _SDL:
        class DummyEdit(JavaClass, metaclass=MetaJavaClass):
            __javaclass__ = "org/libsdl/app/DummyEdit"
            ic = JavaField("Landroid/view/inputmethod/InputConnection;")

        class SDLActivity(JavaClass, metaclass=MetaJavaClass):
            __javaclass__ = "org/libsdl/app/SDLActivity"
            mTextEdit = JavaStaticField("Lorg/libsdl/app/DummyEdit;")

        connection = "org.libsdl.app.SDLInputConnection"
        autoclass("java.lang.StringBuilder")
        autoclass(connection)
        autoclass("android.text.Editable")
        _SDL.extend((SDLActivity, connection, autoclass("android.text.Selection")))
    return _SDL


def _restart_with(activity, sdl, kind, before):
    """Redémarre le clavier et lui donne ``before``, dans le fil de l'interface : il ne lit le texte
    qu'ensuite. Sans correction si c'est impossible : il effacerait mal."""
    from jnius import autoclass, cast  # type: ignore

    activity.changeKeyboard(_KEYS_ONLY)
    try:
        sdl_activity, name, selection = sdl
        old = cast(name, sdl_activity.mTextEdit.ic)
        activity.changeKeyboard(kind)
        connection = cast(name, sdl_activity.mTextEdit.ic)
        if connection.equals(old):
            raise RuntimeError("clavier pas encore prêt")
        text = connection.getEditable()
        text.append(cast("java.lang.CharSequence", autoclass("java.lang.StringBuilder")(before)))
        if text.toString() != before:
            raise RuntimeError("texte mal copié")
        selection.setSelection(text, text.length())
        connection.mCommittedText = before  # ce que SDL croit déjà transmis à l'appli
    except Exception as exc:
        Logger.warning(f"Clavier: texte impossible à donner ({exc})")
        activity.changeKeyboard(_KEYS_ONLY)


def prepare():
    """Demande à Android de donner la hauteur du clavier. À partir d'Android 15 seulement : avant, il
    réduirait toute la fenêtre."""
    if platform != "android":
        return
    try:
        from android.runnable import run_on_ui_thread  # type: ignore
        from jnius import autoclass  # type: ignore

        if autoclass("android.os.Build$VERSION").SDK_INT < _EDGE_TO_EDGE:
            return
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        run_on_ui_thread(lambda: activity.getWindow().setSoftInputMode(_ADJUST_RESIZE))()
    except Exception as exc:  # pragma: no cover - dépend de l'appareil
        Logger.warning(f"Clavier: mode de la fenêtre non modifié ({exc})")


def stay_open(window):
    """Kivy désactive le champ dès que SDL dit le clavier fermé : on le vérifie avant d'y croire."""
    if platform != "android":
        return
    check = window._check_keyboard_shown

    def checked(dt):
        if window._sdl_keyboard is None:
            return False
        shown = window._win.is_keyboard_shown()
        if room.closed(shown, 0 if shown else _measure(window.height)[0]):
            return check(dt)

    window._check_keyboard_shown = checked


def covered(writing: bool, width: int, height: int) -> int:
    """Pixels cachés par le clavier en bas de la fenêtre. Android ne déplace pas l'interface seul."""
    if platform != "android":
        return 0
    hidden, nothing = _measure(height)  # même sans champ actif : le clavier peut rester affiché
    return room.height(writing, hidden, width, height, time.monotonic(), nothing)


def _measure(window_height):
    """Hauteur donnée par Android (0 si inconnue), et si rien n'est à libérer : vrai clavier branché,
    ou fenêtre déjà réduite."""
    try:
        from jnius import autoclass  # type: ignore

        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        view = activity.getWindow().getDecorView()
        shrunk = bottom = 0
        frame = autoclass("android.graphics.Rect")()
        view.getWindowVisibleDisplayFrame(frame)
        if autoclass("android.os.Build$VERSION").SDK_INT >= _EDGE_TO_EDGE:
            insets = view.getRootWindowInsets()
            kind = autoclass("android.view.WindowInsets$Type").ime()
            bottom = insets.getInsets(kind).bottom if insets is not None else 0
            shrunk = max(0, view.getHeight() - window_height)
            hidden = hidden_by(window_height, bottom - shrunk, frame.bottom)
        else:  # la fenêtre commence sous la barre d'état
            hidden = hidden_by(window_height, 0, frame.bottom - frame.top)
        if bottom > 0 or room.writing:
            room.raw = f"ime {bottom}, visible {frame.top}-{frame.bottom}, fenêtre {window_height}/{view.getHeight()}"
        config = activity.getResources().getConfiguration()
        return hidden, shrunk > window_height * 0.15 or config.hardKeyboardHidden == _HARD_KEYBOARD_OPEN
    except Exception as exc:  # pragma: no cover - dépend de l'appareil
        Logger.warning(f"Clavier: hauteur illisible ({exc})")
        return 0, False
