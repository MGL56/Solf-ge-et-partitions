---
titre: Jouer un morceau en entier sans l'apprendre
type: evolution
statut: fait
session: c3b2888a-4ad7-5f73-95f3-24f706e40b22
fichiers: solfege/core/pieces.py solfege/core/listening.py solfege/ui/screens/pieces.py solfege/ui/screens/library.py solfege/ui/screens/score.py solfege/core/tour.py solfege/lang main.py tools/demo_data.py tests/test_listening.py tests/test_practice.py README.md
maj: 2026-12-31 13:10
---

# 119 · Jouer un morceau en entier sans l'apprendre

**Fait** · évolution · mis à jour le 2026-12-31 13:10

## Description

Jouer soi-même toute la partition au piano, sans découpage en passages ni suivi d'apprentissage.

- **Bouton** : « Jouer », à côté d'« Écouter », « Apprendre » et « Imprimer »
- **Voisin** : le ticket 012 (barre qui avance et écoute du piano), dont l'écran est réutilisé

## Journal

### 2026-12-31 13:10 · Fait

« Jouer » ouvre tout le morceau au piano, sans découpage ni suivi d'apprentissage.

- **Fait** : écran « play » (PieceScreen), même barre et même écoute que pour un passage, reprises comprises ; la ligne jouée monte en haut
- **Fait** : bouton dans Morceaux, le Catalogue et le menu d'une partition ; « Apprendre » prend l'icône de diplôme
- **À savoir** : le tempo choisi est partagé avec « Écouter » ; le temps joué compte dans Progrès
- **Dépend** de la ligne de boutons en icônes (fil « Réunir partitions et morceaux »)
- **Tests** : 691 réussis, 10 ignorés ; morceau joué du début à la fin sur ordinateur, sans micro
- **Reste** : essai au piano sur un téléphone

### 2026-12-31 13:06 · Pris (session c3b2888a)
