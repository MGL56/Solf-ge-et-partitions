---
titre: Entraînement de l'oreille
type: evolution
statut: fait
session: 6338b43a-8bae-40d8-b4da-96294cebd10f
fichiers: solfege/ui/screens/home.py main.py solfege/ui/screens/results.py solfege/ui/screens/exercise.py solfege/core/path.py tests/test_path.py
maj: 2026-12-22 15:05
---

# 003 · Entraînement de l'oreille

**Fait** · évolution · mis à jour le 2026-12-22 15:05

## Description

Point 7 de la feuille de route.

## Journal

### 2026-12-22 15:05 · Fait

Parcours à l'oreille accessible depuis l'accueil.

- 7 niveaux, 12 sons de Do4 à Do5, altérations comprises.
- Progression à part.
- Indice plus haut / plus bas après une erreur.
- Raccords dans `home.py`, `main.py`, `results.py`, `exercise.py`.
- **Tests** : 161 OK + séance automatique de 20 notes dans l'appli (ordinateur, base temporaire).
- **Non testé** sur téléphone.

### 2026-12-22 15:04 · Note

Raccords faits avec l'accord de l'utilisateur dans `home.py`, `main.py`, `results.py`, `exercise.py`, malgré les tickets 7 et 9.

- Retouches de quelques lignes : relire le fichier avant d'y écrire.

### 2026-12-22 15:04 · Pris (session 6338b43a)

### 2026-12-22 14:41 · Rendu, à continuer

Altérations ajoutées au parcours oreille : 7 niveaux, les 12 sons de Do4 à Do5. Remplace le « hors périmètre : altérations » de la note précédente.

- `notes.note_key` / `same_sound`.
- `NoteGenerator` accepte (clef, step, alter) et pose `has_alterations`.
- `note_mastery` sépare les notes altérées, pour la tâche `'ear'` seulement.
- **Tests** : 156 OK.
- **Reste**, inchangé : raccords `home.py`, `main.py`, `results.py`, `exercise.py` (voir note précédente), pris par les tickets 7 et 9.

### 2026-12-22 14:40 · Pris (session 6338b43a)

### 2026-12-22 14:39 · Rendu, à continuer

Le cœur du parcours à l'oreille est fait ; restent les raccords dans des fichiers pris par les tickets 7 et 9.

**Fait**

- Piste `EAR_TRACK` (4 niveaux, Do4 à Do5) et `answers_task()` dans `core/path.py`.
- Seuils de vitesse `'ear'` dans `mastery.py`, `PathScreen.open('ear')`.
- Tests : 153 OK.

**Reste**

- `home.py` : carte Oreille -> `open_path('ear')`.
- `main.py` : `update_progress(answers_task(summary.config))`.
- `results.py` : `answers_task(config)` pour la maîtrise et le retour au parcours.
- `exercise.py` : maîtrise lue avec `answers_task` (parcours et adaptatif), indice adapté à l'oreille au lieu du repère sur la portée.

**Hors périmètre** : altérations dans le parcours (maîtrise suivie sans altération).

### 2026-12-22 14:38 · Pris (session 6338b43a)

### 2026-12-22 14:38 · Rendu, à continuer

Réservation à corriger : `home.py` est pris par le ticket 7.

### 2026-12-22 14:38 · Pris (session 6338b43a)
