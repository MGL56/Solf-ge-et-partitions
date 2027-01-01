---
titre: Mode test : mettre à jour l'appli sans passer par les Réglages
type: evolution
statut: fait
session: 5a05462c-b91a-5fb2-98a9-96664c9e653d
fichiers: solfege/core/dev_code.py solfege/ui/dev_card.py solfege/ui/talks.py main.py tests/test_dev_code.py README.md CLAUDE.md solfege/lang/de.json solfege/lang/en.json solfege/lang/es.json solfege/lang/it.json
maj: 2027-01-01 16:49
---

# 145 · Mode test : mettre à jour l'appli sans passer par les Réglages

**Fait** · évolution · mis à jour le 2027-01-01 16:49

## Description

Maxime trouve pénible d'ouvrir les Réglages à chaque nouvelle version du code.

- **Accueil** : une fenêtre propose la nouvelle version, une seule fois par version
- **Discussions avec Claude** : un bouton de mise à jour tant qu'elle n'est pas installée
- **Un seul toucher** : téléchargement, installation et redémarrage s'enchaînent
- **Prévenir** : Claude écrit dans l'appli dès qu'un travail est fusionné et prêt à tester

## Journal

### 2027-01-01 16:49 · Fait

L'appli propose elle-même chaque nouvelle version du mode test.

- **Fait** : une fenêtre sur l'accueil, une fois par version, et un bouton dans les discussions tant qu'elle n'est pas installée
- **Fait** : un seul toucher télécharge, installe et redémarre ; une réponse commencée est gardée
- **Fait** : le nombre sur la pastille disparaît dès qu'une discussion est lue
- **Tests** : suite complète réussie (755, 10 ignorés faute d'OpenCV et de homr), parcours simulé sur ordinateur, échec compris
- **Reste** : vérifier le redémarrage sur le téléphone

### 2027-01-01 16:46 · Pris (session 5a05462c)
