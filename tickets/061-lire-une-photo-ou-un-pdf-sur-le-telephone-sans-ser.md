---
titre: Lire une photo ou un PDF sur le téléphone, sans serveur
type: evolution
statut: fait
session: ea171e95-6615-501c-a3a0-c290d42661d2
fichiers: buildozer.spec recipes/opencv android_src/org/solfege/pianonotes/OnnxSession.java android_src/org/solfege/pianonotes/PdfPages.java solfege/vendor solfege/platform/onnx_android.py solfege/core/page_reader.py solfege/core/library.py solfege/ui/screens/library.py main.py README.md
maj: 2026-12-25 10:51
---

# 061 · Lire une photo ou un PDF sur le téléphone, sans serveur

**Fait** · évolution · mis à jour le 2026-12-25 10:51

## Description

Le téléphone reconnaît lui-même les notes d'une photo, avec homr (logiciel libre) embarqué dans l'appli.

- **Essai fait** : sur deux photos d'essai, homr lit nettement mieux qu'Audiveris (180 notes sur 180 pour Clair de lune)
- **Modèles** : environ 175 Mo, téléchargés une seule fois au premier scan
- **Serveur en option** : il reste utilisable s'il est configuré
- **Licence** : code de homr sous AGPL avec exception pour les applis, modèles sous CC BY-SA 4.0, à citer dans l'appli

## Journal

### 2026-12-25 10:51 · Fait

Les photos et les PDF se lisent sur le téléphone, avec homr ; le serveur devient facultatif.

- **Fait** : téléchargement unique de 156 Mo au premier scan (reprise si coupé), avancement, choix téléphone ou serveur dans l'engrenage
- **APK** : numpy, OpenCV réduit et ONNX Runtime ajoutés, 67 Mo ; le mode test ne suffit pas, il faut un nouvel APK
- **Sécurité** : une lecture coupée par la fermeture de l'appli ne repart pas seule
- **Tests** : suite complète, lecture de deux vraies photos, APK compilé
- **Reste** : essai sur un vrai téléphone (vitesse, mémoire, PDF)

### 2026-12-25 10:29 · Pris (session ea171e95)
