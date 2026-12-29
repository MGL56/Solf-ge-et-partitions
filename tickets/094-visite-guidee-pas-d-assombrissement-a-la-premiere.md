---
titre: Visite guidée : pas d'assombrissement à la première étape
type: bug
statut: fait
session: 9c0c6359-5db5-510a-9a75-83f8084292f1
fichiers: solfege/ui/tour.py
maj: 2026-12-29 17:21
---

# 094 · Visite guidée : pas d'assombrissement à la première étape

**Fait** · bug · mis à jour le 2026-12-29 17:21

## Description

La première bulle de l'accueil (« Bienvenue » ou « Du nouveau ») se pose sur l'écran sans l'assombrir.

- **Cause** : le voile n'est dessiné que lorsque la partie éclairée bouge ; une étape sans partie éclairée ne le déclenche pas
- **Attendu** : écran assombri dès la première étape, en clair et en sombre

## Journal

### 2026-12-29 17:21 · Fait

L'écran s'assombrit dès la première étape de la visite.

- **Fait** : le voile est dessiné à l'ouverture, même sans partie éclairée (ui/tour.py)
- **Tests** : suite complète (472 réussis, 2 ignorés) ; toutes les visites jouées en portrait clair et sombre, et en paysage
- **Reste** : essai sur un vrai téléphone

### 2026-12-29 17:19 · Pris (session 9c0c6359)
