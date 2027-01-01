---
titre: Passer le code en privé sans perdre le mode test
type: technique
statut: en-cours
session: d46e4938-4726-5145-9a98-96a12c5985e3
fichiers: solfege/core/dev_code.py solfege/ui/dev_card.py solfege/core/edition.py omr_server/mac.sh .github/workflows/apk.yml README.md tests/test_dev_code.py
maj: 2027-01-01 14:15
---

# 133 · Passer le code en privé sans perdre le mode test

**En cours** · technique · mis à jour le 2027-01-01 14:15

## Description

Le dépôt du code va passer en privé. Ce qui le lisait sans compte doit continuer à marcher.

- **Mode test** : la clé GitHub gardée sur le téléphone (Réglages > Remarques, ticket 136)
- **Serveur sur le Mac** : la commande d'installation accepte la même clé
- **Compilations** : APK gardés moins longtemps, car un dépôt privé n'a que 500 Mo gratuits
- **Liens** : présentation, démo et politique de confidentialité à leur nouvelle adresse

## Journal

### 2027-01-01 14:15 · Note

Code prêt, à fusionner quand la page de confidentialité est en ligne à sa nouvelle adresse.

- **Fait** : clé GitHub de Réglages > Remarques, utilisée aussi par le mode test, commande du Mac avec la même clé, APK gardés 5 jours (Play Store : 14), liens vers mgl56.github.io/Pianauta
- **Tests** : 712 réussis
- **Reste** : compiler et installer un APK, y coller la clé, puis passer le dépôt en privé
- **À savoir** : sans cet APK, « Revenir au code de l'APK » ramènerait à une version sans clé

### 2027-01-01 14:14 · Pris (session d46e4938)
