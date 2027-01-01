---
titre: Bouton de remarque : envoi direct, sans passer par l'appli Claude
type: evolution
statut: fait
session: c81e358c-6ccc-56b1-b157-5af846a28745
fichiers: solfege/core/remark_post.py solfege/platform/github_key.py solfege/ui/feedback.py tools/remarques.py tests/test_remark_post.py solfege/lang/en.json solfege/lang/de.json solfege/lang/es.json solfege/lang/it.json README.md CLAUDE.md
maj: 2027-01-01 14:47
---

# 136 · Bouton de remarque : envoi direct, sans passer par l'appli Claude

**Fait** · évolution · mis à jour le 2027-01-01 14:47

## Description

Demande de Maxime : avec le partage d'Android, il faut choisir le projet à chaque envoi.

- **Envoi** : un appui dépose textes et captures dans le dépôt privé MGL56/Pianauta-remarques, une issue par envoi
- **Clé GitHub** : une seule pour l'appli, à coller une fois ; elle peut lire le code et écrire des issues, rien d'autre
- **Lecture** : Maxime écrit « remarques » dans le projet, et Claude lance tools/remarques.py
- **Sans clé** : le partage vers l'appli Claude reste

## Journal

### 2027-01-01 14:47 · Fait

Les remarques partent en un appui dans un dépôt GitHub privé, sans quitter l'appli.

- **Réglages > Remarques > Ajouter une clé GitHub** : formulaire GitHub prérempli, clé à coller une fois
- **Une seule clé** : elle lit le code et écrit des issues ; gardée hors des sauvegardes (platform/github_key.py, à réutiliser pour le mode test du ticket 133)
- **Lecture** : tools/remarques.py affiche les envois et enregistre les captures ; consigne ajoutée à CLAUDE.md
- **Sans clé ou en cas d'échec** : le partage vers l'appli Claude reste possible
- **Tests** : suite complète réussie ; aller-retour réel avec le dépôt privé, parcours simulé sur ordinateur
- **Reste** : créer la clé et essayer sur le téléphone

### 2027-01-01 14:46 · Pris (session c81e358c)
