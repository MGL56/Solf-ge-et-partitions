---
titre: Rapport de plantage à envoyer
type: evolution
statut: fait
session: a42e87ab-086c-554b-b44d-ac7978900882
fichiers: solfege/core/crash.py solfege/platform/crash_report.py main.py tests/test_crash.py README.md
maj: 2026-12-24 17:09
---

# 047 · Rapport de plantage à envoyer

**Fait** · évolution · mis à jour le 2026-12-24 17:09

## Description

Savoir pourquoi l'appli s'est arrêtée chez un testeur.

- **Au plantage** : garder l'erreur Python, la version et le modèle du téléphone
- **À l'ouverture suivante** : proposer d'envoyer le rapport

## Journal

### 2026-12-24 17:09 · Fait

L'erreur est gardée, puis l'appli propose de l'envoyer à l'ouverture suivante.

- **Fait** : version, téléphone, écran et erreur Python ; partage par l'appli de son choix, rien ne part tout seul
- **Tests** : 307 tests passent, plantage provoqué dans l'appli
- **Reste** : adresse e-mail de contact à préremplir ; essai du partage sur un téléphone
- **Limite** : si l'appli plante à chaque démarrage, la fenêtre ne peut pas s'afficher

### 2026-12-24 17:06 · Pris (session a42e87ab)
