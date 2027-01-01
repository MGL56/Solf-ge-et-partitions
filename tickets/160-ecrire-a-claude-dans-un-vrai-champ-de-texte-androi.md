---
titre: Écrire à Claude dans un vrai champ de texte Android
type: evolution
statut: fait
session: 9c2a3d9a-1dbb-5942-9727-45eec89ad0b5
fichiers: solfege/platform/native_text.py solfege/ui/talks.py
maj: 2027-01-01 20:00
---

# 160 · Écrire à Claude dans un vrai champ de texte Android

**Fait** · évolution · mis à jour le 2027-01-01 20:00

## Description

Les messages des discussions s'écrivent dans un champ de texte du téléphone, au lieu de celui de Kivy.

- **Pourquoi** : sept correctifs du clavier (PR 115 à 130) n'ont pas suffi, le texte disparaît encore parfois
- **Attendu** : Android place le champ au-dessus du clavier, affiche le texte, propose des mots et souligne les fautes
- **Secours** : le champ actuel si la fenêtre native ne s'ouvre pas
- **Fusion** : seulement après un essai sur le téléphone

## Journal

### 2027-01-01 20:00 · Note

Repris sur main après les PR 132 et 133.

- Le texte en cours est relu avant d'être gardé, pour ne rien perdre si un envoi précédent échoue
- **Tests** : 1115 réussis ; cette reprise n'a pas été relancée sur l'émulateur

### 2027-01-01 19:01 · Fait

On écrit à Claude dans un vrai champ de texte Android, calé sur le clavier par Android.

**Fait**
- Champ natif dans une fenêtre pleine hauteur : une petite fenêtre en bas restait parfois derrière le clavier
- Classes Android décrites à la main : avec autoclass, l'ouverture dépassait 60 s sur l'émulateur, contre 3 s
- Secours : champ de Kivy, dont la barre ne descend plus sous le plus haut clavier vu
- Concerne la réponse et le nouveau message ; les autres champs de l'appli ne changent pas

**Tests**
- 776 tests réussis, 10 ignorés
- Émulateur Android 16, clavier AOSP : écrire, fermer, rouvrir, envoyer

**Reste**
- Essai sur le téléphone de Maxime avant fusion

### 2027-01-01 17:36 · Pris (session 9c2a3d9a)
