---
titre: Ne plus montrer d'erreur du serveur
type: bug
statut: fait
session: ea171e95-6615-501c-a3a0-c290d42661d2
fichiers: main.py solfege/core/library.py solfege/ui/screens/score.py tests/test_page_reader.py README.md
maj: 2026-12-29 22:08
---

# 101 · Ne plus montrer d'erreur du serveur

**Fait** · bug · mis à jour le 2026-12-29 22:08

## Description

En ouvrant une partition, l'appli demande encore un son au serveur s'il a été configuré un jour, et affiche une erreur quand il ne répond pas.

- **Attendu** : avec « Sur le téléphone », le serveur n'est jamais contacté
- **Attendu** : aucune erreur du serveur à l'écoute, ni sur les anciens imports en échec

## Journal

### 2026-12-29 22:08 · Fait

L'appli ne parle plus du serveur quand le téléphone fait tout.

- **Cause** : l'adresse du serveur enregistrée suffisait pour lui demander un son à chaque ouverture d'une partition
- **Fait** : avec « Sur le téléphone », le serveur n'est jamais contacté ; les anciennes erreurs sont remplacées par une invitation à réessayer
- **Fait** : avec « Mon serveur », un son qu'il ne rend pas ne s'affiche plus ; un import raté reste expliqué
- **Tests** : suite complète ; ouverture d'une partition avec un serveur éteint, dans les deux modes

### 2026-12-29 22:07 · Pris (session ea171e95)
