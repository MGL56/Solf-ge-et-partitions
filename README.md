# Lecture de notes — apprentissage du solfège au piano

Application Android écrite en Python avec [Kivy](https://kivy.org). Elle fonctionne
hors ligne : toutes les données (séances, statistiques, planning, partitions) sont stockées
sur le téléphone. Seule la conversion des PDF de partitions passe par un serveur, le vôtre
(voir [omr_server/README.md](omr_server/README.md)).

**👉 [Voir la présentation de l'application](https://mgl56.github.io/Solf-ge-et-partitions/) · [Essayer la démo dans le navigateur](https://mgl56.github.io/Solf-ge-et-partitions/demo/)**

<p align="center">
  <img src="docs/presentation/ecran1.png" width="30%" alt="Accueil : objectif du jour et liste des exercices">
  <img src="docs/presentation/ecran3.png" width="30%" alt="Exercice de lecture en clé de sol avec le clavier de réponse">
  <img src="docs/presentation/ecran8.png" width="30%" alt="Statistiques : maîtrise note par note sur la portée">
</p>
<p align="center">
  <img src="docs/presentation/ecran10.png" width="30%" alt="Partitions : bibliothèque avec la partition d'exemple">
  <img src="docs/presentation/ecran11.png" width="30%" alt="Partition d'exemple regravée sur deux portées, avec le lecteur">
</p>

## Fonctionnalités

- **Clés** : sol, fa, ou les deux (système de piano avec accolade).
- **Étendue** : 1 octave (la portée seule), 2 octaves (jusqu'à 2 lignes supplémentaires) ou
  3 octaves (jusqu'à 4).
- **4 exercices**
  - *Temps limité* : durée fixée, page statique de 4, 5, 8 ou 10 notes qui se renouvelle.
  - *Défilement continu* : les notes défilent, il faut les trouver avant la ligne de lecture.
  - *Nombre de notes* : trouver N notes le plus vite possible.
  - *Contre-la-montre* : tempo (bpm), 1, 2 ou 4 temps par note sur la pulsation (avec clic
    de métronome), nombre d'erreurs avant game over, accélération optionnelle, record.
- **Écriture de notes** : les mêmes exercices (temps limité, nombre de notes,
  contre-la-montre) à l'envers. Le nom de la note est affiché sous la portée et on la place
  en touchant la portée : un aperçu suit le doigt et s'aimante sur la ligne ou l'interligne,
  et la note est posée au relâchement, y compris sur les lignes supplémentaires (au moins
  2 au-dessus et au-dessous de la portée). Toute octave est acceptée, ou la hauteur exacte
  (« Sol4 ») si l'option est activée dans les Réglages.
  Pendant le délai de validation (anneau), si la note est juste, on peut toucher la portée
  ailleurs pour écrire directement la suivante.
- **Réponse** (lecture) sur un clavier de piano d'une octave (noms des notes affichables ou non,
  notation Do Ré Mi ou C D E). La note trouvée est jouée (son de piano rendu par MuseScore).
- **Mode adaptatif** : les notes souvent ratées reviennent plus souvent.
- **Statistiques** : précision, temps de réponse et minutes de pratique par jour, maîtrise
  note par note affichée sur la portée, historique des séances.
- **Planning & rappels** : jours de séance, heure, objectif en minutes, relance si la
  séance n'est pas faite, suivi de la semaine, série en cours et taux de respect du planning.
- **Partitions** : photos d'une partition imprimée (scanner de documents de Google :
  recadrage et perspective, plusieurs pages ; ou photos de la galerie) ou PDF, convertis par votre serveur
  ([Audiveris](https://github.com/Audiveris/audiveris) puis MuseScore) en partition
  MusicXML et en fichier MuseScore `.mscz`. Import direct de fichiers MusicXML
  (`.mxl`/`.musicxml`). La partition est regravée pour l'écran du téléphone (accords,
  plusieurs voix, deux portées, ligatures, liaisons, triolets, armures, changements de
  clé), et un curseur suit la musique pendant la lecture. Le son est l'audio rendu par
  MuseScore sur le serveur. Changer le tempo fait rendre une nouvelle version par le
  serveur ; la lecture continue sur l'ancienne puis bascule au même endroit. Les 6
  derniers tempos rendus sont gardés sur le téléphone.

  Toucher une note y place la lecture ; reprises et cases de 1re/2e fois sont respectées.
  Export `.mscz`, MusicXML ou audio `.ogg` vers le stockage du téléphone.

  Une partition d'exemple (`assets/examples/partition_piano/` : MusicXML, `.mscz` et audio
  déjà rendus) est installée au premier lancement : elle s'écoute sans serveur.
- **Aide** : toutes les notes sur 3 octaves en clé de sol, en clé de fa ou sur les deux
  portées, avec les repères des lignes et interlignes et la numérotation des octaves.
- **Orientation** : portrait ou paysage (portée dans la longueur du téléphone), y compris
  pendant un exercice. Les marges des barres système d'Android 15 (edge-to-edge) sont
  respectées.
- **Gravure** : police SMuFL [Bravura](https://github.com/steinbergmedia/bravura) et cotes de
  gravure officielles (épaisseur des lignes, hampes, lignes supplémentaires).

## Arborescence

```
main.py                       application Kivy (navigation, sons, sauvegarde)
solfege/core/                 logique sans interface, testée
  notes.py                    notes, clés, positions sur la portée, tirage aléatoire
  exercise.py                 moteur des 4 modes (temps injecté)
  storage.py                  SQLite : séances, réponses, réglages
  planning.py                 planning, statuts de la semaine, série, assiduité
  synth.py                    génération des sons (WAV) en Python pur
  musicxml.py                 lecture des partitions MusicXML (.mxl, .musicxml)
  playback.py                 chronologie de lecture (reprises, tempo, nuances, pédale)
  audio_sync.py               correspondance audio MuseScore ↔ partition (curseur)
  engrave.py                  gravure d'une partition pour l'écran (liste d'affichage)
  library.py                  bibliothèque de partitions et suivi des conversions
  omr_client.py               client HTTP du serveur de conversion
solfege/platform/reminders.py pont pyjnius vers le receiver Android
solfege/platform/display.py   marges des barres système Android (insets)
solfege/platform/files.py     choix de fichiers / enregistrement (Storage Access Framework)
assets/examples/              partitions d'exemple installées au 1er lancement (un dossier + example.json chacune)
assets/sounds/                sons des exercices (piano MuseScore, effets synthétisés), embarqués dans l'APK
tools/gen_piano_samples.py    rend les notes de assets/sounds avec MuseScore (image Docker du serveur)
tools/gen_sounds.py           régénère les effets (et les notes absentes) de assets/sounds
solfege/ui/                   thème, portée, clavier, graphiques, écrans
  score_view.py, player.py    affichage d'une partition et lecteur audio
android_src/                  ReminderReceiver.java (rappels), FileHelper.java (copie de fichiers),
                              ScanHelper.java (scanner de documents ML Kit)
omr_server/                   serveur de conversion PDF → partition (Docker, à déployer sur un VPS)
p4a_hook.py                   déclare le receiver dans l'AndroidManifest
recipes/kivy/                 recette Kivy allégée pour python-for-android
build_apk.sh                  compilation de l'APK
buildozer.spec                configuration de compilation Android
docs/                         site GitHub Pages : présentation (docs/presentation/) et démo web (docs/demo/)
tests/                        tests unitaires (pytest)
```

## Développement sur ordinateur

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python "kivy[base]==2.3.1" pytest
.venv/bin/python -m pytest -q tests     # tests
.venv/bin/python main.py                # lance l'appli dans une fenêtre
```

Raccourcis avec [Task](https://taskfile.dev) (`task --list` pour tout voir) :
`task t` (tests), `task r` (lancer l'appli), `task b` (APK), `task i` (installer sur le
téléphone), `task d` (compiler + installer + lancer), `task log` (journaux Android),
`task sr` (serveur OMR local), `task st` (tests du serveur), `task demo` (site en local).

Les rappels ne sont actifs que sur Android ; sur ordinateur, le planning et le suivi
fonctionnent mais aucune notification n'est envoyée. Pour tester les partitions sur
ordinateur, le serveur de conversion peut tourner en local :

```bash
cd omr_server && docker build -t omr-server .
docker run --rm -p 127.0.0.1:8000:8000 -e OMR_TOKEN=$(openssl rand -hex 16) omr-server
# Dans l'appli, engrenage de l'écran Partitions : adresse http://127.0.0.1:8000, jeton ci-dessus
```

## Compiler l'APK Android

Buildozer fonctionne sous Linux (ou WSL). Installation une fois pour toutes :

```bash
sudo apt install -y openjdk-17-jdk autoconf automake libtool pkg-config cmake \
    zlib1g-dev libffi-dev libssl-dev libncurses-dev libltdl-dev
uv tool install --python 3.12 buildozer --with setuptools --with pip \
    --with "cython<3.1" --with-executables-from cython
```

Puis, à chaque compilation :

```bash
./build_apk.sh      # 1re fois : ~30 min (télécharge SDK + NDK, compile Python/Kivy)
```

L'APK est produit dans `bin/`. Pour l'installer sur un téléphone branché en USB (débogage
USB activé) :

```bash
~/.buildozer/android/platform/android-sdk/platform-tools/adb install -r bin/*.apk
```

Sur Android 13 et plus, l'application demande l'autorisation d'envoyer des notifications
quand les rappels sont activés. Les rappels utilisent des alarmes « non exactes » (aucune
permission spéciale) : ils peuvent arriver avec quelques minutes de décalage.

### Contournements en place (ne pas retirer sans vérifier)

- `build_apk.sh` supprime le venv hôte de python-for-android avant chaque compilation :
  p4a relance `python -m venv` sur l'ancien et pip devient incohérent.
- `recipes/kivy/` : recette Kivy sans `requests` ; sinon p4a tente d'installer avec le pip
  de l'hôte une roue Android de `charset_normalizer` et échoue.
- `p4a.branch` est figé sur une version publiée (master est instable).
- Une seule architecture (`arm64-v8a`), qui couvre les téléphones 64 bits.
- `solfege/ui/player.py` appelle directement SDL_mixer (bibliothèque déjà chargée par
  Kivy, retrouvée dans `/proc/self/maps`) pour lire l'audio MuseScore avec positionnement (`Mix_LoadMUS`, `Mix_SetMusicPosition`,
  `Mix_GetMusicPosition`), que l'API audio de Kivy ne permet pas. SDL_mixer ≥ 2.6 requis
  (2.6.3 dans python-for-android).
- Buildozer veut toujours la dernière version des build-tools Android ; si c'est une
  préversion introuvable, installer la version stable à la main :
  `sdkmanager --sdk_root=~/.buildozer/android/platform/android-sdk "build-tools;35.0.0"`.

## Licence des ressources

Police Bravura © Steinberg Media Technologies GmbH, SIL Open Font License 1.1
(`assets/fonts/OFL.txt`). Exemple de partition rendu avec la banque de sons
MuseScore_General © S. Christian Collins, licence MIT.
