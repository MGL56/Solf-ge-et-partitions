---
titre: Correcteur : aussi dans un message déjà commencé
type: evolution
statut: fait
session: 3387834e-c039-5a57-a5cd-30e8ed40414b
fichiers: solfege/core/correction.py solfege/platform/keyboard.py solfege/ui/text_field.py tests/test_correction.py
maj: 2027-01-01 16:39
---

# 143 · Correcteur : aussi dans un message déjà commencé

**Fait** · évolution · mis à jour le 2027-01-01 16:39

## Description

Le clavier ne corrige que si le champ est vide au départ : il s'arrête si on rouvre un message ou si on déplace le curseur.

- **Vu par Maxime** : message écrit depuis « Écrire à Claude », fautes non corrigées
- **Piste** : donner au clavier le texte déjà écrit, sans nouvel APK

## Journal

### 2027-01-01 16:39 · Fait

Le clavier corrige aussi dans un message rouvert, après un déplacement du curseur ou un collage.

- **Fait** : l'appli donne au clavier le texte placé avant le curseur, sans nouvel APK
- **Sécurité** : si le clavier refuse ce texte, il reste sans correction, comme avant
- **Tests** : suite complète réussie (762, 1 ignoré), vrai champ Kivy et faux Android en Java
- **Cause probable** : la panne n'a pas pu être reproduite sur un vrai clavier
- **Reste** : essayer sur le téléphone

### 2027-01-01 16:35 · Pris (session 3387834e)
