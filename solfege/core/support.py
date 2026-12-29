"""Aide et suggestions : adresse de contact, messages à envoyer et questions courantes.

L'appli n'envoie rien elle-même : elle prépare un e-mail que l'utilisateur relit et envoie.
"""
from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote

from .i18n import tr, translated

# Adresse de contact de l'appli, publique ; provisoire, en attendant une adresse dédiée. Si elle
# est vide, le téléphone propose de partager le message, sans destinataire.
CONTACT_EMAIL = "malegall56@gmail.com"


@translated("title", "detail", "subject", "prompt")
@dataclass(frozen=True)
class Topic:
    icon: str  # clé de MODE_ICONS
    title: str
    detail: str
    subject: str
    prompt: str  # première ligne du message, pour aider à le rédiger


TOPICS = (
    Topic("idea", "Proposer une amélioration", "Une idée, un manque, un exercice à ajouter.",
          "Suggestion", "Mon idée pour améliorer l'appli :"),
    Topic("problem", "Signaler un problème", "Quelque chose ne marche pas comme prévu.",
          "Problème", "Ce que je faisais, et ce qui s'est passé :"),
    Topic("question", "Poser une question", "Vous êtes bloqué, ou quelque chose n'est pas clair.",
          "Question", "Ma question :"),
)


@translated("question", "answer")
@dataclass(frozen=True)
class Faq:
    question: str
    answer: str


FAQ = (
    Faq("Je ne connais pas les notes. Par où commencer ?",
        "Par la première leçon de Théorie, sur l'accueil. Ensuite, « Apprendre les notes », dans "
        "Exercices de solfège, les ajoute petit à petit."),
    Faq("Faut-il avoir un piano ?",
        "Non. Un clavier s'affiche à l'écran pour répondre. Si vous avez un piano, l'appli peut "
        "l'écouter au micro ; un clavier numérique se branche aussi en USB. Cela se choisit dans "
        "Réglages, « Répondre avec »."),
    Faq("Le micro reconnaît mal ce que je joue.",
        "Posez le téléphone près du piano, dans un endroit calme, et jouez une note à la fois "
        "dans les exercices. « Tester le micro ou le clavier MIDI », dans Réglages, affiche les "
        "notes entendues."),
    Faq("Je n'entends pas le son.",
        "Montez le volume des médias du téléphone et vérifiez que « Son » est activé dans "
        "Réglages. Dans les exercices, le son se coupe exprès quand vous répondez au micro ou "
        "avec un clavier MIDI."),
    Faq("Comment ajouter une partition ?",
        "Dans Morceaux, touchez « Ajouter ». Le catalogue propose aussi des morceaux prêts à "
        "jouer. Un fichier MusicXML s'ouvre directement. Une partition imprimée se photographie ou "
        "s'importe en PDF : l'appli la lit, après un téléchargement au premier scan."),
    Faq("Comment garder mes progrès en changeant de téléphone ?",
        "Dans Réglages, « Données », enregistrez une sauvegarde, puis restaurez ce fichier sur "
        "le nouveau téléphone. Vos statistiques, réglages et partitions y sont."),
    Faq("Comment changer les rappels ?",
        "Dans Planning, sur l'accueil : choisissez vos jours, l'heure et la durée visée, puis Enregistrer."),
)


def message(topic: Topic, device: str) -> str:
    """Corps de l'e-mail : de la place pour écrire, puis de quoi comprendre le problème."""
    note = tr("(Ces informations aident à vous répondre. Vous pouvez les effacer.)")
    return f"{topic.prompt}\n\n\n\n---\n{device}\n{note}"


def mailto(address: str, subject: str, body: str) -> str:
    """Lien qui ouvre un e-mail prêt à envoyer. Les sauts de ligne y sont des CRLF."""
    body = body.replace("\n", "\r\n")
    return f"mailto:{quote(address, safe='@')}?subject={quote(subject)}&body={quote(body)}"
