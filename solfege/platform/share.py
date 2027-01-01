"""Partager des images et un texte avec l'appli Claude, ou une autre.

Les images passent par la galerie (``MediaStore``) : Android 10 et plus n'y demande aucune
permission, et il n'y a rien à déclarer dans l'APK."""
from __future__ import annotations

from kivy.logger import Logger
from kivy.utils import platform

IS_ANDROID = platform == "android"
CLAUDE = "com.anthropic.claude"
ALBUM = "Pictures/Pianauta"


def _activity():
    from jnius import autoclass  # type: ignore

    return autoclass("org.kivy.android.PythonActivity").mActivity


def _to_gallery(activity, path: str, name: str):
    from jnius import autoclass  # type: ignore

    values = autoclass("android.content.ContentValues")()
    for key, value in (("_display_name", name), ("mime_type", "image/png"), ("relative_path", ALBUM)):
        values.put(key, autoclass("java.lang.String")(value))
    images = autoclass("android.provider.MediaStore$Images$Media").EXTERNAL_CONTENT_URI
    uri = activity.getContentResolver().insert(images, values)
    autoclass("org.solfege.pianonotes.FileHelper").copyFileToUri(activity, path, uri)
    return uri


def send_to_claude(images: list[tuple[str, str]], text: str):
    """``images`` : ``(chemin, nom)``. Renvoie les adresses des copies dans la galerie, ou ``None``
    si rien n'a pu être partagé. Sans l'appli Claude, Android propose les autres ; sur ordinateur,
    le texte est copié."""
    try:
        if not IS_ANDROID:
            from kivy.core.clipboard import Clipboard

            Clipboard.copy(text)
            return []
        from jnius import autoclass, cast  # type: ignore

        activity = _activity()
        Intent = autoclass("android.content.Intent")
        uris = [_to_gallery(activity, path, name) for path, name in images]
        intent = Intent(Intent.ACTION_SEND_MULTIPLE if len(uris) > 1 else Intent.ACTION_SEND)
        intent.setType("image/png")
        if len(uris) > 1:
            stream = autoclass("java.util.ArrayList")()
            for uri in uris:
                stream.add(uri)
            intent.putParcelableArrayListExtra(Intent.EXTRA_STREAM, stream)
        else:
            intent.putExtra(Intent.EXTRA_STREAM, cast("android.os.Parcelable", uris[0]))
        intent.putExtra(Intent.EXTRA_TEXT, autoclass("java.lang.String")(text))
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        intent.setPackage(CLAUDE)
        try:
            activity.startActivity(intent)
        except Exception as exc:  # Claude absent, ou qui refuse plusieurs images
            Logger.warning(f"Partage : Claude indisponible ({exc})")
            intent.setPackage(None)
            activity.startActivity(Intent.createChooser(intent, None))
        return [uri.toString() for uri in uris]
    except Exception as exc:
        Logger.warning(f"Partage impossible ({exc})")
        return None


def forget(addresses: list[str]):
    """Retire de la galerie les copies d'un envoi précédent."""
    if not IS_ANDROID or not addresses:
        return
    try:
        from jnius import autoclass  # type: ignore

        resolver, Uri = _activity().getContentResolver(), autoclass("android.net.Uri")
        for address in addresses:
            resolver.delete(Uri.parse(address), None, None)
    except Exception as exc:
        Logger.warning(f"Partage : copies non effacées ({exc})")
