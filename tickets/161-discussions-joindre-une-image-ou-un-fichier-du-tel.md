---
titre: Discussions : joindre une image ou un fichier du téléphone
type: evolution
statut: fait
session: ac049e42-576a-5e40-ac79-bc50d93d6cf8
fichiers: solfege/core/feedback.py solfege/core/talks.py solfege/core/remark_post.py solfege/platform/files.py solfege/ui/captures.py solfege/ui/talks.py solfege/ui/feedback.py tools/remarques.py
maj: 2027-01-01 20:13
---

# 161 · Discussions : joindre une image ou un fichier du téléphone

**Fait** · évolution · mis à jour le 2027-01-01 20:13

## Description

Dans un message à Claude, pouvoir joindre une photo ou un fichier du téléphone, en plus des captures de l'appli.

- **Demande** : discussion 26 de l'appli
- **Attendu** : un bouton pour choisir, l'image visible dans la bulle, un fichier affiché par son nom
- **Attendu** : tools/remarques.py enregistre la pièce jointe pour Claude

## Journal

### 2027-01-01 20:13 · Fait

Le « + » à gauche du message joint une photo ou un fichier du téléphone, en plus des captures.

- **Photo** : réduite à 1800 pixels, sans le lieu de prise de vue ; affichée en grand dans la bulle
- **Fichier** : tout type, envoyé tel quel avec son nom
- **Limite** : 3 Mo par message, car l'envoi passe par des commentaires GitHub
- **Claude** : tools/remarques.py enregistre le fichier et affiche son nom
- **Tests** : suite complète, 1132 réussis, 1 ignoré ; envoi joué sur ordinateur, sélecteur remplacé
- **Reste** : essai du sélecteur d'Android sur le téléphone

### 2027-01-01 20:10 · Pris (session ac049e42)
