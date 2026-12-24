---
titre: Mode test : mettre à jour l'appli depuis le téléphone, sans compiler
type: evolution
statut: en-cours
session: 911f2bc7-372f-5a87-a573-a7f8c5385a5d
fichiers: main.py launcher.py solfege/core/dev_code.py solfege/platform/dev_mode.py solfege/ui/screens/settings.py tests/test_dev_code.py .github/workflows/apk.yml Taskfile.yml .gitignore README.md
maj: 2026-12-24 15:13
---

# 033 · Mode test : mettre à jour l'appli depuis le téléphone, sans compiler

**En cours** · évolution · mis à jour le 2026-12-24 15:13

## Description

Tester une modification sur le téléphone en quelques secondes, sans refaire d'APK.

- **Réglages > Mode test** : télécharge le code Python d'une branche GitHub, puis redémarre
- **Sécurité** : retour automatique à la version de l'APK si le nouveau code plante au démarrage
- **APK nécessaire** : le dire quand le code Java, les permissions ou les bibliothèques changent
- **Tout depuis le téléphone**, y compris lancer la compilation et installer l'APK

## Journal

### 2026-12-24 15:13 · Note

Accord de Maxime pour committer et fusionner dans main.

- **Reste** : installer l'APK, puis essayer une mise à jour sur le téléphone

### 2026-12-24 14:44 · Note

Mode test écrit, pas encore committé ni essayé sur un téléphone.

- **Tests** : 209 tests passent ; téléchargement réel depuis GitHub et carte des Réglages vérifiés sur ordinateur
- **Reste** : accord de Maxime pour committer, puis essai sur le téléphone (redémarrage, ouverture de la page GitHub)
- **À savoir** : une branche sans `solfege/core/dev_code.py` est refusée par le mode test

### 2026-12-24 14:41 · Pris (session 911f2bc7)
