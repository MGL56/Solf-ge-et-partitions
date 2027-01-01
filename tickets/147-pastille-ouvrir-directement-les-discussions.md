---
titre: Pastille : ouvrir directement les discussions
type: evolution
statut: fait
session: 3a4a6bec-0875-54a8-9e84-b8631a226e55
fichiers: solfege/ui/feedback.py solfege/ui/talks.py README.md solfege/lang/de.json solfege/lang/en.json solfege/lang/es.json solfege/lang/it.json
maj: 2027-01-01 16:59
---

# 147 · Pastille : ouvrir directement les discussions

**Fait** · évolution · mis à jour le 2027-01-01 16:59

## Description

Toucher la pastille ouvre la fenêtre « Écrire à Claude », jugée inutile : afficher plutôt les discussions.

- **Pastille** : capture l'écran et ouvre la liste des discussions
- **Nouveau message** : s'écrit en bas de la liste, avec la capture jointe
- **Fenêtre « Écrire à Claude »** : supprimée

## Journal

### 2027-01-01 16:59 · Fait

Toucher la pastille ouvre directement les discussions.

- **Fait** : le nouveau message s'écrit en bas de la liste, la capture déjà jointe ; la fenêtre « Écrire à Claude » est supprimée
- **Fait** : la capture est oubliée si on quitte la liste ou ouvre une discussion sans rien écrire
- **Fait** : après un échec d'envoi, le message revient sous la liste
- **Tests** : suite complète réussie (755, 10 ignorés), parcours simulé sur ordinateur, échec d'envoi compris
- **Reste** : vérifier sur le téléphone

### 2027-01-01 16:55 · Pris (session 3a4a6bec)
