---
titre: Bouton de remarque : captures et notes réunies, envoyées à Claude
type: evolution
statut: fait
session: c81e358c-6ccc-56b1-b157-5af846a28745
fichiers: solfege/core/feedback.py solfege/ui/feedback.py solfege/platform/share.py main.py solfege/ui/screens/settings.py README.md
maj: 2027-01-01 14:33
---

# 131 · Bouton de remarque : captures et notes réunies, envoyées à Claude

**Fait** · évolution · mis à jour le 2027-01-01 14:33

## Description

Demande de Maxime : moins d'allers-retours entre l'appli et la discussion.

- **Bouton** sur tous les écrans, activé dans Réglages : capture automatique et remarque
- **Tout envoyer** : les remarques réunies, partagées directement vers l'appli Claude
- **À vérifier** sur le téléphone : ce que l'appli Claude accepte en partage, et dans quelle discussion ça arrive

## Journal

### 2027-01-01 14:33 · Fait

Un bouton sur tous les écrans capture l'écran, garde la remarque, puis envoie tout à Claude en une fois.

- **Réglages > Remarques** : à activer ; absent de la version Play Store
- **Fait** : pastille déplaçable, même par-dessus une fenêtre ; texte écrit au-dessus de chaque capture
- **Envoi** : partage d'Android vers l'appli Claude, sinon choix d'une autre appli
- **Pas de nouvel APK** : Python seulement, le mode test suffit
- **Tests** : suite complète réussie ; parcours simulé sur ordinateur, où l'envoi copie seulement le texte
- **Reste** : essayer l'envoi sur un téléphone, et voir dans quelle discussion il arrive

### 2027-01-01 14:30 · Pris (session c81e358c)
