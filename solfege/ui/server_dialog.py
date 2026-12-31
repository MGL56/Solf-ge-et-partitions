"""Fenêtre des réglages de la lecture des photos et PDF (ouverte par l'engrenage
de l'écran « Morceaux »)."""
import threading

from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.textinput import TextInput

from ..core.i18n import tr
from ..core.omr_client import OmrError
from ..core.page_reader import DOWNLOAD_MB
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


def _phone_panel():
    if app().page_reader.models.ready():
        return [_text(tr("Vos photos et vos PDF sont lus par le téléphone, sans connexion."))]
    return [_text(tr("Vos photos et vos PDF sont lus par le téléphone. La première fois, il télécharge "
                     "son lecteur de notes ({size} Mo). Ensuite, il n'a plus besoin de connexion.",
                     size=DOWNLOAD_MB))]


def _server_panel(optional, refill, edit):
    """Test de connexion au serveur, sur le Mac. Son adresse et son jeton restent sur le téléphone :
    leurs champs (``edit``) ne servent que s'ils manquent, ou après un test en échec.
    ``optional`` : le téléphone sait lire aussi. ``refill(edit)`` refait ce contenu."""
    status = _text("")
    change = secondary(tr("Modifier l'adresse"), lambda: refill(edit=True), height=dp(42),
                       icon="write")

    def show(color, text):
        status.color = color
        status.text = text
        if color == theme.BAD and not edit and status.parent and not change.parent:
            status.parent.add_widget(change)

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

    text = (tr("Votre Mac lit vos photos et vos PDF à la place du téléphone, et peut fabriquer le "
               "son. Il doit être allumé et joignable.") if optional else
            tr("Lire une photo ou un PDF demande votre serveur. Sans lui, les fichiers MusicXML et "
               "les morceaux fournis marchent, avec le son du téléphone."))
    if edit:
        text += " " + tr("Voir omr_server/README.md pour l'installer.")
    fields = [_field("omr_url", "http://100.64.0.1:8000"),
              _field("omr_token", tr("Jeton d'accès"), password=True)] if edit else []
    return [_text(text), *fields,
            secondary(tr("Tester la connexion"), test, height=dp(42), icon="connect"), status]


def open_server_settings(on_close=None):
    """Choix du lecteur, avec sous lui ce qui concerne ce choix seulement."""
    view = ModalView(size_hint=(0.92, None), overlay_color=(0, 0, 0, 0.45),
                     background_color=(0, 0, 0, 0))
    card = Card()
    panel = BoxLayout(orientation="vertical", size_hint_y=None, spacing=card.spacing)
    panel.bind(minimum_height=panel.setter("height"))

    def show(widgets):
        panel.clear_widgets()
        for widget in widgets:
            panel.add_widget(widget)

    def fill(reader):
        if reader == "phone":
            show(_phone_panel())
        else:
            fill_server(edit=not app().omr_configured())

    def fill_server(edit):
        show(_server_panel(on_phone, fill_server, edit))

    def choose(_w, reader):
        app().settings_set("reader", reader)
        fill(reader)

    on_phone = page_reading.available()
    card.add_widget(_text(tr("Lire les photos et les PDF") if on_phone else
                          tr("Serveur de conversion"), size="18sp", color=theme.INK, bold=True))
    if on_phone:
        choice = Segmented(options=[("phone", tr("Sur le téléphone")), ("server", tr("Mon Mac"))],
                           value=app().settings_get("reader", "phone"),
                           icons={"phone": "phone", "server": "server"}, above=True)
        choice.bind(value=choose)
        card.add_widget(choice)
    card.add_widget(panel)
    fill(choice.value if on_phone else "server")
    card.add_widget(primary(tr("Fermer"), view.dismiss, height=dp(46)))
    view.add_widget(card)
    card.bind(minimum_height=lambda w, h: setattr(view, "height", h))
    if on_close:
        view.bind(on_dismiss=lambda *_: on_close())
    view.open()
    return view
