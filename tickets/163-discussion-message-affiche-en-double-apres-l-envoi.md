---
titre: Discussion : message affiché en double après l'envoi
type: bug
statut: fait
session: 70e66450-08cc-5b0d-bef3-a48dcd6bb212
fichiers: solfege/ui/feedback.py solfege/core/talks.py tests/test_talks.py
maj: 2027-01-01 20:43
---

# 163 · Discussion : message affiché en double après l'envoi

**Fait** · bug · mis à jour le 2027-01-01 20:43

## Description

Un message envoyé apparaît deux fois dans sa discussion, alors que GitHub n'en a reçu qu'un (discussion 27 de l'appli).

- **Cause** : la discussion est relue pendant la fin de l'envoi, le message y est déjà, puis l'appli ajoute sa propre copie
- **Attendu** : une seule bulle, du début à la fin de l'envoi
- **Déjà en double** : la copie en trop disparaît au lancement suivant

## Journal

### 2027-01-01 20:43 · Fait

Un message envoyé ne s'affiche plus qu'une fois.

- **Fait** : pendant l'envoi, la discussion relue n'ajoute plus le message déjà présent sur GitHub ; même chose pour une discussion tout juste créée
- **Fait** : les copies déjà en double disparaissent au lancement suivant
- **Tests** : suite complète ; envoi rejoué avec un faux GitHub, double avant le correctif, plus de double après
- **Reste** : essai sur le téléphone

### 2027-01-01 20:42 · Pris (session 70e66450)
