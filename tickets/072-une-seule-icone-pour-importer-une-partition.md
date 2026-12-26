---
titre: Une seule icône pour importer une partition
type: evolution
statut: fait
session: unifier-import
fichiers: solfege/ui/screens/library.py solfege/ui/widgets.py solfege/platform/files.py solfege/core/library.py solfege/core/tour.py assets/fonts/Icons.otf tests/test_scores.py solfege/ui/screens/pieces.py
maj: 2026-12-26 11:16
---

# 072 · Une seule icône pour importer une partition

**Fait** · évolution · mis à jour le 2026-12-26 11:16

## Description

Remplacer les quatre boutons d'import de « Mes partitions » par une seule icône.

- **Prendre une photo** : ouvre le scanner
- **Choisir un fichier** : PDF, photo ou MusicXML, l'appli reconnaît le type toute seule

## Journal

### 2026-12-26 11:16 · Note

Le bouton s'appelle « Ajouter une partition » : « Importer » allait mal avec une photo.

### 2026-12-26 10:26 · Fait

Un seul bouton « Importer une partition », puis deux choix : prendre une photo ou choisir un fichier.

- **Fait** : le fichier choisi (PDF, une ou plusieurs photos, MusicXML) est reconnu à son contenu
- **Fait** : message clair si l'on mélange les types ou si la photo n'est ni JPEG ni PNG
- **Fait** : un MusicXML sans titre prend le nom de son fichier
- **Fait** : si la lecture demande un serveur, l'import reprend une fois le serveur réglé
- **Choix** : sans scanner (ordinateur), le bouton ouvre directement le choix de fichier
- **Tests** : 382 réussis, 2 ignorés ; parcours touché dans l'appli sur ordinateur, sélecteurs simulés
- **Reste** : essayer le scanner et le choix de fichier sur le téléphone
- **Reste** : refaire la capture de « Mes partitions » de la présentation

### 2026-12-26 10:26 · Pris (session unifier-)

### 2026-12-26 10:24 · Pris (session unifier-)
