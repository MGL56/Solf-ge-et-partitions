---
titre: Ampoule : appui long pour capturer, et réserve de captures
type: evolution
statut: fait
session: f8bfcaa7-38b2-5712-8883-b620098bcdfb
fichiers: solfege/ui/feedback.py solfege/ui/talks.py solfege/ui/captures.py solfege/core/feedback.py tests/test_feedback.py README.md solfege/lang/de.json solfege/lang/en.json solfege/lang/es.json solfege/lang/it.json
maj: 2027-01-01 17:50
---

# 156 · Ampoule : appui long pour capturer, et réserve de captures

**Fait** · évolution · mis à jour le 2027-01-01 17:50

## Description

Demande de Maxime (discussion 22) : capturer l'écran par un appui long sur l'ampoule, et garder les images dans une réserve.

- **Appui long** : capture l'écran sans changer de page, autant de fois que voulu
- **Appui court** : ouvre les discussions, sans capturer
- **Bouton appareil photo** d'un message : choisir les images de la réserve à joindre

## Journal

### 2027-01-01 17:50 · Fait

Un appui long sur l'ampoule garde l'écran dans une réserve, d'où on joint les images aux messages.

- **Fait** : appui court pour ouvrir les discussions, sans capture ; appui long pour capturer sans quitter l'écran
- **Fait** : l'appareil photo d'un message ouvre la réserve (joindre ou supprimer plusieurs images), avec leur nombre
- **Fait** : une capture retirée du message retourne dans la réserve ; envoyée, elle en sort
- **Tests** : suite complète réussie (778, 6 ignorés), parcours simulé sur ordinateur en clair et en sombre
- **Reste** : essayer l'appui long sur le téléphone

### 2027-01-01 17:46 · Pris (session f8bfcaa7)
