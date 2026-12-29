---
titre: Petit éditeur de partition sur téléphone
type: evolution
statut: fait
session: a81a9335-ddbb-5ac8-b241-7c446697150c
fichiers: solfege/core/score_edit.py solfege/ui/screens/library.py solfege/ui/screens/score.py
maj: 2026-12-29 13:31
---

# 019 · Petit éditeur de partition sur téléphone

**Fait** · évolution · mis à jour le 2026-12-29 13:31

## Description

Écrire une courte partition, ou corriger une note mal reconnue, directement sur le téléphone.

- **Saisie** : clavier de piano de l'appli, avec choix de la durée (et silences)
- **Correction** : ouvrir une partition de la bibliothèque, changer ou supprimer une note
- **Écoute** : lecture dans l'appli pendant l'écriture
- **Enregistrement** : MusicXML dans la bibliothèque, donc export et exercices existants utilisables
- **Hors périmètre** : éditeur complet ; pour les longues partitions, MuseScore Studio (gratuit) sur ordinateur puis import MusicXML
- **À décider** : une ou deux portées dans la première version
- **À savoir** : l'appli sait lire le MusicXML ; l'écriture est à vérifier ou à créer (solfege/core/musicxml.py)
- **Voir aussi** : ticket 004 (entrée MIDI ou micro), qui pourrait servir à la saisie

## Journal

### 2026-12-29 13:31 · Fait

On peut écrire une partition dans l'appli : Morceaux, « Ajouter », « Écrire une partition ».

- **Fait** : réglages de départ, saisie au clavier avec durées, silences, accords, deux mains, écoute, annulation
- **Fait** : toucher une note pour la remplacer, l'effacer ou insérer avant ; « Continuer à écrire » pour reprendre
- **Fait** : enregistrée en quittant ou si l'appli passe en arrière-plan, reprise dans la sauvegarde des données
- **À savoir** : solfege/core/composer.py garde une suite de notes par main (composition.json) et produit le MusicXML ; le crayon d'une partition écrite ici ouvre cet éditeur
- **Tests** : 428 tests OK, parcours complet sur ordinateur en portrait et en paysage, clair et sombre
- **Reste** : essai sur téléphone, surtout le son des touches
- **Reste** : triolets, nuances, paroles et deux voix par main, non prévus ici

### 2026-12-29 13:23 · Note

Maquette à essayer avant de coder.

- **Saisie** : durée puis touche du clavier, barres de mesure automatiques
- **Portées** : une ou deux mains, au choix
- **Accès** : Morceaux, bouton « Ajouter », « Écrire une partition »
- **Reste** : accord de l'utilisateur, puis développement

### 2026-12-29 13:20 · Pris (session a81a9335)

### 2026-12-22 15:48 · Note

La correction des notes est faite (ticket 020).

- **Réutilisable** : solfege/core/score_edit.py modifie et écrit le MusicXML, avec annulation
- **Reste** : durées et rythmes, ajout de mesures, création d'une partition vide, saisie au clavier
