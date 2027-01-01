---
titre: Discussion : réponse renvoyée en double après une coupure réseau
type: bug
statut: a-faire
session:
fichiers:
maj: 2027-01-01 20:43
---

# 164 · Discussion : réponse renvoyée en double après une coupure réseau

**À faire** · bug · mis à jour le 2027-01-01 20:43

## Description

Si le réseau coupe juste après le dépôt d'une réponse, l'appli la croit perdue alors que GitHub l'a reçue.

- **Cause** : dans remark_post.reply, le message est déposé, puis l'issue est modifiée ; un échec de cette deuxième étape rend le message à la barre
- **Effet** : en le renvoyant, il arrive deux fois
- **Trouvé** en lisant le code pour le ticket 163, pas observé

## Journal
