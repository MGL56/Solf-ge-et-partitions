"""Clavier d'Android : correction et suggestions, et place qu'il prend à l'écran."""
from __future__ import annotations

from kivy.logger import Logger
from kivy.utils import platform

# android.text.InputType
_KEYS_ONLY = 0  # TYPE_NULL, le choix de Kivy : touche par touche, sans suggestions
_TEXT = 0x1  # TYPE_CLASS_TEXT
_CAP_SENTENCES, _AUTO_CORRECT, _MULTI_LINE = 0x4000, 0x8000, 0x20000


def set_correction(on: bool, multiline: bool = False):
    """Le clavier ouvert repart d'un texte vide, avec ou sans correction."""
    if platform != "android":
        return
    try:
        from jnius import autoclass  # type: ignore

        activity = autoclass("org.kivy.android.PythonActivity")
        # Le clavier ne redémarre que si le type change : on repasse toujours par _KEYS_ONLY.
        activity.changeKeyboard(_KEYS_ONLY)
        if on:
            activity.changeKeyboard(_TEXT | _CAP_SENTENCES | _AUTO_CORRECT
                                    | (_MULTI_LINE if multiline else 0))
    except Exception as exc:  # pragma: no cover - dépend de l'appareil
        Logger.warning(f"Clavier: correction impossible à régler ({exc})")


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
