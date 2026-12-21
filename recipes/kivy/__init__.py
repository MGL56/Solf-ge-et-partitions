"""Recette Kivy allégée pour python-for-android.

Identique à la recette officielle, sauf les dépendances Python : la
recette officielle ajoute ``requests`` et ses dépendances (certifi, chardet,
idna, urllib3, charset_normalizer), dont l'appli ne se sert pas. Or
python-for-android choisit pour charset_normalizer une roue précompilée
Android qu'il tente ensuite d'installer avec le pip de l'hôte, qui la
refuse : la compilation échoue. On ne garde que ``filetype``, utilisé par
Kivy pour charger les images.

Les correctifs (*.patch) sont des copies de ceux de la recette officielle :
python-for-android les cherche dans le dossier de la recette locale.
"""
from pythonforandroid.recipes.kivy import KivyRecipe


class LightKivyRecipe(KivyRecipe):
    python_depends = ["filetype"]


recipe = LightKivyRecipe()
