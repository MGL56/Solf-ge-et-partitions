"""Fenêtre des réglages de la lecture des photos et PDF (ouverte par l'engrenage
de l'écran « Morceaux »)."""
import threading

from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.textinput import TextInput

from ..core.i18n import tr
from ..core.omr_client import OmrError
from ..platform import page_reading
from . import theme
from .widgets import Card, Segmented, app, primary, secondary


def _field(key, hint, password=False):
    field = TextInput(text=app().settings_get(key, ""), hint_text=hint, multiline=False,
                      password=password, write_tab=False, size_hint_y=None, height=dp(44),
                      font_size="15sp", padding=(dp(10), dp(12)),
                      background_color=theme.PAPER, foreground_color=theme.INK,
                      cursor_color=theme.ACCENT)
    field.bind(text=lambda _w, v: app().settings_set(key, v.strip()))
    return field


def _text(text, size="13sp", color=None, bold=False):
    lbl = Label(text=text, color=color or theme.MUTED, font_size=size, bold=bold, size_hint_y=None,
                height=0, halign="left", valign="top")
    lbl.bind(width=lambda w, v: setattr(w, "text_size", (v, None)),
             texture_size=lambda w, s: setattr(w, "height", s[1]))
    return lbl


def open_server_settings(on_close=None):
    """Choix du lecteur ; adresse, jeton et test de connexion du serveur de conversion."""
    view = ModalView(size_hint=(0.92, None), overlay_color=(0, 0, 0, 0.45),
                     background_color=(0, 0, 0, 0))
    card = Card()
    on_phone = page_reading.available()
    if on_phone:
        card.add_widget(_text(tr("Lire les photos et les PDF"), size="18sp", color=theme.INK,
                              bold=True))
        choice = Segmented(options=[("phone", tr("Sur le téléphone")), ("server", tr("Mon serveur"))],
                           value=app().settings_get("reader", "phone"),
                           icons={"phone": "phone", "server": "server"}, above=True)
        choice.bind(value=lambda _w, v: app().settings_set("reader", v))
        card.add_widget(choice)
        card.add_widget(_text(tr("Le téléphone suffit : le serveur est facultatif.")))
    card.add_widget(_text(tr("Serveur de conversion"), size="15sp" if on_phone else "18sp",
                          color=theme.INK, bold=True))
    card.add_widget(_text((tr("Il lit vos photos à la place du téléphone (Audiveris) et peut "
                              "fabriquer le son.") if on_phone else
                           tr("Lire une photo ou un PDF demande votre serveur (Audiveris). "
                              "Sans lui, les fichiers MusicXML et les morceaux fournis "
                              "marchent, avec le son du téléphone.")) + " " +
                          tr("Voir omr_server/README.md pour l'installer.")))
    card.add_widget(_field("omr_url", "https://omr.exemple.fr"))
    card.add_widget(_field("omr_token", tr("Jeton d'accès"), password=True))
    status = _text("")

    def show(color, text):
        status.color = color
        status.text = text

    def test():
        show(theme.MUTED, tr("Connexion…"))
        try:
            client = app().omr_client()  # lit les réglages : fil principal (SQLite)
        except OmrError as exc:
            show(theme.BAD, str(exc))
            return

        def run():
            try:
                client.ping()
                result = (theme.GOOD, tr("Connexion réussie : le serveur est prêt."))
            except OmrError as exc:
                result = (theme.BAD, str(exc))
            Clock.schedule_once(lambda *_: show(*result), 0)

        threading.Thread(target=run, daemon=True).start()

    card.add_widget(secondary(tr("Tester la connexion"), test, height=dp(42), icon="connect"))
    card.add_widget(status)
    card.add_widget(primary(tr("Fermer"), view.dismiss, height=dp(46)))
    view.add_widget(card)
    card.bind(minimum_height=lambda w, h: setattr(view, "height", h))
    if on_close:
        view.bind(on_dismiss=lambda *_: on_close())
    view.open()
    return view
