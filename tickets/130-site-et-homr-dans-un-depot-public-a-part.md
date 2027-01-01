---
titre: Site et homr dans un dépôt public à part
type: technique
statut: en-cours
session: d46e4938-4726-5145-9a98-96a12c5985e3
fichiers: tools/publish_site.py tools/site_public/README.md tests/test_publish_site.py
maj: 2026-12-29 22:48
---

# 130 · Site et homr dans un dépôt public à part

**En cours** · technique · mis à jour le 2026-12-29 22:48

## Description

Préparer le passage du code en privé : un petit dépôt public garde le site et le code de homr.

- **Site** : présentation, démo et politique de confidentialité, à une adresse définitive
- **homr** : son code source et ses licences restent accessibles à tous
- **Plus tard** : passer ce dépôt en privé, quand le mode test ne servira plus

## Journal

### 2026-12-29 22:48 · Note

Outil prêt : `python3 tools/publish_site.py <clone>` remplit le dépôt public. Adresse en attente du choix de l'utilisateur.

- **Contrôles** : l'outil refuse un lien vers le dépôt du code, ou une politique de confidentialité absente
- **homr** : identique à la version 1.0.0 publiée sur PyPI (fichiers comparés)
- **Reste, maintenant** : créer le dépôt public et activer Pages, y envoyer le contenu, puis changer PRIVACY_URL (PR 86)
- **Reste, avant le passage en privé** : retirer ou adapter le mode test (dev_code.py lit GitHub sans compte), corriger les liens du README, garder les APK moins longtemps (apk.yml : 30 et 90 jours ; 1,2 Go gardés pour 500 Mo gratuits)
- **Reste, après** : la procédure nouvel-apk doit aussi lancer publish_site.py

### 2026-12-29 22:48 · Pris (session d46e4938)
