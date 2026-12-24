---
name: nouvel-apk
description: Publier une nouvelle version de l'appli Android - monter la version, mettre à jour le README, la présentation HTML (docs/presentation), la démo web (docs/demo) et les captures, vérifier les partitions d'exemple (assets/examples), compiler l'APK, committer et taguer. À utiliser dès qu'on parle de faire / compiler / sortir un nouvel APK, une nouvelle version ou une release, ou de `task b` pour une version à distribuer.
---

# Nouvel APK : version, README, présentation, exemples

But : chaque APK distribué correspond à un commit tagué `vX.Y.Z` dont le README et la
présentation (GitHub Pages, `docs/`) décrivent exactement ce que fait cette version, avec des
captures à jour. Une simple compilation de test (`task b` pour essayer sur le téléphone)
ne demande pas tout ça : demander à l'utilisateur si c'est une version à publier en cas de doute.

## 0. Tickets (CLAUDE.md)

- `python3 tools/ticket.py list`. Fichiers touchés par cette procédure : `buildozer.spec`,
  `README.md`, `docs/presentation/index.html`, `docs/presentation/*.png`, éventuellement
  `assets/examples/` et `docs/demo/`.
- Si une autre session a pris l'un de ces fichiers, ou a des modifications non committées
  dans le dépôt : **prévenir l'utilisateur** et lui demander s'il faut attendre. Ne jamais
  committer les modifications d'une autre session (committer seulement ses propres fichiers,
  avec `git add <fichiers>`, jamais `git add -A` dans ce cas).
- Créer ou prendre un ticket `technique` « Version X.Y.Z » avec ces fichiers.

## 1. Ce qui a changé depuis la dernière version

- Dernière version : `git describe --tags --abbrev=0` (tags `vX.Y.Z`). S'il n'y a pas
  encore de tag, prendre le dernier commit qui a changé `version =` dans `buildozer.spec` :
  `git log -G'^version = ' --format='%h %s' -- buildozer.spec | head -1`.
- Lister les changements : `git log --oneline <dernière>..HEAD`, les tickets terminés
  (`tickets/`), et le diff non committé s'il appartient à cette session.
- En tirer une liste courte des changements **visibles par l'utilisateur** (nouveaux écrans,
  exercices, réglages, comportements). C'est elle qui guide toute la suite.

## 2. Numéro de version

`version = X.Y.Z` dans `buildozer.spec` (Buildozer en déduit le versionCode Android).
- nouvelle fonctionnalité → `Y+1`, `Z=0` ; corrections seules → `Z+1`.
- Si la version du fichier est déjà plus haute que le dernier tag (montée sans compilation
  publiée), ne pas monter une deuxième fois : le dire à l'utilisateur.
- Annoncer le numéro choisi à l'utilisateur.

## 3. Tests

`.venv/bin/python -m pytest -q tests` (ou `task t`). S'arrêter si ça échoue.
Si `omr_server/` a changé : `task st` (Docker).

## 4. Captures d'écran

Les captures du README et de la présentation sont dans `docs/presentation/ecranN.png`
(412×860). Les refaire pour les écrans qui ont changé, et en ajouter pour les nouveaux :

```bash
.venv/bin/python tools/screenshots.py --list                 # écrans et partitions disponibles
.venv/bin/python tools/screenshots.py ecran10=library ecran11=score:1
.venv/bin/python tools/screenshots.py --out <scratchpad> home=home   # pour essayer sans écraser
```

- L'outil lance l'appli dans Xvfb avec une base neuve (seuls les exemples sont présents).
  Avec `--demo`, un suivi d'exemple est ajouté, avec des écrans en situation (exercice en
  cours, résultats, statistiques, passage joué). Pour un autre écran, ajouter un cas dans
  `show` de `tools/demo_data.py`.
- **Regarder chaque capture** (outil Read) avant de l'utiliser : rien de coupé, pas de
  message d'erreur ou de diagnostic à l'écran, contenu représentatif.
- Toutes les captures viennent de `--demo`. Ne remplacer que celles dont l'écran a changé.
- Numéroter les nouvelles à la suite (`ls docs/presentation`).

## 5. Partitions d'exemple (`assets/examples/`)

Un dossier par exemple, décrit par `example.json` (`title`, `score_file`, `tempo`,
`measures`), installé au premier lancement par `Library.install_examples`.
- Si le format d'un fichier de partition, l'audio ou `example.json` a changé dans cette
  version, vérifier que l'exemple s'ouvre et se lit (`tools/screenshots.py ... =score:1`).
- Un nouvel exemple doit avoir son entrée dans le README (section Partitions) et dans la
  licence des ressources s'il vient d'ailleurs.
- `buildozer.spec` : vérifier que `source.include_exts` / `source.include_patterns`
  embarquent bien tous les types de fichiers des exemples.

## 6. README.md

- **Fonctionnalités** : ajouter / corriger chaque changement visible de l'étape 1.
- **Captures** en tête : les 3 premières résument l'appli ; une ligne de plus par grande
  fonctionnalité (ex. Partitions : `ecran10`, `ecran11`). `alt` descriptif en français.
- **Arborescence** : nouveaux fichiers et dossiers (`git diff --stat <dernière>..HEAD`,
  fichiers non suivis).
- **Développement / Taskfile / Contournements** : nouvelles commandes `task`, nouvelles
  dépendances, nouveaux contournements de compilation.
- **Licence des ressources** : toute nouvelle ressource tierce.

## 7. Présentation HTML (`docs/presentation/index.html`)

Page statique publiée sur GitHub Pages ; `docs/index.html` redirige dessus.
- Chaque grande fonctionnalité a sa `<section class="band">` ; alterner `band` / `band alt`.
  Réutiliser les classes existantes (`wrap two`, `shots`, `phone`, `modes`, `chips`).
- Mettre à jour l'en-tête (`lede`, chiffres de `facts`) si les nombres ont changé
  (nombre d'exercices, etc.), et les encarts devenus faux.
- Pied de page : `version X.Y.Z`.
- Vérifier le rendu : `task docs` puis ouvrir http://127.0.0.1:8080/presentation/
  (ou une capture avec un navigateur sans tête si disponible).

### Démo web (`docs/demo/index.html`)

Mettre à jour le README comprend toujours la présentation **et** la démo web, même hors d'une
nouvelle version. La démo est une réimplémentation séparée, en une seule page.
- Reprendre ce qui a changé dans ce qu'elle reproduit : noms, descriptions et icônes des
  exercices (`core/exercise.py`, `ui/widgets.py`), réglages, règles, aide-mémoire.
- La phrase d'introduction dit ce qui n'existe que dans l'application : la tenir à jour.
- Une grande fonctionnalité absente de la démo n'y est pas ajoutée d'office : créer un ticket
  « Démo web : … » et le dire à l'utilisateur.
- L'essayer au format téléphone : lancer chaque exercice modifié, sans erreur JavaScript.

## 8. Compilation

`task b` (`./build_apk.sh`) : long (jusqu'à 30 min la 1re fois). Le lancer en arrière-plan
(`run_in_background`) et continuer. L'APK est produit dans `bin/`. Ne pas installer sur
le téléphone (`task i`) sans que l'utilisateur le demande. En cas d'échec, voir
« Contournements en place » dans le README avant de changer quoi que ce soit.

## 9. Commit, tag, push

- Commit : « Version X.Y.Z : <résumé des changements> », avec seulement les fichiers de cette
  procédure (et ceux de la session).
- Tag annoté : `git tag -a vX.Y.Z -m "Version X.Y.Z"`.
- Pousser (`git push origin main --follow-tags`) seulement si l'utilisateur l'a demandé ;
  sinon le proposer.
- `python3 tools/ticket.py done N "version X.Y.Z : ..., tests, captures, APK bin/..."`.

## Compte rendu

Dire à l'utilisateur : le numéro de version, les changements listés, les captures refaites
ou ajoutées, les sections du README et de la présentation modifiées, le chemin de l'APK
(ou l'état de la compilation), et ce qui a été poussé ou non.
