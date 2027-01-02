---
titre: Valider les fusions depuis l'appli, pour tous les fils
type: evolution
statut: fait
session: 78ef26b8-20cc-5a55-a411-3c9a3a6df3a2
fichiers: CLAUDE.md README.md tools/remarques.py solfege/core/talks.py solfege/ui/talks.py solfege/ui/feedback.py tests/test_talks.py tests/test_remark_post.py
maj: 2027-01-02 07:46
---

# 170 · Valider les fusions depuis l'appli, pour tous les fils

**Fait** · évolution · mis à jour le 2027-01-02 07:46

## Description

Les boutons d'envoi et de fusion arrivent aussi dans l'appli, et un appui vérifié vaut accord.

- **Accord** : « Désormais, tous les fils », sur une carte du fil, le 2 janvier
- **Nouvelle discussion** : un fil qui n'en a pas dans l'appli en ouvre une pour poser sa question
- **Pastille** : elle signale aussi une question arrivée sans message de sa part

## Journal

### 2027-01-02 07:46 · Fait

Un appui vérifié dans l'appli vaut accord pour envoyer et fusionner, dans tous les fils.

- **Fait** : règle dans CLAUDE.md, à la demande de l'utilisateur (carte du fil, 2 janvier)
- **Fait** : --open dans tools/remarques.py, pour poser une question dans une nouvelle discussion
- **Fait** : l'appli relit les discussions toutes les 2 minutes même sans réponse attendue
- **Tests** : suite complète réussie (1132, 5 ignorés), affichage vérifié sur ordinateur
- **Reste** : voir sur le téléphone une question arrivée sans message de sa part

### 2027-01-02 07:45 · Pris (session 78ef26b8)
