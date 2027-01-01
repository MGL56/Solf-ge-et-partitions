---
titre: Remarques : récupérées et traitées automatiquement
type: evolution
statut: fait
session: 4dadab83-847d-5974-b10b-c52287711222
fichiers: tools/remarques.py tests/test_remark_post.py CLAUDE.md README.md
maj: 2027-01-01 15:03
---

# 137 · Remarques : récupérées et traitées automatiquement

**Fait** · évolution · mis à jour le 2027-01-01 15:03

## Description

Maxime veut que ses remarques soient traitées dès l'envoi, sans écrire « remarques ».

- **Déclenchement** : l'arrivée d'un envoi dans Pianauta-remarques lance une tâche Claude
- **Une seule fois** : un envoi pris en charge est marqué, les autres sessions ne le reprennent pas
- **Fusion** : toujours sur accord

## Journal

### 2027-01-01 15:03 · Fait

Chaque envoi de remarques peut lancer seul une tâche Claude, et n'est traité qu'une fois.

- **Fait** : tâche « Remarques de l'appli » dans le projet, --take dans tools/remarques.py, consigne dans CLAUDE.md, message de l'appli après l'envoi
- **Tests** : suite complète réussie (724), essai réel sur le dépôt des remarques
- **Reste** : Maxime ajoute le déclencheur GitHub (Issue, edited) à la tâche, puis mesurer le délai

### 2027-01-01 15:03 · Note

La tâche « Remarques de l'appli » existe dans le projet ; il manque son déclencheur GitHub, à ajouter par Maxime.

- **Déclencheur** : événement « Issue », action « edited », dépôt Pianauta-remarques. L'appli renomme l'envoi quand toutes les captures sont là, donc un seul départ par envoi
- **Étiquette** : --take marque l'envoi « pris en charge »
- **Tests** : suite complète réussie, essai réel de --take et --close sur le dépôt

### 2027-01-01 15:01 · Pris (session 4dadab83)
