---
titre: Effet de pédale à l'écoute d'une partition
type: evolution
statut: fait
session: 08bac46c-7014-5987-8091-1f7f530e7b46
fichiers: solfege/core/pedal.py solfege/core/playback.py solfege/core/phone_sound.py solfege/core/musicxml.py solfege/core/library.py solfege/core/storage.py solfege/core/tour.py solfege/platform/phone_render.py solfege/ui/screens/score.py solfege/ui/screens/pieces.py solfege/lang tests/test_pedal.py README.md
maj: 2026-12-31 16:29
---

# 121 · Effet de pédale à l'écoute d'une partition

**Fait** · évolution · mis à jour le 2026-12-31 16:29

## Description

Entendre la pédale forte quand on écoute une partition, qu'elle soit écrite ou non.

- **Écrite** (« Ped. ») : suivie telle quelle
- **Pas écrite** : devinée d'après les changements d'harmonie
- **Réglage** : par morceau, sur l'écran d'écoute

## Journal

### 2026-12-31 16:29 · Note

Réglage par défaut confirmé : pédale allumée seulement si elle est écrite.

- **Reste** : essai sur téléphone

### 2026-12-31 16:25 · Fait

La pédale s'entend à l'écoute, écrite ou devinée, avec un bouton « Ped » par morceau.

- **Fait** : pédale écrite dans le MusicXML suivie ; sinon devinée d'après les accords (core/pedal.py)
- **Fait** : bouton « Ped » à droite du tempo, choix gardé pour chaque morceau, valable aussi pour l'écoute d'un passage
- **Par défaut** : allumée seulement si la partition l'indique (is_on dans core/pedal.py)
- **À savoir** : homr ne reconnaît pas « Ped. », la pédale d'une photo est donc toujours devinée
- **À savoir** : seul le son change (NoteEvent.ring) ; curseur, micro et correction utilisent toujours les durées écrites
- **À savoir** : avec le serveur, le son du téléphone remplace celui de MuseScore si la pédale voulue n'est pas la pédale écrite
- **Tests** : 709 tests passent ; essai dans l'appli sur ordinateur (bouton pendant la lecture, passage, mode sombre, écran étroit)
- **Reste** : essai sur téléphone

### 2026-12-31 16:20 · Pris (session 08bac46c)
