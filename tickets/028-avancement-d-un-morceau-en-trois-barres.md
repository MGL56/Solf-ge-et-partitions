---
titre: Avancement d'un morceau en trois barres
type: evolution
statut: fait
session: 7053606e-ee44-4a5b-894a-6160a60b9656
fichiers: solfege/ui/screens/pieces.py solfege/core/pieces.py tests/test_practice.py
maj: 2026-12-22 16:29
---

# 028 · Avancement d'un morceau en trois barres

**Fait** · évolution · mis à jour le 2026-12-22 16:29

## Description

Montrer l'avancement avec seulement trois barres pleines : main gauche, main droite, mains ensemble.

- **Remplace** : les segments par passage du ticket 027

## Journal

### 2026-12-22 16:29 · Note

Retouche demandée : les trois barres sont côte à côte (sous les onglets dans un morceau). 188 tests OK, vérifié sur le Pixel 9a.

### 2026-12-22 16:26 · Fait

L'avancement d'un morceau tient en trois barres pleines : main gauche, main droite, mains ensemble.

- **Fait** : même affichage dans la liste des morceaux et en haut d'un morceau (les segments par passage et le texte de résumé ont disparu)
- **Calcul** : un passage en cours compte pour la part du tempo visé déjà atteinte
- **Tests** : 188 OK, vérifié sur le Pixel 9a (barres vides, aucune séance notée) et sous Xvfb (barres remplies)
- **Reste** : commit

### 2026-12-22 16:24 · Pris (session 7053606e)
