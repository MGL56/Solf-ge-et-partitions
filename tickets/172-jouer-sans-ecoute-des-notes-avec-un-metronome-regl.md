---
titre: Jouer sans écoute des notes, avec un métronome réglable
type: evolution
statut: fait
session: 45e44709-0730-5a98-bd5f-2c881b887bab
fichiers: solfege/core/pieces.py solfege/ui/play_along.py solfege/ui/screens/score.py solfege/ui/screens/pieces.py solfege/ui/widgets.py tests/test_practice.py README.md solfege/lang/en.json solfege/lang/de.json solfege/lang/es.json solfege/lang/it.json
maj: 2027-01-02 08:00
---

# 172 · Jouer sans écoute des notes, avec un métronome réglable

**Fait** · évolution · mis à jour le 2027-01-02 08:00

## Description

Jouer au piano avec la barre qui avance, sans notes vertes ou rouges, et un métronome dont on choisit le battement.

- **Sans écoute** : la barre suit le tempo, rien n'est jugé
- **Métronome** : coupé, ou à la blanche, à la noire, à la croche...
- **Origine** : discussion 32 de l'appli

## Journal

### 2027-01-02 08:00 · Fait

Un bouton métronome, à côté du tempo, règle l'écoute du piano et le battement du métronome.

- **Fait** : « Sans écoute » (déjà possible, mais caché dans l'engrenage de « Morceaux ») se choisit depuis la partition
- **Fait** : métronome coupé, auto, à la blanche, à la noire ou à la croche, pour un morceau comme pour un passage
- **À savoir** : au micro, le métronome reste muet
- **Tests** : 1149 réussis, 7 ignorés ; coups mesurés dans l'appli sur ordinateur
- **Reste** : essayer sur un téléphone

### 2027-01-02 07:53 · Note

L'écoute « Sans écoute » existait déjà, cachée dans l'engrenage de « Morceaux ».

- **Fait** : bouton métronome à côté du tempo, pour un morceau comme pour un passage : écoute du piano et battement (coupé, auto, blanche, noire, croche)
- **Décision** : au micro, le métronome reste muet ; une blanche à trois temps laisse la place aux temps
- **Tests** : 1131 réussis, 7 ignorés ; coups mesurés dans l'appli sur ordinateur
- **Reste** : accord pour l'envoi, puis essai sur téléphone

### 2027-01-02 07:49 · Pris (session 45e44709)
