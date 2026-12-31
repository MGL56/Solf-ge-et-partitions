---
titre: Le serveur lit les partitions avec homr
type: evolution
statut: fait
session: ea171e95-6615-501c-a3a0-c290d42661d2
fichiers: omr_server/app.py omr_server/read_pages.py omr_server/photo.py omr_server/Dockerfile omr_server/docker-compose.yml omr_server/mac.sh omr_server/README.md omr_server/requirements.txt omr_server/tests/test_app.py Taskfile.yml README.md docs/presentation/index.html
maj: 2026-12-31 11:41
---

# 115 · Le serveur lit les partitions avec homr

**Fait** · évolution · mis à jour le 2026-12-31 11:41

## Description

Le serveur du Mac lit les photos et les PDF avec homr, à la place d'Audiveris, moins juste.

- **Attendu** : même lecteur que sur le téléphone, même API pour l'appli
- **Attendu** : tourne sur un Mac M2 avec 8 Go, sans émulation
- **Attendu** : étapes courtes pour mettre à jour le serveur

## Journal

### 2026-12-31 11:41 · Fait

Le serveur lit les photos et les PDF avec homr, le lecteur du téléphone. Audiveris n'est plus utilisé.

- **Fait** : même API, donc rien à changer dans l'appli ; toutes les pages forment une seule partition
- **Fait** : `bash omr_server/mac.sh` installe ou met à jour le serveur sur un Mac, en gardant le jeton
- **Tests** : 21 tests du serveur ; image construite, deux photos et un PDF lus avec 2 à 3 Go de mémoire
- **Reste** : premier essai sur le Mac M2 ; ici, seule la présence de tous les paquets ARM a été vérifiée

### 2026-12-31 11:36 · Pris (session ea171e95)
