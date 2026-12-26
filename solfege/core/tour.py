"""Visites guidées : les explications de chaque écran, et celles déjà vues.

Une étape désigne une partie de l'écran par un nom, que l'écran associe à ses widgets
(``tour_targets``). ``ui/tour.py`` éclaire cette partie et affiche l'explication.
"""
from __future__ import annotations

from dataclasses import dataclass

SETTING = "tours_seen"
HOME = "home"


@dataclass(frozen=True)
class Step:
    target: str  # nom donné par l'écran ; vide : bulle seule, sans partie éclairée
    title: str
    text: str


TOURS = {
    HOME: (
        Step("", "Bienvenue !",
             "Voici un tour rapide de l'appli, partie par partie. Vous pouvez le passer et le "
             "revoir plus tard depuis Aide."),
        Step("start", "Par où commencer",
             "Votre prochaine étape est toujours ici. Mon parcours la choisit selon votre niveau : "
             "si vous hésitez, commencez par là."),
        Step("today", "Votre journée",
             "La barre se remplit avec le temps travaillé, et les pastilles montrent votre "
             "semaine. En dessous, la séance du jour vous guide d'un exercice à l'autre."),
        Step("suggestions", "Des idées pour maintenant",
             "L'appli propose ici des notes à revoir, choisies selon vos réponses, et la prochaine "
             "leçon de théorie."),
        Step("library", "Mes partitions",
             "Prenez une partition en photo ou importez un fichier : l'appli l'affiche et vous "
             "la joue. Des morceaux prêts à jouer sont aussi fournis."),
        Step("pieces", "Apprendre un morceau",
             "Le morceau est découpé en courts passages, à travailler une main après l'autre. "
             "L'appli retient où vous en êtes."),
        Step("exercises", "Exercices de solfège",
             "Lire les notes, frapper un rythme, reconnaître à l'oreille : tous les exercices, "
             "à lancer quand vous voulez."),
        Step("theory", "Théorie",
             "Des leçons courtes pour comprendre la musique écrite depuis zéro, avec quelques "
             "questions à la fin."),
        Step("tools", "Suivre et régler",
             "Progrès montre vos résultats, Planning fixe vos jours et vos rappels, et Réglages "
             "contient le son, le nom des notes et votre façon de répondre."),
        Step("help", "Besoin d'aide ?",
             "Vous retrouverez ici cette visite, les réponses aux questions courantes et de quoi "
             "nous écrire."),
    ),
    "journey": (
        Step("tab", "Deux parcours",
             "Le solfège et le piano avancent chacun à leur rythme. Touchez un onglet pour passer "
             "de l'un à l'autre."),
        Step("level", "Votre niveau",
             "La barre se remplit à chaque étape réussie. Une fois pleine, vous passez au niveau "
             "suivant."),
        Step("next", "La prochaine étape",
             "Le bouton la lance directement. Si un test est proposé, il permet de sauter ce que "
             "vous savez déjà."),
    ),
    "exercises": (
        Step("task", "Lire ou écrire",
             "Lecture : une note s'affiche, vous la jouez. Écriture : l'appli donne le nom, vous "
             "placez la note sur la portée."),
        Step("path", "Pour débuter",
             "Quelques notes repères d'abord, puis les autres s'ajoutent petit à petit."),
        Step("modes", "Quatre façons de s'entraîner",
             "Ce sont les mêmes notes, avec des règles différentes. Avant de commencer, vous "
             "choisissez la clé et l'étendue."),
        Step("input", "Avec votre piano",
             "Au lieu de toucher l'écran, répondez sur votre piano : l'appli l'écoute au micro, "
             "ou par un câble USB s'il est numérique."),
    ),
    "library": (
        Step("provided", "Des morceaux prêts à jouer",
             "Ils sont fournis avec l'appli et classés du plus facile au plus difficile."),
        Step("import", "Ajouter vos partitions",
             "Prenez une photo, ou choisissez un fichier : PDF, photo ou MusicXML. Pour une "
             "photo, prenez une partition imprimée, bien à plat et bien éclairée."),
        Step("first", "Ouvrir ou renommer",
             "Touchez une partition pour la voir et l'écouter. Le crayon change son nom. Son "
             "niveau est estimé d'après ses notes."),
    ),
    "score": (
        Step("page", "La partition",
             "Touchez une note pour placer la lecture à cet endroit. Un curseur suit la musique."),
        Step("player", "Écouter",
             "Lancez ou arrêtez la musique, et avancez dans le morceau avec la barre. Ralentir le "
             "tempo aide à suivre."),
        Step("edit", "Corriger une note",
             "Une photo peut être mal lue. Touchez le crayon, puis la note à changer."),
        Step("menu", "Aller plus loin",
             "Ce menu sert à apprendre le morceau, à s'entraîner à lire ses notes, ou à exporter "
             "la partition."),
    ),
    "pieces": (
        Step("resume", "Reprendre",
             "Le passage à travailler maintenant. L'appli le choisit pour que vous le revoyiez "
             "au bon moment."),
        Step("piece", "Votre avancement",
             "Une barre par main, puis une pour les deux ensemble. Touchez le morceau pour voir "
             "ses passages."),
        Step("choose", "Choisir un morceau",
             "Touchez un titre, puis choisissez la longueur des passages. Quatre mesures, c'est "
             "bien pour commencer."),
        Step("listen", "L'appli vous écoute",
             "L'engrenage règle l'écoute de votre piano : au micro, par câble, ou sans écoute."),
    ),
    "notebook": (
        Step("hands", "Une main après l'autre",
             "Main gauche, main droite, puis les deux ensemble. Touchez un onglet pour changer."),
        Step("passage", "Les passages",
             "Le disque se remplit quand vous approchez du tempo visé, et devient vert une fois "
             "atteint. Touchez un passage pour le travailler."),
        Step("go", "Commencer",
             "Ce bouton ouvre le passage le plus utile à travailler maintenant."),
        Step("settings", "Régler le morceau",
             "L'engrenage permet de changer le tempo visé et le découpage en passages."),
    ),
}


class SeenTours:
    """Visites déjà vues, gardées dans les réglages (``get`` et ``put`` : ceux de l'appli)."""

    def __init__(self, get, put):
        self._get, self._put = get, put

    def pending(self, name: str) -> bool:
        return name in TOURS and name not in self._get(SETTING, [])

    def finish(self, name: str):
        if self.pending(name):
            self._put(SETTING, [*self._get(SETTING, []), name])

    def skip_all(self):
        """Visite passée : ne pas en proposer d'autres sur les écrans suivants."""
        self._put(SETTING, list(TOURS))

    def replay_screens(self):
        """Explications des écrans de nouveau proposées, à leur prochaine ouverture."""
        self._put(SETTING, [HOME])
