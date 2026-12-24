---
titre: « Nouvel APK nécessaire » affiché pour rien
type: bug
statut: fait
session: 911f2bc7-372f-5a87-a573-a7f8c5385a5d
fichiers: solfege/core/dev_code.py tools/native_id.py tests/test_dev_code.py .github/workflows/apk.yml README.md
maj: 2026-12-24 16:57
---

# 044 · « Nouvel APK nécessaire » affiché pour rien

**Fait** · bug · mis à jour le 2026-12-24 16:57

## Description

L'alerte du mode test sort dès que `buildozer.spec` change, même pour une icône.

- **Attendu** : seulement pour le code Java, les permissions, les bibliothèques ou les versions Android
- **Aussi** : une icône ne doit plus refaire l'image de compilation (15 à 30 min)

## Journal

### 2026-12-24 16:57 · Fait

L'alerte ne sort plus pour une icône, une version ou une liste de fichiers.

- **Fait** : seuls le Java, les permissions, les bibliothèques et les recettes comptent ; les APK déjà installés sont reconnus
- **Fait** : l'image de compilation suit le même tri
- **À savoir** : l'image se refait une dernière fois à la fusion
- **Tests** : toute la suite passe

### 2026-12-24 16:56 · Pris (session 911f2bc7)
