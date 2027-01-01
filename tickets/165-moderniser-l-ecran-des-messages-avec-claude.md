---
titre: Moderniser l'écran des messages avec Claude
type: evolution
statut: fait
session: 51723ab7-036c-5634-8455-706919863991
fichiers: solfege/ui/talks.py solfege/platform/native_text.py
maj: 2027-01-01 21:17
---

# 165 · Moderniser l'écran des messages avec Claude

**Fait** · évolution · mis à jour le 2027-01-01 21:17

## Description

Maxime trouve l'interface des messages archaïque (discussion 27 de l'appli).

- **But** : une messagerie actuelle, sans changer le fonctionnement
- **À voir** : barre du haut, liste, bulles, barre de saisie, fenêtre Android

## Journal

### 2027-01-01 21:17 · Fait

Nouvel écran des messages, accepté par Maxime.

- **Fait** : barre arrondie, bulles, liste, ampoule en haut à droite
- **Tests** : suite complète et émulateur Android 16

### 2027-01-01 21:16 · Note

Nouvel écran envoyé pour essai, pas encore fusionné.

- **Fait** : barre de saisie arrondie (Kivy et Android), bulles à la taille du texte, réponses de Claude sans cadre, liste avec icônes d'état, jours entre les messages
- **Ampoule** : en haut à droite dans les discussions, un appui capture l'écran ; la pastille flottante s'efface
- **Corrigé** : rond bleu coupé au-dessus du champ, message court poussé hors de l'écran quand le clavier bouge
- **Tests** : suite complète réussie ; émulateur Android 16 (clavier AOSP) : ouvrir, fermer, rouvrir, écrire, +, envoyer
- **Reste** : essai sur le téléphone de Maxime, puis fusion

### 2027-01-01 20:11 · Pris (session 51723ab7)
