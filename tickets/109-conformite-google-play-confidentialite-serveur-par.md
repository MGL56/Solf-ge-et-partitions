---
titre: Conformité Google Play : confidentialité, serveur, partition d'exemple
type: evolution
statut: fait
session: a42e87ab-086c-554b-b44d-ac7978900882
fichiers: main.py solfege/core/edition.py solfege/core/library.py solfege/core/catalogue.py solfege/platform/dev_mode.py solfege/ui/screens/settings.py solfege/ui/screens/library.py solfege/lang/de.json solfege/lang/en.json solfege/lang/es.json solfege/lang/it.json docs/confidentialite/index.html docs/presentation/index.html README.md .claude/skills/nouvel-apk/SKILL.md tools/translations.py tests/test_play.py tests/test_scores.py tests/test_catalogue.py tests/test_practice.py tests/test_score_edit.py
maj: 2026-12-29 22:42
---

# 109 · Conformité Google Play : confidentialité, serveur, partition d'exemple

**Fait** · évolution · mis à jour le 2026-12-29 22:42

## Description

Éviter un refus de Google avant le premier envoi.

- **Confidentialité** : politique en ligne et accès dans l'appli, micro compris
- **Serveur de conversion** : masqué dans la version Play Store, le téléphone lit les photos
- **Partition d'exemple** : retirée, son origine est inconnue ; le catalogue la remplace

## Journal

### 2026-12-29 22:42 · Fait

L'appli respecte les règles de Google repérées avant l'envoi.

- **Confidentialité** : page docs/confidentialite en français et en anglais, ouverte depuis Réglages > Données
- **Micro** : Réglages dit que le son n'est ni enregistré, ni envoyé
- **Serveur** : absent de la version Play Store, gardé dans l'APK
- **Partition d'exemple** : retirée ; ceux qui l'ont déjà la gardent
- **Tests** : 684 réussis ; écrans vérifiés sur ordinateur, sans les fichiers du mode test
- **Reste** : déclarer ML Kit (scanner de Google) dans « Sécurité des données », et l'adresse de contact définitive

### 2026-12-29 22:40 · Pris (session a42e87ab)
