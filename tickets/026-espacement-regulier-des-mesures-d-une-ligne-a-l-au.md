---
titre: Espacement régulier des mesures d'une ligne à l'autre
type: evolution
statut: fait
session: 7e645df7-dceb-48ad-b84e-2befd450b51f
fichiers: solfege/core/engrave.py tests/test_scores.py
maj: 2026-12-22 16:04
---

# 026 · Espacement régulier des mesures d'une ligne à l'autre

**Fait** · évolution · mis à jour le 2026-12-22 16:04

## Description

Éviter qu'une mesure soit seule et étirée à côté d'une ligne semblable de deux mesures.

- **Serrer** : accepter environ 10 % de moins pour faire tenir une mesure de plus
- **Équilibrer** : choisir les coupures de lignes sur l'ensemble de la partition

## Journal

### 2026-12-22 16:04 · Fait

L'espacement des mesures est régulier d'une ligne à l'autre.

- **Fait** : coupures de lignes choisies sur toute la partition ; notes serrées de 12 % au plus
- **Résultat** : exemple en portrait, 2 mesures par ligne ; seules les mesures chargées restent seules
- **Tests** : 186 tests OK (7 nouveaux), rendu vérifié en portrait et en paysage sur ordinateur

### 2026-12-22 16:03 · Pris (session 7e645df7)
