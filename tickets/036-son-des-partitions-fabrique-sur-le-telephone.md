---
titre: Son des partitions fabriqué sur le téléphone
type: evolution
statut: fait
session: ea171e95-6615-501c-a3a0-c290d42661d2
fichiers: solfege/core/phone_sound.py solfege/platform/phone_render.py solfege/ui/player.py solfege/ui/screens/score.py solfege/ui/screens/pieces.py solfege/ui/screens/library.py tools/gen_piano_samples.py assets/piano tests/test_phone_sound.py README.md
maj: 2026-12-24 16:06
---

# 036 · Son des partitions fabriqué sur le téléphone

**Fait** · évolution · mis à jour le 2026-12-24 16:06

## Description

Écouter une partition sans aucun serveur : le téléphone fabrique le son à partir de notes de piano embarquées.

- **Par défaut** : le son est fabriqué sur le téléphone, pour toute partition (MusicXML importé, corrigée, scannée)
- **Serveur en option** : s'il est configuré, il rend toujours le son MuseScore, préféré quand il est prêt
- **Notes** : échantillons plus longs que ceux des exercices (coupés à 1,6 s) et sur les 88 touches
- **Hors périmètre** : lire une photo ou un PDF sans serveur

## Journal

### 2026-12-24 16:06 · Fait

Toute partition s'écoute sans serveur : le téléphone fabrique le son.

- **Fait** : mélange des notes de piano en Python pur (core/phone_sound.py), en tâche de fond, au tempo demandé
- **Fait** : 29 notes longues dans assets/piano (6,5 Mo), transposées pour couvrir les 88 touches
- **Fait** : écran partition et écoute d'un passage ; le son MuseScore reste préféré si le serveur est configuré
- **À savoir** : 2 min 16 de musique fabriquées en 1 s sur ordinateur, environ 4 Mo par minute, 6 fichiers gardés dans le cache
- **À savoir** : buildozer.spec inchangé, donc testable en mode test sans nouvel APK
- **À savoir** : README.md est aussi listé par le ticket 033, dont le code est déjà dans main
- **Tests** : 217 tests OK ; parcours dans l'appli sur ordinateur (écoute, tempo, correction, serveur en panne, passage)
- **Reste** : essai sur téléphone (durée de préparation, qualité)
- **Reste** : nuances et pédale ignorées ; photos et PDF demandent toujours le serveur

### 2026-12-24 16:00 · Pris (session ea171e95)
