---
titre: Ajout d'une partition : titre obligatoire, sans nom d'exemple
type: evolution
statut: fait
session: a81a9335-ddbb-5ac8-b241-7c446697150c
fichiers: solfege/ui/screens/compose.py solfege/ui/widgets.py solfege/ui/screens/library.py solfege/core/composer.py
maj: 2026-12-29 16:50
---

# 093 · Ajout d'une partition : titre obligatoire, sans nom d'exemple

**Fait** · évolution · mis à jour le 2026-12-29 16:50

## Description

Le titre était prérempli avec un nom d'exemple, facile à laisser par oubli.

- **Attendu** : champ vide, nom d'exemple en filigrane, étoile pour montrer qu'il est obligatoire
- **Attendu** : message clair si l'on continue sans titre
- **Aussi** : même règle pour le nom d'une partition photographiée

## Journal

### 2026-12-29 16:50 · Fait

Le titre d'une partition ajoutée commence vide et il est obligatoire.

- **Fait** : écriture d'une partition et nom d'une partition photographiée, avec « Exemple : Petite valse » en filigrane et une étoile rouge
- **Fait** : sans titre, un message rouge s'affiche sous le champ et le curseur y revient
- **À savoir** : un fichier importé garde son propre nom ; titre effacé puis retour, l'ancien est gardé
- **Tests** : 469 tests OK, essai sur ordinateur en clair et en sombre
- **Reste** : essai sur téléphone

### 2026-12-29 16:49 · Pris (session a81a9335)
