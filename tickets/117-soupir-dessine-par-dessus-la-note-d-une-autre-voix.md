---
titre: Soupir dessiné par-dessus la note d'une autre voix
type: bug
statut: fait
session: 48d5b261-2a29-5e86-b05b-e29b86fb69aa
fichiers: solfege/core/engrave.py tests/test_scores.py
maj: 2026-12-31 13:04
---

# 117 · Soupir dessiné par-dessus la note d'une autre voix

**Fait** · bug · mis à jour le 2026-12-31 13:04

## Description

Quand deux voix se superposent sur une portée, le silence de l'une est dessiné sur la note de l'autre.

- **Exemple** : « La dispute », main gauche : soupir collé sur la blanche pointée
- **Attendu** : le silence se place au-dessus (ou en dessous) de la note, comme sur le papier

## Journal

### 2026-12-31 13:04 · Fait

Le silence d'une voix ne se dessine plus sur la note de l'autre voix.

- **Fait** : il monte (ou descend) jusqu'à dégager la note, et la portée lui laisse la place ; vaut aussi pour l'impression
- **Fait** : le point d'un silence pointé suit le silence
- **Constat** : lecture de la photo et son corrects, seul le dessin était en cause ; aucune partition à rescanner
- **Tests** : 5 cas ajoutés, suite complète

### 2026-12-31 13:04 · Pris (session 48d5b261)
