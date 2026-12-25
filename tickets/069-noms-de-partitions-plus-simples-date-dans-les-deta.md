---
titre: Noms de partitions plus simples, date dans les détails
type: evolution
statut: fait
session: 9c0c6359-5db5-510a-9a75-83f8084292f1
fichiers: solfege/core/library.py solfege/ui/screens/library.py main.py tests/test_scores.py
maj: 2026-12-25 20:20
---

# 069 · Noms de partitions plus simples, date dans les détails

**Fait** · évolution · mis à jour le 2026-12-25 20:20

## Description

Une partition photographiée s'appelait « Partition photographiée le 25/12 à 20:10 » : trop long.

- **Nom** : « Partition 1 », « Partition 2 »... proposé au moment de la photo, toujours modifiable
- **Date** : sous le nom, avec le nombre de mesures
- **Partitions déjà importées** : les anciens noms automatiques sont raccourcis, ceux choisis à la main ne changent pas

## Journal

### 2026-12-25 20:20 · Fait

Les photos s'appellent « Partition 1 », « Partition 2 »... et la date est sous le nom.

- **Nom** : proposé avec le premier numéro libre après le dernier, toujours modifiable
- **Date** : « 16 mesures · 25 décembre », pour toutes les partitions importées
- **Anciens noms** : raccourcis au démarrage ; ceux choisis à la main ne changent pas
- **Tests** : 368 passent, 2 ignorés ; écran vérifié sur ordinateur

### 2026-12-25 20:19 · Pris (session 9c0c6359)
