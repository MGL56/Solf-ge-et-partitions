---
titre: Revoir l'UI/UX du carnet de travail
type: evolution
statut: fait
session: 7053606e-ee44-4a5b-894a-6160a60b9656
fichiers: solfege/ui/screens/pieces.py solfege/ui/screens/home.py solfege/ui/screens/daily.py solfege/ui/screens/score.py solfege/core/pieces.py tests/test_practice.py README.md
maj: 2026-12-22 16:26
---

# 027 · Revoir l'UI/UX du carnet de travail

**Fait** · évolution · mis à jour le 2026-12-22 16:26

## Description

Rendre les écrans du carnet (morceaux, passages, travail d'un passage) plus clairs et plus agréables.

- **Suite de** : 007 et 018

## Journal

### 2026-12-22 16:26 · Note

Essai sur le Pixel 9a terminé : rubriques, réglages, travail d'une main, écoute et fenêtre de fin de séance fonctionnent. Enregistrement d'une séance vérifié seulement sous Xvfb.

### 2026-12-22 16:22 · Note

APK installé sur le Pixel 9a.

- **Vérifié** : démarrage et conversion de la base (sauvegarde faite avant)
- **Reste** : parcourir les nouveaux écrans sur le téléphone (interrompu, l'appareil était utilisé)

### 2026-12-22 16:20 · Fait

« Carnet de travail » devient « Apprendre une partition », avec trois rubriques : main gauche, main droite, mains ensemble.

- **Accueil** : carte « À travailler maintenant », cartes de morceaux touchables (plus de bouton « Ouvrir »)
- **Passages** : toucher la ligne pour travailler (plus de « Travailler / Modifier » répétés)
- **Par main** : avancement, tempo et révision séparés ; une main seule n'affiche que sa portée
- **Réglages du morceau** (engrenage) : tempo visé, découpage, retrait
- **Fin de séance** : l'étape se déduit de la note et du tempo, la prochaine révision est affichée
- **Données** : table passage_hands, anciennes séances converties à l'ouverture
- **Tests** : 188 OK, parcours vérifié sous Xvfb en portrait et paysage
- **Reste** : essai sur téléphone, commit
- **Limite** : « Écouter » joue toujours les deux mains (l'audio n'est pas séparé)

### 2026-12-22 16:19 · Note

Fichiers aussi modifiés : solfege/core/storage.py (table passage_hands + migration) et main.py (open_passage prend la main).

### 2026-12-22 16:17 · Note

Nouvelles décisions de l'utilisateur.

- **Réglages du morceau** (engrenage) : tempo visé, découpage, retrait
- **Trois rubriques** : main gauche, main droite, mains ensemble, chacune avec son avancement sur le même découpage

### 2026-12-22 16:15 · Note

Choix d'interface.

- **« Ouvrir » supprimé** : toute la carte du morceau est touchable
- **« Continuer »** : lance directement le passage conseillé
- **Passages** : ligne touchable, crayon pour modifier, menu ••• pour la gestion

### 2026-12-22 16:13 · Note

Renommage demandé par l'utilisateur.

- **Nom affiché** : « Apprendre une partition » remplace « Carnet de travail »
- **Code** : noms internes (Notebook, pieces) inchangés

### 2026-12-22 16:13 · Pris (session 7053606e)
