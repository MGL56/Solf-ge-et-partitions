"""Clavier d'Android : correction et suggestions, et place qu'il prend à l'écran."""
from __future__ import annotations

from kivy.logger import Logger
from kivy.utils import platform

# android.text.InputType
_KEYS_ONLY = 0  # TYPE_NULL, le choix de Kivy : touche par touche, sans suggestions
_TEXT = 0x1  # TYPE_CLASS_TEXT
_CAP_SENTENCES, _AUTO_CORRECT, _MULTI_LINE = 0x4000, 0x8000, 0x20000

_SDL = []  # classes Java, lues une seule fois


def set_correction(before: str | None, multiline: bool = False):
    """Le clavier ouvert repart du texte ``before``, placé avant le curseur, et le corrige.
    ``None`` : sans correction."""
    if platform != "android":
        return
    try:
        from jnius import autoclass  # type: ignore

        activity = autoclass("org.kivy.android.PythonActivity")
        kind = _TEXT | _CAP_SENTENCES | _AUTO_CORRECT | (_MULTI_LINE if multiline else 0)
        if before:
            from android.runnable import run_on_ui_thread  # type: ignore

            sdl = _sdl_classes()  # ici : plus sûr que dans le fil de l'interface
            run_on_ui_thread(_restart_with)(activity, sdl, kind, before)
            return
        # Le clavier ne redémarre que si le type change : on repasse toujours par _KEYS_ONLY.
        activity.changeKeyboard(_KEYS_ONLY)
        if before is not None:
            activity.changeKeyboard(kind)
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


def covered(window_height: int) -> int:
    """Pixels cachés par le clavier en bas de la fenêtre. Android ne déplace pas l'interface seul."""
    if platform != "android":
        return 0
    try:
        from jnius import autoclass  # type: ignore

        view = autoclass("org.kivy.android.PythonActivity").mActivity.getWindow().getDecorView()
        if autoclass("android.os.Build$VERSION").SDK_INT >= 30:
            insets = view.getRootWindowInsets()
            kind = autoclass("android.view.WindowInsets$Type").ime()
            if insets is None or not insets.isVisible(kind):
                return 0
            top = view.getHeight() - insets.getInsets(kind).bottom
        else:
            frame = autoclass("android.graphics.Rect")()
            view.getWindowVisibleDisplayFrame(frame)
            top = frame.bottom - frame.top
        return max(0, window_height - top)  # 0 si la fenêtre s'est déjà réduite
    except Exception as exc:  # pragma: no cover - dépend de l'appareil
        Logger.warning(f"Clavier: hauteur illisible ({exc})")
        return int(window_height * 0.42)
