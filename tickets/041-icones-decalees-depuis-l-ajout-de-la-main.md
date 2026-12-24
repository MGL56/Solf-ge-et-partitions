---
titre: Icônes décalées depuis l'ajout de la main
type: bug
statut: fait
session: icones-textes
fichiers: assets/fonts/Icons.otf
maj: 2026-12-24 16:36
---

# 041 · Icônes décalées depuis l'ajout de la main

**Fait** · bug · mis à jour le 2026-12-24 16:36

## Description

Les deux tons des icônes ne se superposaient plus : toutes les icônes étaient décalées dans Icons.otf.

## Journal

### 2026-12-24 16:36 · Fait

Marges des dessins corrigées dans Icons.otf.

- **Cause** : l'ajout de la main a réenregistré la police sans remettre la marge gauche (lsb = xMin)
- **Tests** : les 40 dessins Phosphor sont identiques à la police d'origine

### 2026-12-24 16:36 · Pris (session icones-t)
