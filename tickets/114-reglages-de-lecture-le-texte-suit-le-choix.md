---
titre: Réglages de lecture : le texte suit le choix
type: bug
statut: fait
session: ea171e95-6615-501c-a3a0-c290d42661d2
fichiers: solfege/ui/server_dialog.py solfege/lang/en.json solfege/lang/de.json solfege/lang/it.json solfege/lang/es.json
maj: 2026-12-31 11:35
---

# 114 · Réglages de lecture : le texte suit le choix

**Fait** · bug · mis à jour le 2026-12-31 11:35

## Description

Dans « Lire les photos et les PDF », choisir « Sur le téléphone » ou « Mon serveur » laisse le même texte à l'écran.

- **Attendu, téléphone** : une explication courte, sans réglage du serveur
- **Attendu, serveur** : adresse, jeton et test de connexion ; ce qui est saisi est gardé quand on change de choix

## Journal

### 2026-12-31 11:35 · Fait

La fenêtre de lecture ne montre plus que ce qui concerne le choix fait.

- **Fait, téléphone** : une explication courte, avec le téléchargement s'il reste à faire
- **Fait, « Mon Mac »** : plus de champ d'adresse ni de jeton, ceux déjà enregistrés servent ; ils reviennent s'ils manquent, ou après un test en échec
- **Fait** : l'adresse et le jeton restent sur le téléphone, jamais dans le code, car le dépôt est public
- **Tests** : textes et traductions ; fenêtre essayée sur ordinateur dans chaque cas

### 2026-12-31 11:33 · Pris (session ea171e95)
