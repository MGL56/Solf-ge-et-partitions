---
titre: Progrès : retirer l'onglet Général
type: evolution
statut: fait
session: d935ec95-5dc2-5f62-8840-a00eccebaf0b
fichiers: solfege/ui/screens/stats.py tools/demo_data.py README.md docs/presentation/index.html
maj: 2026-12-29 15:48
---

# 091 · Progrès : retirer l'onglet Général

**Fait** · évolution · mis à jour le 2026-12-29 15:48

## Description

L'écran Progrès ne montre plus de statistiques générales.

- **Onglets** : il reste Solfège et Morceaux
- **Historique des séances** : gardé dans chaque onglet, replié ; il se déplie en touchant sa ligne
- **Données enregistrées** : aucune n'est supprimée, seul l'affichage change
- Revient sur une partie du ticket 045 (Progrès)

## Journal

### 2026-12-29 15:48 · Fait

L'onglet Général est retiré de Progrès ; il reste Solfège et Morceaux.

- **Historique** : replié en bas de chaque onglet, avec les 15 dernières séances de l'onglet
- **N'est plus affiché** : temps total et minutes par jour tous exercices confondus, répartition du temps, temps et séances de gammes
- **Toujours dans Planning** : série en cours et respect du planning
- **Partagé avec le ticket 089 (Paramètres avancés)** : FoldRow dans widgets.py, copié à l'identique
- **Docs** : README, présentation et ses trois captures de Progrès
- **Tests** : 460 passent, 6 ignorés ; dépliage vérifié à l'écran dans les deux onglets
- **Reste** : essai sur téléphone

### 2026-12-29 15:46 · Pris (session d935ec95)
