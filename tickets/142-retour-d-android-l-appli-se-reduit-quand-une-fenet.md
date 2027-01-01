---
titre: Retour d'Android : l'appli se réduit quand une fenêtre est ouverte
type: bug
statut: fait
session: bcb0855c-8904-5d6f-9e21-cbdd705722a0
fichiers: main.py solfege/ui/widgets.py solfege/ui/feedback.py
maj: 2027-01-01 16:32
---

# 142 · Retour d'Android : l'appli se réduit quand une fenêtre est ouverte

**Fait** · bug · mis à jour le 2027-01-01 16:32

## Description

Après l'envoi d'un message, l'appli est passée en arrière-plan.

- **Cause probable** : le retour d'Android n'est pas pris par la fenêtre ouverte ; depuis l'accueil, Kivy réduit l'appli
- **Attendu** : le retour ferme la fenêtre, comme son bouton sans effet (Continuer, Fermer, Annuler)

## Journal

### 2027-01-01 16:32 · Fait

Le retour d'Android ferme la fenêtre ouverte au lieu de réduire l'appli.

- **Fait** : il vaut « Continuer », « Fermer » ou « Annuler » ; un message commencé est gardé
- **Fait** : sans choix de ce genre, la fenêtre reste ouverte
- **Tests** : suite complète réussie (758, 5 ignorés) ; défaut reproduit puis corrigé sur ordinateur
- **Reste** : vérifier sur le téléphone

### 2027-01-01 16:32 · Pris (session bcb0855c)
