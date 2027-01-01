"""Champ de texte d'Android, pour écrire à Claude.

Le champ de Kivy est relié au clavier par SDL : il faut deviner la hauteur du clavier, et lui redonner
le texte à chaque déplacement du curseur. Ici, le champ et sa fenêtre sont ceux d'Android : il les pose
lui-même au-dessus du clavier, affiche le texte, propose des mots et souligne les fautes.

Les classes Java sont lues dans le fil de Kivy, et la fenêtre est construite dans celui d'Android."""
from __future__ import annotations

from dataclasses import dataclass

from kivy.clock import Clock
from kivy.logger import Logger
from kivy.utils import platform

from ..core.correction import SUGGESTIONS

_MULTI_LINE = 0x20000  # InputType.TYPE_TEXT_FLAG_MULTI_LINE
# EditorInfo : pas de plein écran en paysage, et Entrée va à la ligne au lieu d'envoyer.
_IME_OPTIONS = 0x10000000 | 0x40000000 | 1
_RESIZE, _SHOW_KEYBOARD = 0x10, 0x5  # WindowManager.LayoutParams.SOFT_INPUT_...
_DIM_BEHIND = 0x2  # WindowManager.LayoutParams.FLAG_DIM_BEHIND
_BOTTOM = 80  # Gravity.BOTTOM
_FILL, _WRAP = -1, -2
_THEME = 0x1030134  # android.R.style.Theme_DeviceDefault_Light_Dialog_NoActionBar
_LINES = 6
_CENTER = 17  # Gravity.CENTER
_SP = 2  # TypedValue.COMPLEX_UNIT_SP
SEND, JOIN = "send", "join"  # bouton qui a fermé la fenêtre
PATIENCE = 3  # secondes laissées à la fenêtre pour s'ouvrir

_failed = ""  # pourquoi la fenêtre n'a pas pu s'ouvrir : on garde alors le champ de Kivy
_used = False
_listeners = {}
_widgets = {}


@dataclass
class Look:
    """Apparence de la barre : couleurs de Kivy, icônes de la police ``font``, tailles en dp."""

    page: tuple  # autour de la barre
    field: tuple
    border: tuple
    ink: tuple
    faint: tuple
    accent: tuple
    on_accent: tuple
    join: tuple  # icône de gauche
    font: str
    join_icon: str
    send_icon: str
    dp: float  # pixels par dp
    side: int  # boutons, et hauteur d'une ligne


def available() -> bool:
    return platform == "android" and not _failed


def state() -> str:
    """Pour les messages du mode test : quel champ a servi à écrire."""
    return f"champ Kivy ({_failed})" if _failed else "champ Android" if _used else ""


def _argb(color) -> int:
    """Couleur de Kivy en entier Java signé."""
    red, green, blue = (round(part * 255) for part in color[:3])
    value = 0xFF000000 | red << 16 | green << 8 | blue
    return value - (1 << 32)


def _listener_classes():
    from jnius import PythonJavaClass, java_method  # type: ignore

    if not _listeners:
        class Click(PythonJavaClass):
            __javainterfaces__ = ["android/view/View$OnClickListener"]

            def __init__(self, action):
                super().__init__()
                self.action = action

            @java_method("(Landroid/view/View;)V")
            def onClick(self, _view):
                self.action()

        class Dismiss(PythonJavaClass):
            __javainterfaces__ = ["android/content/DialogInterface$OnDismissListener"]

            def __init__(self, action):
                super().__init__()
                self.action = action

            @java_method("(Landroid/content/DialogInterface;)V")
            def onDismiss(self, _dialog):
                self.action()

        _listeners.update(click=Click, dismiss=Dismiss)
    return _listeners["click"], _listeners["dismiss"]


def _widget_classes():
    """Classes d'Android, décrites à la main : ``autoclass`` lirait les milliers de méthodes de ``View``
    et ``TextView``, et la fenêtre mettrait des secondes à s'ouvrir."""
    from jnius import JavaClass, JavaMethod, JavaStaticMethod, MetaJavaClass, autoclass  # type: ignore

    if not _widgets:
        context = "(Landroid/content/Context;)V"

        class EditText(JavaClass, metaclass=MetaJavaClass):
            __javaclass__ = "android/widget/EditText"
            __javaconstructor__ = [(context, False)]
            setInputType = JavaMethod("(I)V")
            setRawInputType = JavaMethod("(I)V")
            setImeOptions = JavaMethod("(I)V")
            setMaxLines = JavaMethod("(I)V")
            setTextColor = JavaMethod("(I)V")
            setHintTextColor = JavaMethod("(I)V")
            setHint = JavaMethod("(Ljava/lang/CharSequence;)V")
            append = JavaMethod("(Ljava/lang/CharSequence;)V")
            getText = JavaMethod("()Landroid/text/Editable;")
            requestFocus = JavaMethod("()Z")
            setBackground = JavaMethod("(Landroid/graphics/drawable/Drawable;)V")
            setPadding = JavaMethod("(IIII)V")
            setMinimumHeight = JavaMethod("(I)V")
            setTextSize = JavaMethod("(IF)V")
            setTextCursorDrawable = JavaMethod("(Landroid/graphics/drawable/Drawable;)V")

        class Button(JavaClass, metaclass=MetaJavaClass):
            __javaclass__ = "android/widget/Button"
            __javaconstructor__ = [(context, False)]
            setText = JavaMethod("(Ljava/lang/CharSequence;)V")
            setTextColor = JavaMethod("(I)V")
            setBackground = JavaMethod("(Landroid/graphics/drawable/Drawable;)V")
            setContentDescription = JavaMethod("(Ljava/lang/CharSequence;)V")
            setGravity = JavaMethod("(I)V")
            setPadding = JavaMethod("(IIII)V")
            setTextSize = JavaMethod("(IF)V")
            setTypeface = JavaMethod("(Landroid/graphics/Typeface;)V")
            setIncludeFontPadding = JavaMethod("(Z)V")
            setAllCaps = JavaMethod("(Z)V")
            setStateListAnimator = JavaMethod("(Landroid/animation/StateListAnimator;)V")
            setOnClickListener = JavaMethod("(Landroid/view/View$OnClickListener;)V")

        class Row(JavaClass, metaclass=MetaJavaClass):
            __javaclass__ = "android/widget/LinearLayout"
            __javaconstructor__ = [(context, False)]
            setGravity = JavaMethod("(I)V")
            setBaselineAligned = JavaMethod("(Z)V")
            setPadding = JavaMethod("(IIII)V")
            setBackground = JavaMethod("(Landroid/graphics/drawable/Drawable;)V")
            setBackgroundColor = JavaMethod("(I)V")
            setClickable = JavaMethod("(Z)V")
            setFitsSystemWindows = JavaMethod("(Z)V")
            setOnClickListener = JavaMethod("(Landroid/view/View$OnClickListener;)V")
            addView = JavaMethod("(Landroid/view/View;Landroid/view/ViewGroup$LayoutParams;)V")
            getLocationOnScreen = JavaMethod("([I)V")

        class Params(JavaClass, metaclass=MetaJavaClass):
            __javaclass__ = "android/widget/LinearLayout$LayoutParams"
            __javaconstructor__ = [("(IIF)V", False)]

        class Dialog(JavaClass, metaclass=MetaJavaClass):
            __javaclass__ = "android/app/Dialog"
            __javaconstructor__ = [("(Landroid/content/Context;I)V", False)]
            setContentView = JavaMethod("(Landroid/view/View;)V")
            getWindow = JavaMethod("()Landroid/view/Window;")
            setOnDismissListener = JavaMethod("(Landroid/content/DialogInterface$OnDismissListener;)V")
            show = JavaMethod("()V")
            dismiss = JavaMethod("()V")

        class Paint(JavaClass, metaclass=MetaJavaClass):
            __javaclass__ = "android/graphics/drawable/ColorDrawable"
            __javaconstructor__ = [("(I)V", False)]

        class Shape(JavaClass, metaclass=MetaJavaClass):
            __javaclass__ = "android/graphics/drawable/GradientDrawable"
            __javaconstructor__ = [("()V", False)]
            setColor = JavaMethod("(I)V")
            setCornerRadius = JavaMethod("(F)V")
            setSize = JavaMethod("(II)V")
            setStroke = JavaMethod("(II)V")

        class Typeface(JavaClass, metaclass=MetaJavaClass):
            __javaclass__ = "android/graphics/Typeface"
            createFromFile = JavaStaticMethod("(Ljava/lang/String;)Landroid/graphics/Typeface;")

        # Rendues par les méthodes ci-dessus : lues ici plutôt que dans le fil d'Android.
        autoclass("android.view.Window")
        autoclass("android.text.Editable")
        _widgets.update(edit=EditText, button=Button, row=Row, params=Params, dialog=Dialog, paint=Paint,
                        shape=Shape, typeface=Typeface)
    return _widgets.values()


class NativeText:
    """Barre de saisie en bas de l'écran. ``on_close(texte, action)`` est appelé une fois, dans le
    fil de Kivy, avec ``SEND``, ``JOIN`` ou ``""`` ; ``on_failure()`` si elle ne s'ouvre pas."""

    def __init__(self, text, hint, labels, look, on_close, on_failure):
        self.on_close, self.on_failure = on_close, on_failure
        self._text, self._action = text, ""
        self._dialog = self._edit = self._row = None
        self._over = False
        self._shown = False
        try:
            self._open(text, hint, labels, look)
        except Exception as exc:  # pragma: no cover - dépend de l'appareil
            self._fail(exc)
        else:
            Clock.schedule_once(self._check, PATIENCE)

    def _open(self, text, hint, labels, look):
        from android.runnable import Runnable  # type: ignore
        from jnius import autoclass  # type: ignore

        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        EditText, Button, Row, Params, Dialog, Paint, Shape, Typeface = _widget_classes()
        Click, Dismiss = _listener_classes()
        self._on_send, self._on_join = Click(lambda: self._leave(SEND)), Click(lambda: self._leave(JOIN))
        self._on_leave = Click(lambda: self._leave(""))
        self._on_dismiss = Dismiss(self._dismissed)
        icons = Typeface.createFromFile(look.font)
        px = lambda size: int(round(size * look.dp))  # noqa: E731
        side = px(look.side)

        def shape(color, radius, border=None):
            drawn = Shape()
            drawn.setColor(_argb(color))
            drawn.setCornerRadius(float(radius))
            if border:
                drawn.setStroke(max(1, px(1)), _argb(border))
            return drawn

        def round_button(icon, name, color, back, action):
            button = Button(activity)
            button.setTypeface(icons)
            button.setText(icon)
            button.setContentDescription(name)
            button.setTextSize(_SP, 22.0)
            button.setTextColor(_argb(color))
            button.setBackground(back)
            button.setGravity(_CENTER)
            button.setPadding(0, 0, 0, 0)
            button.setIncludeFontPadding(False)  # icône bien centrée
            button.setAllCaps(False)
            button.setStateListAnimator(None)  # sans ombre
            button.setOnClickListener(action)
            return button

        def build():
            try:
                # La même barre arrondie que celle de Kivy (``Composer``), exactement par-dessus.
                bar = Row(activity)
                bar.setGravity(_BOTTOM)
                bar.setBaselineAligned(False)  # sinon les boutons suivent la première ligne du texte
                bar.setPadding(*[px(5)] * 4)
                bar.setBackground(shape(look.field, px(look.side + 10) / 2, look.border))
                bar.addView(round_button(look.join_icon, labels[0], look.join, None, self._on_join),
                            Params(side, side, 0.0))
                edit = EditText(activity)
                edit.setInputType(SUGGESTIONS | _MULTI_LINE)  # plusieurs lignes à l'écran...
                edit.setRawInputType(SUGGESTIONS)  # ... sans le dire au clavier, qui corrigerait seul
                edit.setImeOptions(_IME_OPTIONS)
                edit.setMaxLines(_LINES)
                edit.setHint(hint)
                edit.setTextSize(_SP, 16.0)
                edit.setTextColor(_argb(look.ink))
                edit.setHintTextColor(_argb(look.faint))
                edit.setBackground(None)  # sans le trait d'Android
                edit.setPadding(px(10), px(10), px(8), px(10))
                edit.setMinimumHeight(side)
                try:
                    cursor = shape(look.accent, 0)
                    cursor.setSize(max(1, px(2)), 0)
                    edit.setTextCursorDrawable(cursor)
                except Exception:  # avant Android 10 : le curseur garde la couleur du téléphone
                    pass
                edit.append(text)  # le curseur reste à la fin
                bar.addView(edit, Params(0, _WRAP, 1.0))
                bar.addView(round_button(look.send_icon, labels[1], look.on_accent,
                                         shape(look.accent, side / 2), self._on_send),
                            Params(side, side, 0.0))
                row = Row(activity)
                row.setPadding(px(12), px(6), px(12), px(10))
                row.setBackgroundColor(_argb(look.page))
                row.setClickable(True)  # seul un appui à côté ferme la fenêtre
                row.addView(bar, Params(_FILL, _WRAP, 0.0))
                dialog = Dialog(activity, _THEME)
                # Toute la hauteur, et non une petite fenêtre en bas : Android ne la remonte pas toujours
                # quand le clavier s'ouvre, alors qu'il réserve à coup sûr la place du clavier dedans.
                page = Row(activity)
                page.setGravity(_BOTTOM)
                page.setFitsSystemWindows(True)
                page.setOnClickListener(self._on_leave)
                page.addView(row, Params(_FILL, _WRAP, 0.0))
                dialog.setContentView(page)
                window = dialog.getWindow()
                window.setLayout(_FILL, _FILL)
                window.setBackgroundDrawable(Paint(0))
                window.clearFlags(_DIM_BEHIND)
                window.setWindowAnimations(0)
                window.setSoftInputMode(_RESIZE | _SHOW_KEYBOARD)
                dialog.setOnDismissListener(self._on_dismiss)
                self._dialog, self._edit, self._row = dialog, edit, row
                if self._over:  # fermée avant d'avoir été construite
                    return
                dialog.show()
                edit.requestFocus()
                self._shown = True
            except Exception as exc:  # pragma: no cover - dépend de l'appareil
                Clock.schedule_once(lambda _dt, exc=exc: self._fail(exc), 0)

        Runnable(build)()

    def top(self) -> int | None:
        """Haut de la barre, en pixels depuis le haut de l'écran."""
        if not self._shown or self._over:
            return None
        try:
            place = [0, 0]
            self._row.getLocationOnScreen(place)
            return place[1] or None  # 0 : la fenêtre se ferme
        except Exception:  # pragma: no cover - dépend de l'appareil
            return None

    def text(self) -> str:
        """Ce qui est écrit pour l'instant."""
        if self._shown and not self._over:
            try:
                self._text = self._edit.getText().toString()
            except Exception as exc:  # pragma: no cover - dépend de l'appareil
                Logger.warning(f"Clavier: texte illisible ({exc})")
        return self._text

    def close(self):
        """Ferme la fenêtre ; ``on_close`` suit, avec le texte."""
        if self._over:
            return
        if self._dialog is None:  # pas encore construite : elle ne s'ouvrira pas
            self._over = True
            self.on_close(self._text, "")
            return
        from android.runnable import Runnable  # type: ignore

        Runnable(self._dialog.dismiss)()

    # ------------------------------------------------------ dans le fil d'Android
    def _leave(self, action):
        self._action = action
        self._dialog.dismiss()

    def _dismissed(self):
        text = self._edit.getText().toString()
        Clock.schedule_once(lambda _dt: self._end(text), 0)

    # --------------------------------------------------------- dans le fil de Kivy
    def _end(self, text):
        global _used
        _used = True
        if not self._over:
            self._over = True
            self.on_close(text, self._action)

    def _check(self, _dt):
        if not self._shown and not self._over:
            self._fail("pas de réponse")

    def _fail(self, reason):
        global _failed
        Logger.warning(f"Clavier: champ d'Android impossible à ouvrir ({reason})")
        _failed = str(reason) or "raison inconnue"
        if not self._over:
            self._over = True
            self.on_failure()
