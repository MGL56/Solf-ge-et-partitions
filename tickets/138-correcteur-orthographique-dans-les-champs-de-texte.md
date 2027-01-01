---
titre: Correcteur orthographique dans les champs de texte
type: evolution
statut: fait
session: 8c205273-8ac1-5cbb-ba1b-afaa57188a89
fichiers: solfege/core/correction.py solfege/platform/keyboard.py solfege/ui/text_field.py solfege/ui/feedback.py solfege/ui/widgets.py solfege/ui/screens/compose.py tests/test_correction.py
maj: 2027-01-01 15:05
---

# 138 · Correcteur orthographique dans les champs de texte

**Fait** · évolution · mis à jour le 2027-01-01 15:05

## Description

Le clavier d'Android ne propose ni correction ni suggestions dans l'appli.

- **D'abord** : la fenêtre du bouton de remarque
- **Ensuite** : titres de partitions et noms de passages
- **Jamais** : clé GitHub, adresse et jeton du serveur

## Journal

### 2027-01-01 15:05 · Fait

Le clavier d'Android corrige et propose des mots dans les champs de texte libre.

- **Fait** : fenêtre de remarque, titre d'une nouvelle partition, nom d'une partition importée ou renommée
- **Exclus** : clé GitHub, adresse et jeton du serveur
- **Limite** : la correction s'arrête si on déplace le curseur, colle du texte ou rouvre un champ déjà rempli ; elle revient quand le champ est vide
- **Cause** : dans SDL 2.30.11, sous Android 11 et plus, effacer ne fait rien quand la copie du clavier est vide. Lever la limite demande un correctif Java, donc un nouvel APK
- **Pas de nouvel APK** : Python seulement, le mode test suffit
- **Tests** : suite complète réussie, clavier simulé sur de vrais champs Kivy
- **Reste** : essayer sur le téléphone ; nom d'un passage (solfege/ui/screens/pieces.py), laissé de côté car une autre session modifie ce fichier

### 2027-01-01 15:05 · Note

Renuméroté 138 : deux autres branches ont déjà un ticket 137.

### 2027-01-01 15:03 · Pris (session 8c205273)
