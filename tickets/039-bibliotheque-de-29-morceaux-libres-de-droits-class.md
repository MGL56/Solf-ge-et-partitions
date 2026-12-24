---
titre: Bibliothèque de 29 morceaux libres de droits, classés par niveau
type: evolution
statut: fait
session: 6ca70d04-5dab-5cc3-ac20-d75fbc568ad0
fichiers: solfege/core/catalogue.py solfege/ui/screens/catalogue.py solfege/ui/screens/library.py main.py buildozer.spec README.md tools/ly2xml.py tools/build_catalogue.py tests/test_catalogue.py
maj: 2026-12-24 16:25
---

# 039 · Bibliothèque de 29 morceaux libres de droits, classés par niveau

**Fait** · évolution · mis à jour le 2026-12-24 16:25

## Description

Des morceaux à apprendre livrés avec l'appli, utilisables sans connexion.

- 24 pièces de Mutopia (domaine public, CC0) et 5 airs débutants écrits pour l'appli
- classés en 4 niveaux, dans un écran séparé de « Mes partitions »
- page « Sources » : compositeur, édition, licence
- écoute sans connexion : dépend du ticket 036 (son fabriqué sur le téléphone)

## Journal

### 2026-12-24 16:25 · Fait

29 morceaux libres livrés avec l'appli, classés en 4 niveaux.

- **Fait** : écran « Morceaux à apprendre » (en haut de « Mes partitions ») et écran « Sources et droits »
- **Fait** : `tools/ly2xml.py` convertit les fichiers LilyPond de Mutopia, `tools/build_catalogue.py` construit `assets/catalogue/`
- **Contrôles** : barres de mesure de la source vérifiées partout ; 7 pièces comparées note à note à une autre transcription (97 à 100 % d'accords identiques)
- **Limites** : nuances, ornements et doigtés absents ; l'écoute sans serveur demande le ticket 036
- **Tests** : suite complète, 245 réussis ; captures de 16 morceaux relues

### 2026-12-24 16:15 · Pris (session 6ca70d04)
