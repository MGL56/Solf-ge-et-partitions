---
titre: Progrès : statistiques du solfège et des morceaux
type: evolution
statut: fait
session: 6c22a465-fd68-5d31-b97c-262d6204b6cb
fichiers: solfege/core/storage.py solfege/core/pieces.py solfege/ui/screens/stats.py solfege/ui/screens/pieces.py tests/test_practice.py
maj: 2026-12-24 17:00
---

# 044 · Progrès : statistiques du solfège et des morceaux

**Fait** · évolution · mis à jour le 2026-12-24 17:00

## Description

L'écran Progrès parle surtout de lecture de notes. Il doit aussi suivre l'apprentissage des partitions.

- **Général** : temps, série, planning, répartition du temps
- **Solfège** : précision par type d'exercice, vitesse, théorie, maîtrise par note
- **Morceaux** : avancement, temps, tempo, notes justes, passages à retravailler

## Journal

### 2026-12-24 17:00 · Fait

Progrès a trois onglets : Général, Solfège, Morceaux.

- **Général** : temps, série, planning, minutes par jour, répartition du temps
- **Solfège** : précision par type d'exercice et par jour, vitesse, théorie, maîtrise par note
- **Morceaux** : avancement, temps, tempo réussi, notes justes, passages à retravailler
- **Historique** : table piece_log (remplace passage_log), gardée quand on refait le découpage
- **Corrigé** : le rythme ne fausse plus le temps de réponse moyen ; textes à largeur fixe alignés à droite
- **Tests** : 298 OK, écrans vérifiés sous Xvfb avec des données fictives
- **Reste** : essai sur téléphone avec le piano, commit

### 2026-12-24 16:58 · Pris (session 6c22a465)
