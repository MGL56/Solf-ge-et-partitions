---
titre: Imprimer une partition
type: evolution
statut: fait
session: abae9b0a-a850-5d77-86b5-2c9a3946c765
fichiers: solfege/core/print_score.py solfege/platform/printing.py solfege/ui/screens/score.py solfege/ui/screens/pieces.py solfege/ui/widgets.py solfege/core/tour.py assets/print_glyphs.json tools/print_glyphs.py tests/test_print_score.py README.md
maj: 2026-12-29 14:57
---

# 087 · Imprimer une partition

**Fait** · évolution · mis à jour le 2026-12-29 14:57

## Description

Imprimer une partition de « Morceaux » depuis le téléphone, sur du papier A4.

- **Toutes les partitions** : fournies, importées, corrigées ou écrites dans l'appli
- **Papier** : noir sur blanc, même en mode sombre
- **PDF** : « Enregistrer en PDF » de la fenêtre d'impression d'Android

## Journal

### 2026-12-29 14:57 · Fait

« Imprimer » ouvre la fenêtre d'impression d'Android, avec la partition en pages A4.

- **Fait** : choix « Imprimer » en touchant un morceau et dans le menu ••• d'une partition ; noir sur blanc même en mode sombre ; numéros de page ; taille réduite s'il y a trop de portées
- **Sans nouvel APK** : seulement du Python et des classes d'Android (WebView, PrintManager)
- **Tests** : 457 réussis ; les 29 morceaux du catalogue mis en PDF avec Chromium, en A4 et en Letter
- **Reste** : essayer sur un vrai téléphone avec une imprimante
- **À savoir** : si la gravure utilise un nouveau signe, relancer tools/print_glyphs.py (un test le signale)
- **Numéro** : 085 est pris par une autre branche, 086 laissé libre

### 2026-12-29 14:55 · Pris (session abae9b0a)
