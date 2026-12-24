---
titre: Aide et suggestions : proposer une idée, signaler un problème, poser une question
type: evolution
statut: fait
session: 37d68dbd-9249-591e-83da-ee94cd3f06d3
fichiers: assets/fonts/Icons.otf solfege/core/support.py solfege/ui/screens/support.py solfege/ui/screens/home.py solfege/ui/screens/settings.py solfege/ui/widgets.py solfege/platform/crash_report.py main.py tests/test_support.py README.md
maj: 2026-12-24 18:26
---

# 052 · Aide et suggestions : proposer une idée, signaler un problème, poser une question

**Fait** · évolution · mis à jour le 2026-12-24 18:26

## Description

Une rubrique dans l'appli pour aider les utilisateurs et recevoir leurs retours.

- **Écran** : « Aide et suggestions », ouvert depuis l'accueil et les Réglages
- **Messages** : idée, problème ou question, envoyés par e-mail depuis l'appli de messagerie du téléphone
- **Réponses courantes** : quelques questions fréquentes, lisibles hors ligne
- **Attendu** : l'adresse de contact de l'appli, choisie dans le ticket de publication

## Journal

### 2026-12-24 18:26 · Note

Adresse de contact remplie : l'adresse Gmail de Maxime, à titre provisoire.

- **Reste** : la remplacer par une adresse dédiée avant la publication sur le Play Store

### 2026-12-24 18:13 · Note

Objet des e-mails : reprend le titre de l'appli, donc Lignote dès que la PR 22 l'apporte.

### 2026-12-24 17:48 · Fait

Rubrique « Aide et suggestions » ajoutée, ouverte depuis l'accueil et les Réglages.

- **Fait** : trois messages prêts à compléter (idée, problème, question), sept réponses courantes, quatre icônes
- **Reste** : remplir CONTACT_EMAIL dans solfege/core/support.py ; vide, le téléphone propose un partage sans destinataire
- **Reste** : essayer l'ouverture de la messagerie sur un vrai téléphone
- **Dépend de** : la PR 22, dont le partage du rapport d'erreur est réutilisé et enverra aussi à cette adresse
- **Numéro** : 052, car le 051 est réservé à la séance des grands débutants
- **Tests** : 311 passent, 4 ignorés ; écrans vérifiés sur ordinateur

### 2026-12-24 17:48 · Pris (session 37d68dbd)

### 2026-12-24 17:46 · Pris (session 37d68dbd)
