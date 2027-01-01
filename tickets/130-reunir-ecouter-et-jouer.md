---
titre: Réunir « Écouter » et « Jouer »
type: evolution
statut: fait
session: c81e358c-6ccc-56b1-b157-5af846a28745
fichiers: solfege/ui/play_along.py solfege/ui/screens/pieces.py solfege/ui/screens/score.py solfege/ui/screens/library.py main.py solfege/core/tour.py tools/demo_data.py README.md docs/presentation/index.html solfege/lang/en.json solfege/lang/de.json solfege/lang/es.json solfege/lang/it.json
maj: 2027-01-01 14:14
---

# 130 · Réunir « Écouter » et « Jouer »

**Fait** · évolution · mis à jour le 2027-01-01 14:14

## Description

Demande de Maxime : « Écouter » sur la carte d'un morceau ouvre le passage, mais le son ne part qu'avec le bouton.

- **Aujourd'hui** : le son part seul 0,4 s après l'ouverture
- **Voulu** : le son se prépare à l'avance et « Écouter » est mis en avant

## Journal

### 2027-01-01 14:14 · Fait

Un seul bouton « Jouer » ouvre la partition ; « Écouter » et « Commencer » y sont côte à côte, et rien ne démarre seul.

- **Fait** : tout le morceau s'écoute et se joue sur le même écran ; l'écran séparé « play » est retiré
- **Fait** : on peut jouer pendant que le son se prépare
- **Fait** : le temps joué s'enregistre en quittant la partition, à partir de 15 s, sans question
- **Code** : la barre et les notes jugées sont dans play_along.py, commun aux passages et aux morceaux
- **Tests** : suite complète réussie ; parcours simulés sur ordinateur, sans micro
- **Reste** : essayer au micro sur un téléphone

### 2027-01-01 14:11 · Pris (session c81e358c)

### 2027-01-01 14:11 · Note

Le besoin change : Maxime veut réunir « Écouter » et « Jouer ».

- **Un seul bouton** « Jouer » sur la carte, qui ouvre la partition sans rien lancer
- **Un seul écran** par choix : « Écouter » et « Commencer » y sont côte à côte, pour un passage comme pour tout le morceau
- **Retiré** : l'écran séparé pour jouer tout le morceau

### 2027-01-01 14:08 · Fait

« Écouter » un passage ouvre la partition sans lancer le son ; il part avec le bouton.

- **Fait** : le son se prépare dès l'ouverture, pour partir sans attente
- **Fait** : en venant d'« Écouter », ce bouton est en bleu ; en venant de « Jouer », c'est « Commencer »
- **Fait** : si on touche « Écouter » trop tôt, le son part dès qu'il est prêt
- **Tests** : 710 réussis, 6 ignorés ; parcours simulés sur ordinateur

### 2027-01-01 14:07 · Pris (session c81e358c)
