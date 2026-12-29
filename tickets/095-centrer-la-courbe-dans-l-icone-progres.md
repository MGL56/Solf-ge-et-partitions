---
titre: Centrer la courbe dans l'icône Progrès
type: bug
statut: fait
session: 358d8b25-0ef0-5f14-a23a-021234aa3c0d
fichiers: assets/fonts/Icons.otf
maj: 2026-12-29 17:38
---

# 095 · Centrer la courbe dans l'icône Progrès

**Fait** · bug · mis à jour le 2026-12-29 17:38

## Description

La courbe est décalée vers la gauche dans sa pastille.

- **Attendu** : dessin au milieu, comme les autres icônes

## Journal

### 2026-12-29 17:38 · Fait

La courbe est au milieu de sa pastille, comme les autres icônes.

- **Cause** : marge gauche des deux dessins mise à 0 dans Icons.otf lors du ticket 094 de l'icône
- **Fait** : marge corrigée (lsb = xMin), les deux tons sont aussi réalignés
- **Tests** : 468 passed, 6 skipped in 31.82s ; centrage mesuré sur l'accueil : 3 pixels d'écart avant, 0 après
- **Reste** : essai sur téléphone

### 2026-12-29 17:37 · Pris (session 358d8b25)
