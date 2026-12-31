---
titre: Serveur sur le Mac, sans Docker
type: evolution
statut: fait
session: ea171e95-6615-501c-a3a0-c290d42661d2
fichiers: omr_server/mac.sh omr_server/app.py omr_server/README.md omr_server/tests/test_app.py omr_server/tests/test_mac.py solfege/ui/server_dialog.py solfege/lang/en.json solfege/lang/de.json solfege/lang/it.json solfege/lang/es.json README.md
maj: 2026-12-31 11:47
---

# 116 · Serveur sur le Mac, sans Docker

**Fait** · évolution · mis à jour le 2026-12-31 11:47

## Description

Le serveur de lecture tourne directement sur le Mac, sans Docker, trop gourmand.

- **Attendu** : une seule commande pour installer et mettre à jour, une autre pour tout retirer
- **Attendu** : presque aucune mémoire quand il ne lit pas
- **Attendu** : l'adresse et le jeton à saisir dans l'appli sont affichés

## Journal

### 2026-12-31 11:47 · Fait

Une seule commande installe le serveur sur un Mac, sans Docker.

- **Fait** : installation dans un seul dossier, lancement à l'ouverture de session, mise à jour et retrait par la même commande
- **Fait** : l'adresse et le jeton à saisir sont affichés ; le jeton est gardé d'une mise à jour à l'autre
- **Mesuré sur Linux** : 60 Mo de mémoire au repos, 920 Mo au plus pendant une lecture
- **Tests** : suites de l'appli et du serveur ; commande essayée sur Linux avec de fausses commandes macOS (installation, mise à jour, port occupé, retrait)
- **Reste** : premier essai sur le vrai Mac M2

### 2026-12-31 11:44 · Pris (session ea171e95)
