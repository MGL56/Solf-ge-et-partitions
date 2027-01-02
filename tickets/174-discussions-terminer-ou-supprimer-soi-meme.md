---
titre: Discussions : terminer ou supprimer soi-même
type: evolution
statut: fait
session: 3e657c2a-83af-50be-9a11-c598a20a9825
fichiers: solfege/ui/talks.py solfege/core/talks.py solfege/core/remark_post.py solfege/ui/feedback.py tests/test_talks.py
maj: 2027-01-02 09:07
---

# 174 · Discussions : terminer ou supprimer soi-même

**Fait** · évolution · mis à jour le 2027-01-02 09:07

## Description

Maxime veut pouvoir terminer à la main une discussion, ou en supprimer (discussion 35 de l'appli).

## Journal

### 2027-01-02 09:07 · Fait

Chaque discussion a un menu « ••• » pour la terminer ou la supprimer.

- **Fait** : menu dans la liste et en haut d'une discussion ; confirmation avant de supprimer, message si GitHub ne répond pas
- **Terminer** : ferme l'issue ; un nouveau message la rouvre
- **Supprimer** : ferme l'issue avec l'étiquette « supprimé » et efface la copie du téléphone ; l'issue reste sur GitHub, que la clé ne peut pas effacer
- **Outil** : --reply refuse une discussion supprimée, --show signale une discussion terminée
- **Aussi modifiés** : tools/remarques.py, CLAUDE.md, README, traductions
- **Tests** : 1155 réussis, 5 ignorés ; menu, échec et suppression essayés dans l'appli avec un GitHub simulé
- **Reste** : essai sur le téléphone

### 2027-01-02 09:04 · Pris (session 3e657c2a)
