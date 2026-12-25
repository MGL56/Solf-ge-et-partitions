---
titre: Savoir quelle version de l'appli est installée
type: bug
statut: fait
session: ea171e95-6615-501c-a3a0-c290d42661d2
fichiers: solfege/core/dev_code.py solfege/ui/dev_card.py tools/native_id.py .github/workflows/apk.yml .gitignore tests/test_dev_code.py README.md
maj: 2026-12-25 12:33
---

# 062 · Savoir quelle version de l'appli est installée

**Fait** · bug · mis à jour le 2026-12-25 12:33

## Description

Tous les APK portent le même nom et le même numéro (0.6.0) : impossible de voir si une mise à jour a été prise.

- **Attendu** : Réglages affiche la date, la branche et le code de l'APK installé
- **Attendu** : le fichier APK porte sa date dans son nom

## Journal

### 2026-12-25 12:33 · Fait

Réglages affiche la version installée, et chaque APK a son propre nom.

- **Fait** : date, branche et commit de l'APK et du code utilisé, dans la carte Mode test
- **Fait** : fichier nommé clair-de-note-jour-mois-heure-commit.apk
- **Tests** : suite complète, écran vérifié sur ordinateur

### 2026-12-25 12:32 · Pris (session ea171e95)
