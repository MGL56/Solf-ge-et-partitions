---
titre: Morceaux : distinguer l'état et le niveau
type: evolution
statut: fait
session: c81e358c-6ccc-56b1-b157-5af846a28745
fichiers: solfege/ui/screens/library.py solfege/ui/screens/catalogue.py README.md docs/presentation
maj: 2026-12-31 11:39
---

# 114 · Morceaux : distinguer l'état et le niveau

**Fait** · évolution · mis à jour le 2026-12-31 11:39

## Description

Les pastilles « En cours » et « Intermédiaire » se ressemblent, alors que l'une dit que le morceau est commencé et l'autre sa difficulté.

- **Niveau** : petite jauge et texte, sur toutes les cartes
- **État** : barre d'avancement, seulement si le morceau est commencé
- **À vérifier** : les autres écrans qui montrent les deux

## Journal

### 2026-12-31 11:39 · Fait

Le niveau et l'avancement ne se ressemblent plus dans Morceaux et le Catalogue.

- **Niveau** : petite jauge grise à quatre barres, sur toutes les cartes
- **État** : ligne « En cours » et barre bleue, seulement si le morceau est commencé (vert une fois au tempo)
- **Textes** : README et captures 10, 12 et 21
- **Tests** : 689 réussis, 6 ignorés ; parcours complet joué sur ordinateur
- **Reste** : essai sur un téléphone

### 2026-12-31 11:37 · Pris (session c81e358c)
