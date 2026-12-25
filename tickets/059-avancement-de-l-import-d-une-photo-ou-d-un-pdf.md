---
titre: Avancement de l'import d'une photo ou d'un PDF
type: bug
statut: fait
session: ea171e95-6615-501c-a3a0-c290d42661d2
fichiers: solfege/core/omr_client.py solfege/core/library.py solfege/ui/widgets.py solfege/ui/server_dialog.py solfege/ui/screens/library.py tests/test_scores.py
maj: 2026-12-25 10:25
---

# 059 · Avancement de l'import d'une photo ou d'un PDF

**Fait** · bug · mis à jour le 2026-12-25 10:25

## Description

Après une photo, la carte reste sur « Envoi au serveur… » sans rien montrer.

- **Envoi** : aucun pourcentage, tout part en une seule requête
- **Serveur muet** : l'appli attend jusqu'à 5 minutes avant de le dire
- **Attendu** : barre d'avancement, et message clair en quelques secondes si le serveur ne répond pas

## Journal

### 2026-12-25 10:25 · Fait

L'import d'une photo ou d'un PDF montre son avancement.

- **Fait** : pourcentage envoyé et barre ; barre animée quand la durée est inconnue, page en cours sinon
- **Fait** : le serveur est interrogé avant l'envoi ; s'il ne répond pas, message en une dizaine de secondes au lieu de 5 minutes
- **Fait** : la fenêtre du serveur dit ce qui marche sans lui
- **Tests** : 318 tests OK ; parcours dans l'appli avec un faux serveur lent
- **Reste** : essai sur téléphone ; la lecture des photos demande toujours le serveur

### 2026-12-25 10:24 · Pris (session ea171e95)
