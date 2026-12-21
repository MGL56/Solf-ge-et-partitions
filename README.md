# Lecture de notes — apprentissage du solfège au piano

Application Android écrite en Python avec [Kivy](https://kivy.org). Elle fonctionne
entièrement hors ligne : toutes les données (séances, statistiques, planning) sont stockées
dans une base SQLite locale sur le téléphone.

**👉 [Voir la présentation de l'application](https://mgl56.github.io/Solf-ge-et-partitions/) · [Essayer la démo dans le navigateur](https://mgl56.github.io/Solf-ge-et-partitions/demo/)**

<p align="center">
  <img src="docs/presentation/ecran1.png" width="30%" alt="Accueil : objectif du jour et liste des exercices">
  <img src="docs/presentation/ecran3.png" width="30%" alt="Exercice de lecture en clé de sol avec le clavier de réponse">
  <img src="docs/presentation/ecran8.png" width="30%" alt="Statistiques : maîtrise note par note sur la portée">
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
- **Réponse** (lecture) sur un clavier de piano d'une octave (noms des notes affichables ou non,
  notation Do Ré Mi ou C D E). La note trouvée est jouée (son de piano synthétisé).
- **Mode adaptatif** : les notes souvent ratées reviennent plus souvent.
- **Statistiques** : précision, temps de réponse et minutes de pratique par jour, maîtrise
  note par note affichée sur la portée, historique des séances.
- **Planning & rappels** : jours de séance, heure, objectif en minutes, relance si la
  séance n'est pas faite, suivi de la semaine, série en cours et taux de respect du planning.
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
solfege/platform/reminders.py pont pyjnius vers le receiver Android
solfege/platform/display.py   marges des barres système Android (insets)
assets/sounds/                sons pré-générés embarqués dans l'APK
tools/gen_sounds.py           régénère assets/sounds
solfege/ui/                   thème, portée, clavier, graphiques, écrans
android_src/                  ReminderReceiver.java (AlarmManager + notifications)
p4a_hook.py                   déclare le receiver dans l'AndroidManifest
recipes/kivy/                 recette Kivy allégée pour python-for-android
build_apk.sh                  compilation de l'APK
buildozer.spec                configuration de compilation Android
tests/                        tests unitaires (pytest)
```

## Développement sur ordinateur

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python "kivy[base]==2.3.1" pytest
.venv/bin/python -m pytest -q tests     # tests
.venv/bin/python main.py                # lance l'appli dans une fenêtre
```

Les rappels ne sont actifs que sur Android ; sur ordinateur, le planning et le suivi
fonctionnent mais aucune notification n'est envoyée.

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
- Buildozer veut toujours la dernière version des build-tools Android ; si c'est une
  préversion introuvable, installer la version stable à la main :
  `sdkmanager --sdk_root=~/.buildozer/android/platform/android-sdk "build-tools;35.0.0"`.

## Licence des ressources

Police Bravura © Steinberg Media Technologies GmbH, SIL Open Font License 1.1
(`assets/fonts/OFL.txt`).
