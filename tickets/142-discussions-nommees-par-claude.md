---
titre: Discussions nommées par Claude
type: evolution
statut: fait
session: 3387834e-c039-5a57-a5cd-30e8ed40414b
fichiers: solfege/core/talks.py tools/remarques.py tests/test_talks.py CLAUDE.md README.md
maj: 2027-01-01 16:39
---

# 142 · Discussions nommées par Claude

**Fait** · évolution · mis à jour le 2027-01-01 16:39

## Description

Les discussions de l'appli portent le début du message ou « 2 remarques » : Claude leur donne un titre court qui les résume.

- **Écrans** : la liste et le haut de la discussion
- **Anciennes discussions** : à renommer aussi

## Journal

### 2027-01-01 16:39 · Fait

Claude donne à chaque discussion un titre court, affiché dans la liste et en haut de la discussion.

- **Fait** : --title dans tools/remarques.py, 36 caractères au plus pour tenir sur la ligne
- **Choix** : le titre est un jalon GitHub de l'issue, car changer le titre de l'issue relancerait la tâche
- **Tests** : suite complète réussie (762, 1 ignoré) ; titre posé pour de vrai sur la discussion 14, sans relance
- **Reste** : nommer les anciennes discussions après la fusion

### 2027-01-01 16:35 · Pris (session 3387834e)
