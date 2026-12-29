"""Messages à l'auteur (rapport de plantage, suggestions) : version et téléphone, et envoi."""
from __future__ import annotations

import sys

from kivy.logger import Logger
from kivy.utils import platform

from ..core.i18n import tr
from ..core import support

IS_ANDROID = platform == "android"


def device() -> str:
    """« 0.6.0 · Android 15 · Google Pixel 8 »."""
    if not IS_ANDROID:
        return f"ordinateur · {sys.platform}"
    from jnius import autoclass  # type: ignore

    activity = autoclass("org.kivy.android.PythonActivity").mActivity
    build, version = autoclass("android.os.Build"), autoclass("android.os.Build$VERSION")
    app = activity.getPackageManager().getPackageInfo(activity.getPackageName(), 0).versionName
    return f"{app} · Android {version.RELEASE} · {build.MANUFACTURER} {build.MODEL}"


def share(subject: str, text: str) -> bool:
    """Ouvre un e-mail prêt à envoyer à l'adresse de contact, sinon le partage d'Android ;
    copie le texte sur ordinateur."""
    try:
        if not IS_ANDROID:
            from kivy.core.clipboard import Clipboard

            Clipboard.copy(text)
            return True
        from jnius import autoclass  # type: ignore

        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        Intent = autoclass("android.content.Intent")
        if support.CONTACT_EMAIL:
            uri = autoclass("android.net.Uri").parse(
                support.mailto(support.CONTACT_EMAIL, subject, text))
            try:
                activity.startActivity(Intent(Intent.ACTION_SENDTO, uri))
                return True
            except Exception as exc:  # aucune appli d'e-mail
                Logger.warning(f"Rapport : pas d'e-mail ({exc})")
                text = tr("À envoyer à {email}", email=support.CONTACT_EMAIL) + "\n\n" + text
        intent = Intent(Intent.ACTION_SEND)
        intent.setType("text/plain")
        intent.putExtra(Intent.EXTRA_SUBJECT, subject)
        intent.putExtra(Intent.EXTRA_TEXT, text)
        activity.startActivity(intent)
        return True
    except Exception as exc:
        Logger.warning(f"Rapport : partage impossible ({exc})")
        return False
