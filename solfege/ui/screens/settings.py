
from ...core import dev_code
from ...core.notes import NAMINGS
from ...platform.note_input import MIC, MIDI, SCREEN, SOURCES
from .. import theme
from ..dev_card import DevCard
from ..widgets import Card, Segmented, SwitchRow, app, confirm, secondary
from .base import ScrollScreen, label, section
from .exercise import MANUAL, write_delay_setting

INPUT_HELP = {
    SCREEN: "On répond sur le clavier de l'écran.",
    MIDI: "Branchez un clavier MIDI (câble USB-OTG) : les notes jouées répondent, y compris "
          "en lecture rythmique. Le son de l'appli est coupé, votre clavier sonne déjà.",
    MIC: "Jouez sur votre piano près du téléphone : la note est reconnue au son. Dans un "
         "endroit calme ; pas pour l'oreille ni le rythme.",
}


class SettingsScreen(ScrollScreen):
    title = "Réglages"

    def on_pre_enter(self, *_):
        a = app()
        c = self.content
        c.clear_widgets()

        card = Card()
        card.add_widget(section("Nom des notes"))
        naming = Segmented(options=[("latin", " ".join(NAMINGS["latin"][:3]) + "…"),
                                    ("english", " ".join(NAMINGS["english"][:3]) + "…")],
                           value=a.naming)
        naming.bind(value=lambda _w, v: a.settings_set("naming", v))
        card.add_widget(naming)
        for key, title, subtitle in (
            ("sound", "Son", "Joue la note trouvée et signale les erreurs"),
            ("key_labels", "Noms sur le clavier", "Désactivez pour vous entraîner sans aide"),
            ("read_exact_octave", "Lecture : hauteur exacte",
             "Clavier sur toute l'étendue : il faut la bonne touche"),
            ("write_exact_octave", "Écriture : hauteur exacte",
             "Exige la bonne octave (ex. Sol4)"),
        ):
            row = SwitchRow(title, subtitle, active=a.settings_get(key, not key.endswith("exact_octave")))
            row.bind(active=lambda _w, v, key=key: a.settings_set(key, v))
            card.add_widget(row)
        c.add_widget(card)

        card = Card()
        card.add_widget(section("Répondre avec"))
        source = Segmented(options=list(SOURCES.items()), value=a.settings_get("input", SCREEN))
        card.add_widget(source)
        info = label(INPUT_HELP[source.value], size="13sp", color=theme.MUTED)
        card.add_widget(info)

        def choose(_w, value):
            a.settings_set("input", value)
            info.text = INPUT_HELP[value]
            if value == MIC:  # demande la permission tout de suite, pas en plein exercice
                a.note_input.request_mic_permission(lambda msg: setattr(info, "text", msg))

        source.bind(value=choose)
        card.add_widget(secondary("Tester le micro ou le clavier MIDI", lambda: a.go("input_test")))
        c.add_widget(card)

        card = Card()
        card.add_widget(section("Écriture : validation"))
        card.add_widget(label("Temps pour ajuster la note avant qu'elle compte. Touchez la portée pour "
                              "suspendre le délai, touchez la note pour la valider tout de suite. "
                              "Si elle est juste, vous pouvez aussi écrire directement la suivante.",
                              size="13sp", color=theme.MUTED))
        delay = Segmented(options=[(0, "Aucun"), (0.5, "0,5 s"), (0.8, "0,8 s"), (1.2, "1,2 s"),
                                   (MANUAL, "Manuel")],
                          value=write_delay_setting(a))
        delay.bind(value=lambda _w, v: a.settings_set("write_delay", v))
        card.add_widget(delay)
        c.add_widget(card)

        card = Card()
        card.add_widget(section("Données"))
        card.add_widget(label("Vos statistiques et partitions restent sur ce téléphone. Seuls les PDF importés "
                              "sont envoyés à votre serveur de conversion.", size="13sp", color=theme.MUTED))
        card.add_widget(secondary("Effacer toutes les statistiques", self._reset, fg=theme.BAD))
        c.add_widget(card)

        dev = dev_code.current()
        if dev:
            c.add_widget(DevCard(dev))

        card = Card()
        card.add_widget(section("À propos"))
        card.add_widget(label("Gravure musicale : police Bravura (SMuFL) © Steinberg Media Technologies, "
                              "sous licence SIL Open Font License 1.1.", size="12sp", color=theme.MUTED))
        c.add_widget(card)

    def _reset(self):
        confirm("Effacer les statistiques ?",
                "Toutes les séances et réponses enregistrées seront supprimées définitivement.",
                [("Effacer", lambda: app().storage.reset(), True), ("Annuler", None, False)])
