---
titre: Sauvegarde des données : Android, export et restauration
type: evolution
statut: fait
session: a42e87ab-086c-554b-b44d-ac7978900882
fichiers: solfege/core/backup.py solfege/platform/files.py solfege/ui/screens/settings.py main.py p4a_hook.py tests/test_backup.py README.md
maj: 2026-12-24 17:09
---

# 046 · Sauvegarde des données : Android, export et restauration

**Fait** · évolution · mis à jour le 2026-12-24 17:09

## Description

Changer de téléphone ne doit plus faire perdre les statistiques ni les partitions.

- **Sauvegarde Android** : plafonnée à 25 Mo, elle contient aujourd'hui aussi Python et les sons ; ne garder que les données
- **Réglages** : enregistrer et restaurer un fichier de sauvegarde

## Journal

### 2026-12-24 17:09 · Fait

Sauvegarde écrite et essayée sur ordinateur.

- **Fait** : boutons Enregistrer et Restaurer dans les Réglages ; Google ne garde plus que backup/auto.zip, refait quand l'appli passe en arrière-plan
- **À savoir** : le jeton du serveur, les sons, les PDF et les photos n'y sont pas ; p4a_hook.py change, donc un nouvel APK est nécessaire
- **Tests** : 307 tests passent, export puis restauration vérifiés dans l'appli
- **Reste** : essai sur un téléphone (choix du fichier, redémarrage, sauvegarde Google)

### 2026-12-24 17:06 · Pris (session a42e87ab)
