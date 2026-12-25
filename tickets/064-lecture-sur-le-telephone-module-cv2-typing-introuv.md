---
titre: Lecture sur le téléphone : module cv2.typing introuvable
type: bug
statut: fait
session: ea171e95-6615-501c-a3a0-c290d42661d2
fichiers: solfege/core/page_reader.py tests/test_page_reader.py
maj: 2026-12-25 14:54
---

# 064 · Lecture sur le téléphone : module cv2.typing introuvable

**Fait** · bug · mis à jour le 2026-12-25 14:54

## Description

Premier essai sur un vrai téléphone : la lecture échoue avec « No module named 'cv2.typing' ».

## Journal

### 2026-12-25 14:54 · Fait

L'APK contient moins de modules que le Python d'un PC : les deux qui manquaient sont remplacés.

- **Fait** : cv2.typing (types seulement) et lzma (cache de homr, jamais utilisé), qui aurait été la panne suivante
- **Tests** : même erreur reproduite avec les seuls modules de l'APK, puis lecture complète réussie ; suite complète
- **Reste** : essai sur le téléphone, avec le mode test (pas de nouvel APK)

### 2026-12-25 14:54 · Pris (session ea171e95)
