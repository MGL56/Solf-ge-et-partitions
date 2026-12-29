---
titre: Accueil : durées écrites une seule fois
type: evolution
statut: fait
session: 8139feb7-a23b-5652-9d00-7018f04c0707
fichiers: solfege/ui/screens/home.py solfege/ui/screens/daily.py
maj: 2026-12-29 13:00
---

# 083 · Accueil : durées écrites une seule fois

**Fait** · évolution · mis à jour le 2026-12-29 13:00

## Description

Sur l'accueil, les boutons « Solfège » et « Piano » répètent les durées déjà écrites au-dessus.

- **Boutons** : « Solfège » et « Piano », sans les minutes ; « · fait » reste une fois la partie terminée
- **Séance du jour** : ses onglets gardent les durées

## Journal

### 2026-12-29 13:00 · Fait

Les boutons de l'accueil n'affichent plus les durées, déjà écrites au-dessus.

- **Fait** : « Solfège » et « Piano » sans les minutes ; « · fait » conservé ; onglets de la séance inchangés
- **Tests** : 381 passed, 2 skipped ; accueil et séance vérifiés sur ordinateur
- **Reste** : essayer sur le téléphone

### 2026-12-29 12:44 · Note

Boutons sans les minutes, en attente d'accord avant commit.

- **Fait** : durées retirées des deux boutons de l'accueil
- **À savoir** : sans planning des morceaux, l'objectif affiché est le total solfège + piano ; le partage se lit dans la séance
- **Tests** : 381 passed, 2 skipped ; accueil et séance vérifiés sur ordinateur

### 2026-12-29 12:43 · Pris (session 8139feb7)
