---
titre: Entrée MIDI ou micro
type: evolution
statut: a-faire
session:
fichiers: solfege/platform/note_input.py solfege/core/exercise.py solfege/ui/screens/exercise.py solfege/ui/screens/exercises.py solfege/ui/screens/setup.py solfege/ui/screens/settings.py solfege/ui/screens/pieces.py solfege/ui/widgets.py tests/test_reading.py README.md
maj: 2026-12-25 10:43
---

# 004 · Entrée MIDI ou micro

**À faire** · évolution · mis à jour le 2026-12-25 10:43

## Description

Point 7 de la feuille de route, après l'oreille et le rythme.

## Journal

### 2026-12-25 10:43 · Rendu, à continuer

Répondre aux exercices sur son piano : choix bien visible, intervalles et accords joués d'un coup.

- **Décision de l'utilisateur** : piano numérique, pas branchable pour l'instant, donc micro d'abord.
- **Fait** : « Répondre avec » avant chaque exercice de lecture et sur la liste des exercices (answer_input.py, partagé avec Réglages).
- **Fait** : intervalles jouables au piano (micro ou MIDI) ; au micro, accords et intervalles d'un coup (ChordDetector guette les notes écrites).
- **Fait** : au micro, l'appli ne joue plus ses notes ni le métronome de Survie, qu'il pouvait prendre pour des réponses ; écran allumé.
- **Limites** : au micro, fausses notes non signalées pour intervalles et accords ; une octave peut être validée avec une seule note.
- **Tests** : suite complète OK, écrans essayés avec un micro simulé.
- **Reste** : essai sur le téléphone, au micro puis en USB-MIDI.

### 2026-12-25 10:40 · Pris (session 2b910070)

### 2026-12-22 15:24 · Note

APK de test 0.6.0 (même numéro de version) compilé et installé sur le Pixel 9a de l'utilisateur le 2026-12-22 à 15:24 ; l'appli démarre sans erreur.

- **Reste** : l'essai au piano, micro et USB-MIDI.

### 2026-12-22 15:16 · Rendu, à continuer

Entrées MIDI et micro remises dans l'appli (patch réappliqué), avec un écran de test : Réglages > Répondre avec > Tester (`input_test.py`).

**Corrigé**

- Notes jouées pendant une pause ignorées.
- Micro coupé en arrière-plan.
- Son d'erreur coupé en mode micro.
- Note qui s'éteint comptée deux fois.

**Vérifié**

- 163 tests, Java compilé avec android-35, écrans avec entrée simulée.
- 59/61 sons de piano de l'appli reconnus (échecs : 35 et 36, entendues d'abord une octave trop bas).

**Reste**

- Compiler l'APK et essayer sur un vrai téléphone avec le piano (micro et USB-MIDI) avant de clore.

Le patch de `patches/` ne sert plus.

### 2026-12-22 15:14 · Pris (session ae67769f)

### 2026-12-22 15:14 · Note

**Décision de l'utilisateur** : garder les DEUX entrées, micro et MIDI, au choix.

- Prévoir un écran de test qui affiche la note entendue.

### 2026-12-22 15:10 · Note

**Correction** : pour le ticket 012, l'utilisateur veut le micro du téléphone, pas le MIDI.

- Le micro devient donc la partie prioritaire de ce ticket.

### 2026-12-22 14:48 · Note

L'utilisateur a un piano avec sortie MIDI.

- L'entrée MIDI est un prérequis du ticket 012 (partition qui défile).
- Le micro n'est pas nécessaire pour ce besoin.

### 2026-12-22 12:18 · Note

Une première version a été écrite puis retirée de l'appli à la demande de l'utilisateur (pas besoin pour l'instant).

- **Contenu** : clavier MIDI en USB + micro avec détection YIN en Java.
- **Pour la remettre** : `git apply patches/entree-midi-micro.patch` (réglage « Répondre avec », `note_input.py`, `MidiInput`/`MicInput`/`PitchDetector`/`NoteTracker.java`, permission `RECORD_AUDIO`, tests Java).
- **Jamais testée** sur un vrai appareil.
