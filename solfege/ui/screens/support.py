"""Aide et suggestions : écrire à l'auteur de l'appli, et réponses aux questions courantes."""
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from ...core import support
from ...core.i18n import tr
from ...core.theory import fill
from .. import theme
from ..tour import seen_tours
from ..widgets import ModeIcon, app, confirm
from .base import ScrollScreen, label, section
from .pieces import TapCard, chevron, text_column


class FaqCard(TapCard):
    """Question qui s'ouvre sur sa réponse quand on la touche."""

    def __init__(self, faq, **kw):
        super().__init__(self._toggle, spacing=dp(8), **kw)
        head = BoxLayout(size_hint_y=None, spacing=dp(8))
        head.bind(minimum_height=head.setter("height"))
        head.add_widget(text_column(label(fill(faq.question), bold=True)))
        self.sign = label("+", size="22sp", color=theme.MUTED, halign="center", height=dp(28),
                          size_hint_x=None, width=dp(24), pos_hint={"center_y": 0.5})
        head.add_widget(self.sign)
        self.add_widget(head)
        self.answer = label(fill(faq.answer), size="14sp", color=theme.MUTED)

    def _toggle(self):
        if self.answer.parent:
            self.remove_widget(self.answer)
            self.sign.text = "+"
        else:
            self.add_widget(self.answer)
            self.sign.text = "\u2212"


def action_card(icon, title, detail, target):
    card = TapCard(target, orientation="horizontal", padding=(dp(14), dp(12)), spacing=dp(12))
    card.add_widget(ModeIcon(kind=icon, pos_hint={"center_y": 0.5}))
    card.add_widget(text_column(label(title, size="16sp", bold=True),
                                label(detail, size="13sp", color=theme.MUTED)))
    card.add_widget(chevron())
    return card


class SupportScreen(ScrollScreen):
    title = "Aide et suggestions"

    def on_pre_enter(self, *_):
        c = self.content
        c.clear_widgets()
        c.add_widget(section(tr("Apprendre à utiliser l'appli"), "help"))
        c.add_widget(action_card("path", tr("Revoir la visite guidée"),
                                 tr("Les parties de l'accueil, expliquées une par une."),
                                 app().replay_home_tour))
        c.add_widget(action_card("book", tr("Revoir les explications des écrans"),
                                 tr("Elles s'afficheront à la prochaine ouverture de chaque écran."),
                                 self._replay_screens))
        c.add_widget(section(tr("Nous écrire"), "send"))
        for topic in support.TOPICS:
            c.add_widget(action_card(topic.icon, topic.title, topic.detail,
                                     lambda topic=topic: self._write(topic)))
        self.info = label(
            tr("Votre messagerie s'ouvre avec un message à compléter. Il indique la version de l'appli "
               "et le modèle du téléphone ; rien ne part sans vous."), size="13sp", color=theme.MUTED)
        c.add_widget(self.info)

        c.add_widget(section(tr("Questions courantes"), "question"))
        for faq in support.FAQ:
            c.add_widget(FaqCard(faq))
        self.scroll.scroll_y = 1

    def _replay_screens(self):
        seen_tours().replay_screens()
        confirm(tr("C'est prêt"), tr("Ouvrez par exemple Exercices de solfège ou Morceaux : les "
                   "explications s'afficheront."), [("OK", None, True)])

    def _write(self, topic):
        if not app().write_to_support(topic):
            self.info.color = theme.BAD
            self.info.text = (tr("Aucune messagerie n'a pu s'ouvrir.") + (
                " " + tr("Vous pouvez écrire à {email}.", email=support.CONTACT_EMAIL) if support.CONTACT_EMAIL else ""))
