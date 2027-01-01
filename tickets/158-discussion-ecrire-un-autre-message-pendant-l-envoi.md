---
titre: Discussion : écrire un autre message pendant l'envoi du premier
type: bug
statut: fait
session: f17d7263-cd44-5aed-896e-e4a8e8a7fab2
fichiers: solfege/ui/talks.py solfege/ui/feedback.py solfege/core/feedback.py solfege/core/outbox.py tests/test_outbox.py
maj: 2027-01-01 18:57
---

# 158 · Discussion : écrire un autre message pendant l'envoi du premier

**Fait** · bug · mis à jour le 2027-01-01 18:57

## Description

Juste après l'envoi d'un message, la barre pour écrire manque ou est grisée tant que l'envoi n'est pas fini (discussion 23 de l'appli).

- **Attendu** : écrire et envoyer la suite tout de suite, les messages partent l'un après l'autre
- **En cas d'échec** : rien n'est perdu, les textes reviennent dans la barre

## Journal

### 2027-01-01 18:57 · Fait

On peut écrire et envoyer la suite pendant qu'un message part.

- **Fait** : les messages partent l'un après l'autre (`solfege/core/outbox.py`), aussi dans une discussion pas encore créée
- **Échec ou appli fermée** : les textes et les captures reviennent dans la barre, devant ce qui a été écrit depuis
- **Tests** : suite complète, 785 réussis ; écran piloté avec un faux réseau lent, puis en panne
- **Reste** : essai sur le téléphone

### 2027-01-01 18:55 · Pris (session f17d7263)
