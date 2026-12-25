---
titre: Planning pour l'apprentissage des morceaux
type: evolution
statut: fait
session: 029200b2-b4bc-5da2-9f09-32ad072c0e2b
fichiers: solfege/core/planning.py solfege/core/pieces.py solfege/core/storage.py solfege/platform/reminders.py solfege/ui/screens/plan.py solfege/ui/screens/home.py solfege/ui/screens/stats.py solfege/ui/screens/pieces.py main.py android_src/org/solfege/pianonotes/ReminderReceiver.java tools/demo_data.py tests/test_planning.py README.md
maj: 2026-12-24 18:26
---

# 055 · Planning pour l'apprentissage des morceaux

**Fait** · évolution · mis à jour le 2026-12-24 18:26

## Description

Le planning ne concerne que le solfège : en ajouter un pour les morceaux.

- **Jours, heure, objectif** : propres aux morceaux, séparés du solfège.
- **Programme** : ce qu'il y a à travailler aux prochaines séances.
- **Rappel** : notification distincte de celle du solfège.

## Journal

### 2026-12-24 18:26 · Fait

Planning des morceaux ajouté, à côté de celui du solfège.

- **Fait** : onglet « Morceaux » dans Planning, avec jours, heure, objectif, rappel et relance propres.
- **Programme** : passages et mains des trois prochaines séances (`programme` dans `core/pieces.py`).
- **Comptage** : le temps sur les morceaux quitte l'objectif de solfège à partir de la création du planning (`since`) ; les jours d'avant ne changent pas.
- **Accueil** : une barre par objectif, la semaine réunit les deux plannings.
- **Données** : clé `piece_plan` de la base, donc comprise dans la sauvegarde de la PR 22.
- **Tests** : suite complète, parcours vérifié sous Xvfb, Java compilé.
- **Reste** : nouvel APK nécessaire pour le rappel des morceaux ; essai sur téléphone ; captures du README et de la présentation à refaire.

### 2026-12-24 18:24 · Pris (session 029200b2)
