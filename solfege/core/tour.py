"""Visites guidées : les explications de chaque écran, et celles déjà vues.

Une étape désigne une partie de l'écran par un nom, que l'écran associe à ses widgets
(``tour_targets``). ``ui/tour.py`` éclaire cette partie et affiche l'explication.

Quand une partie de l'appli change : corriger son étape, augmenter ``VERSION`` et la donner à ``since``.
Ceux qui ont déjà vu la visite ne reverront que ces étapes-là.
"""
from __future__ import annotations

from dataclasses import dataclass

from .i18n import translated

SETTING = "tours_seen"
HOME = "home"
# 2 : séances Solfège et Piano, Morceaux, écriture, impression, mode sombre
# 3 : réglages communs aux exercices
# 4 : partition en plein écran
VERSION = 6


@translated("title", "text")
@dataclass(frozen=True)
class Step:
    target: str  # nom donné par l'écran ; vide : bulle seule, sans partie éclairée
    title: str
    text: str
    since: int = 1  # version de la visite où l'étape est apparue, ou a changé


NEWS = Step("", "Du nouveau",
            "L'appli a changé depuis votre première visite. Voici l'essentiel, en quelques étapes.")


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
             "semaine. En dessous, lancez la séance de solfège ou de piano : une coche apparaît une "
             "fois finie.", since=2),
        Step("suggestions", "Des idées pour maintenant",
             "L'appli propose ici des notes à revoir, choisies selon vos réponses, et la prochaine "
             "leçon de théorie."),
        Step("library", "Morceaux",
             "Un morceau s'écoute ou s'apprend, par courts passages, une main après l'autre. "
             "Choisissez-le dans le catalogue, importez votre partition ou écrivez-la.", since=2),
        Step("exercises", "Exercices de solfège",
             "Lire les notes, frapper un rythme, reconnaître à l'oreille : tous les exercices, "
             "à lancer quand vous voulez."),
        Step("theory", "Théorie",
             "Des leçons courtes pour comprendre la musique écrite depuis zéro, avec quelques "
             "questions à la fin."),
        Step("tools", "Suivre et régler",
             "Progrès montre vos résultats, et Planning fixe vos jours et vos rappels. Dans "
             "Réglages : la langue, le mode sombre, le son et le nom des notes.", since=2),
        Step("help", "Besoin d'aide ?",
             "Vous retrouverez ici cette visite, les réponses aux questions courantes et de quoi "
             "nous écrire."),
    ),
    "journey": (
        Step("tab", "Deux parcours",
             "Le solfège et le piano avancent chacun à leur rythme. Touchez un onglet pour passer "
             "de l'un à l'autre."),
        Step("level", "Votre niveau",
             "En solfège, 100 petits niveaux, avec une seule chose à faire dans chacun. Au piano, "
             "cinq niveaux qui demandent plus de temps. Trop simple ? Un niveau peut se passer."),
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
             "Les mêmes notes, avec des règles différentes. Avant de commencer, vous "
             "choisissez la clé et l'étendue."),
        Step("settings", "Un réglage pour tous",
             "L'engrenage règle ces quatre exercices d'un coup : accords, armure, notes d'une "
             "partition, notes par page…", since=3),
        Step("input", "Avec votre piano",
             "Au lieu de toucher l'écran, répondez sur votre piano : l'appli l'écoute au micro, "
             "ou par un câble USB s'il est numérique."),
    ),
    "library": (
        Step("piece", "Reprendre un morceau",
             "« En cours » signale les morceaux que vous apprenez. Touchez-en un pour voir ses "
             "passages, puis choisissez la main à travailler : gauche, droite ou les deux ensemble.", since=2),
        Step("import", "Ajouter vos partitions",
             "Écrivez la vôtre note par note, choisissez un fichier (PDF, image, MusicXML) ou "
             "photographiez une partition imprimée, bien à plat et bien éclairée.", since=2),
        Step("first", "Écouter, jouer ou apprendre",
             "Touchez une partition pour la déplier : vous pouvez l'écouter, la jouer en entier au "
             "piano, l'apprendre, l'imprimer ou changer son nom. Son niveau est estimé d'après ses notes.", since=2),
        Step("catalogue", "Des morceaux prêts à jouer",
             "Ils sont fournis avec l'appli et classés du plus facile au plus difficile."),
        Step("settings", "L'appli vous écoute",
             "L'engrenage règle l'écoute de votre piano (au micro, par câble ou sans écoute) et la "
             "lecture des photos."),
    ),
    "score": (
        Step("page", "La partition",
             "Touchez une note pour placer la lecture à cet endroit. Un curseur suit la musique."),
        Step("per_line", "Mesures par ligne",
             "Moins de mesures par ligne : des notes plus grandes. Touchez le nombre pour revenir en "
             "automatique.", since=5),
        Step("player", "Écouter",
             "Ralentir le tempo aide à suivre. « Ped » fait résonner les notes, comme la pédale du "
             "piano. Les quatre coins mettent la partition en plein écran, et les mêmes en font "
             "sortir.", since=6),
        Step("edit", "Corriger une note",
             "Une photo peut être mal lue. Touchez le crayon, puis la note à changer."),
        Step("menu", "Aller plus loin",
             "Ce menu sert à apprendre le morceau, à s'entraîner à lire ses notes, à "
             "l'imprimer ou à l'exporter.", since=2),
    ),
    "compose": (
        Step("lengths", "D'abord la durée",
             "Choisissez la durée de la note. Elle reste choisie pour les notes suivantes."),
        Step("keyboard", "Puis la note",
             "Chaque touche ajoute une note à la partition. Le petit piano, au-dessus, sert à "
             "aller vers le grave ou l'aigu."),
        Step("page", "Corriger",
             "Touchez une note de la partition pour la remplacer, l'effacer ou en insérer une "
             "avant."),
        Step("finish", "Écouter et terminer",
             "Ces boutons annulent, font entendre le résultat et terminent. Tout est enregistré, "
             "même si vous quittez avant la fin."),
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
    """Visites déjà vues, gardées dans les réglages (``get`` et ``put`` : ceux de l'appli) : pour
    chaque écran, la version de la visite qui y a été vue."""

    def __init__(self, get, put):
        self._get, self._put = get, put

    def _seen(self) -> dict:
        seen = self._get(SETTING, {})
        # Avant la version 2, seuls les noms des écrans étaient gardés.
        return dict(seen) if isinstance(seen, dict) else dict.fromkeys(seen, 1)

    def steps(self, name: str) -> tuple:
        """Étapes à montrer : toutes la première fois, ensuite seulement les nouveautés."""
        version = self._seen().get(name, 0)
        steps = tuple(s for s in TOURS.get(name, ()) if s.since > version)
        return (NEWS, *steps) if steps and version and name == HOME else steps

    def pending(self, name: str) -> bool:
        return bool(self.steps(name))

    def finish(self, name: str):
        self._put(SETTING, {**self._seen(), name: VERSION})

    def skip_all(self):
        """Visite passée : ne pas en proposer d'autres sur les écrans suivants."""
        self._put(SETTING, dict.fromkeys(TOURS, VERSION))

    def replay_screens(self):
        """Explications des écrans de nouveau proposées, à leur prochaine ouverture."""
        self._put(SETTING, {HOME: VERSION})
