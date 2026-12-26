---
titre: Planning : seulement les réglages, avec un bouton Enregistrer
type: evolution
statut: fait
session: 029200b2-b4bc-5da2-9f09-32ad072c0e2b
fichiers: solfege/ui/screens/plan.py solfege/core/planning.py tests/test_planning.py README.md docs/presentation/index.html
maj: 2026-12-25 14:57
---

# 065 · Planning : seulement les réglages, avec un bouton Enregistrer

**Fait** · évolution · mis à jour le 2026-12-25 14:57

## Description

L'écran Planning ne doit servir qu'à régler le planning.

- **Accès retirés** : plus rien n'y lance le travail d'un morceau.
- **Enregistrer** : les réglages ne changent qu'avec le bouton, pour le solfège comme pour les morceaux.

## Journal

### 2026-12-25 14:57 · Fait

L'écran Planning ne sert plus qu'à régler le planning.

- **Accès retirés** : le programme des morceaux est un simple texte, sous les réglages ; plus de bouton vers les morceaux.
- **Enregistrer** : bouton en bas des deux onglets ; rien n'est appliqué avant. En quittant avec des changements, l'appli demande quoi en faire.
- **Assiduité** : calculée sur le planning enregistré, pas sur le brouillon.
- **Lancer le travail** : accueil (« Reprendre ») et « Apprendre un morceau », inchangés.
- **Tests** : suite complète, parcours vérifié sous Xvfb.
- **Reste** : essai sur téléphone ; capture du README et de la présentation à refaire.

### 2026-12-25 14:55 · Pris (session 029200b2)
