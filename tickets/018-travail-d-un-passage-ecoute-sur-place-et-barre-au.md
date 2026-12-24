---
titre: Travail d'un passage : écoute sur place et barre au tempo
type: evolution
statut: fait
session: fcea947d-bc51-456e-be05-fdc0fc1c1ee6
fichiers: solfege/core/pieces.py solfege/ui/practice.py solfege/ui/score_view.py solfege/ui/screens/pieces.py solfege/ui/screens/scales.py solfege/ui/screens/score.py main.py tests/test_practice.py README.md
maj: 2026-12-22 15:34
---

# 018 · Travail d'un passage : écoute sur place et barre au tempo

**Fait** · évolution · mis à jour le 2026-12-22 15:34

## Description

Écouter ne doit plus ouvrir la partition mais jouer seulement les mesures affichées. Bouton Commencer : décompte puis barre qui avance au tempo.

## Journal

### 2026-12-22 15:34 · Fait

PassageScreen : Écouter joue sur place les seules mesures affichées (audio MuseScore, version la plus proche du tempo visé, reprises jouées une fois), Commencer = une mesure de décompte puis barre continue (ScoreView.set_bar, pieces.PassageClock, tempo en noires). open_score(measure=) et ScoreScreen.show_measure retirés. Bouton Commencer aussi sur les gammes (remplace Métronome). 165 tests OK, vérifié sous Xvfb (durées, clics, bornes de l'écoute). Non testé sur téléphone. Non committé.

### 2026-12-22 15:34 · Pris (session fcea947d)
