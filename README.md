# Pianauta — apprentissage du solfège au piano

Application Android écrite en Python avec [Kivy](https://kivy.org). Elle fonctionne
hors ligne : toutes les données (séances, statistiques, planning, partitions) sont stockées
sur le téléphone. Les photos et les PDF de partitions y sont lus aussi, une fois le lecteur de
notes téléchargé au premier scan (156 Mo). Un serveur de conversion reste possible, en option (voir [omr_server/README.md](omr_server/README.md)).

**👉 [Voir la présentation de l'application](https://mgl56.github.io/Pianauta/) · [Essayer la démo dans le navigateur](https://mgl56.github.io/Pianauta/demo/)**

<p align="center">
  <img src="docs/presentation/ecran1.png" width="30%" alt="Accueil : Mon parcours, objectifs et séance du jour, notes à renforcer et rubriques">
  <img src="docs/presentation/ecran19.png" width="30%" alt="Mon parcours : niveau en cours, prochaine étape et étapes du niveau">
  <img src="docs/presentation/ecran3.png" width="30%" alt="Exercice de lecture en clé de sol avec le clavier de réponse">
</p>
<p align="center">
  <img src="docs/presentation/ecran11.png" width="30%" alt="Menuet regravé sur deux portées, avec le lecteur">
  <img src="docs/presentation/ecran14.png" width="30%" alt="Passage d'un morceau joué au piano : notes justes en vert, une erreur en rouge">
  <img src="docs/presentation/ecran8.png" width="30%" alt="Progrès : maîtrise note par note sur la portée">
</p>
<p align="center">
  <img src="docs/presentation/ecran16.png" width="30%" alt="Théorie : les leçons acquises et la prochaine à suivre">
  <img src="docs/presentation/ecran12.png" width="30%" alt="Catalogue : morceaux livrés avec l'appli, classés par niveau">
  <img src="docs/presentation/ecran10.png" width="30%" alt="Morceaux : un morceau en cours déplié, avec l'avancement de chaque passage et de chaque main">
</p>

## Fonctionnalités

L'accueil propose trois rubriques : **Morceaux** (à écouter ou à apprendre), **Exercices de
solfège** et **Théorie** (un cours pas à pas, depuis zéro).
Au-dessus : **Mon parcours** (la prochaine étape en solfège et au piano), l'objectif et la séance
du jour, les notes à renforcer (exercice ciblé de 2 minutes) et la notion du jour (prochaine leçon
de théorie). En bas : les progrès,
le planning, les réglages et l'aide. Au premier lancement, on choisit sa langue, puis l'accueil propose les
premières notes.

- **Langues** : français, anglais, allemand, italien et espagnol, au choix au premier lancement puis
  dans Réglages. Les noms des notes suivent la langue (C D … H en allemand). Les textes sont écrits
  en français dans le code et traduits dans `solfege/lang/` ; `python3 tools/translations.py` liste
  ceux qui manquent.
- **Clés** : sol, fa, ou les deux (système de piano avec accolade).
- **Étendue** : 1 octave (la portée seule), 2 octaves (jusqu'à 2 lignes supplémentaires) ou
  3 octaves (jusqu'à 4).
- **4 exercices**
  - *Chrono* : durée fixée, page statique de 4, 5, 8 ou 10 notes qui se renouvelle.
  - *Notes qui défilent* : les notes défilent, il faut les trouver avant la ligne de lecture.
    Quand le temps est écoulé, on finit les notes déjà affichées.
  - *Série de notes* : trouver N notes le plus vite possible.
  - *Survie* : tempo (bpm), 1, 2 ou 4 temps par note sur la pulsation (avec clic
    de métronome), nombre de vies, accélération optionnelle, record.
  - Avant de commencer, seuls la clé, l'étendue et le réglage principal (durée, nombre de notes
    ou tempo) sont affichés, plus les « Paramètres avancés » de Survie (temps par note, vies,
    accélération). Ce qui vaut pour les quatre exercices se règle une seule fois, avec
    l'engrenage en haut de la liste : réponse au piano, contenu, armure, notes par page...
- **Écriture de notes** : les mêmes exercices (chrono, série de notes,
  survie) à l'envers. Le nom de la note est affiché sous la portée et on la place
  en touchant la portée : un aperçu suit le doigt et s'aimante sur la ligne ou l'interligne,
  et la note est posée au relâchement, y compris sur les lignes supplémentaires (au moins
  2 au-dessus et au-dessous de la portée). Toute octave est acceptée, ou la hauteur exacte
  (« Sol4 ») si l'option est activée dans les Réglages.
  Pendant le délai de validation (anneau), si la note est juste, on peut toucher la portée
  ailleurs pour écrire directement la suivante. Ce délai se règle (aucun, de 0,5 à 1,2 s, ou
  validation manuelle).
- **Réponse** (lecture) sur un clavier de piano d'une octave (noms des notes affichables ou non,
  notation Do Ré Mi ou C D E). La note trouvée est jouée (son de piano rendu par MuseScore).
  Avec l'option « Lecture : hauteur exacte », le clavier couvre toute l'étendue de
  l'exercice (les Do portent leur numéro d'octave, le do central est repéré même sans les
  noms) et il faut la bonne touche : une erreur d'octave est signalée et comptée à part dans
  les confusions.
- **S'entraîner sur ses partitions** : dans les réglages des exercices (l'engrenage),
  « Notes : D'une partition » puis le morceau (ou menu ••• d'une partition), lire ses notes au hasard (les plus fréquentes plus souvent, avec l'armure du morceau)
  ou dans l'ordre, main droite ou main gauche, page après page comme un déchiffrage.
- **Oreille** : la note est jouée sans être montrée (précédée du Do4 de référence si
  souhaité), on la retrouve au clavier ; elle s'affiche sur la portée une fois trouvée.
  **Reconnaître à l'oreille** avance par étapes : Do, Mi, Sol d'abord, puis toute la gamme et
  les touches noires.
- **Lecture rythmique** : mesures à 4/4 (noires et blanches, puis croches, puis notes
  pointées et silences) à frapper sur la pulsation du métronome, après un compte à
  rebours ; chaque note passe en vert ou en rouge, écart moyen et précision en fin de
  séance.
- **Répondre sur son piano** (« Répondre avec », avant de commencer un exercice de lecture,
  sur la liste des exercices ou dans Réglages) : au micro, sur un vrai piano, ou sur un clavier
  MIDI branché en USB (aussi en lecture rythmique). Au micro, les notes se jouent une à la fois
  (détection de hauteur YIN en Java) ; les intervalles et les accords aussi d'un coup, à la
  hauteur écrite et sans signaler les fausses notes. Pas de micro pour l'oreille ni le rythme.
  Le son de l'appli est alors coupé. « Tester le micro ou le clavier MIDI » affiche les notes
  entendues.
- **Mon parcours** : 100 petits niveaux en solfège, rangés en dix parties, et cinq niveaux au piano.
  Un niveau de solfège ne demande qu'une chose : une leçon, une ou deux notes de plus à lire ou à
  écrire, ou un exercice de rapidité sur ce qui est déjà appris. Répondre vite et juste l'acquiert
  en une fois et fait sauter les chronos plus lents, hésiter demande une deuxième fois, se tromper
  ajoute un exercice court sur les notes ratées. Au piano, le tempo proposé suit la réponse
  « Facile », « Réussi » ou « Difficile ». Un niveau trop simple se passe sans le faire, et on peut
  reprendre le parcours où on veut.
- **Séance du jour** : deux parties, solfège et piano, qui se lancent l'une sans l'autre et durent
  le temps de leur objectif dans le planning. Elle enchaîne les prochains exercices du parcours et
  les passages du morceau à apprendre, réunis sous son nom. Les prochaines leçons de théorie sont proposées à part, sous
  les exercices de solfège. Une séance interrompue se reprend dans la journée.
- **Gammes et arpèges** : 23 tonalités (majeures et mineures harmoniques) en 5 niveaux, une ou
  deux octaves, mains séparées ou ensemble. Les doigtés usuels sont affichés sous la portée et
  sur le clavier, la note à jouer suit le métronome. Une gamme est proposée chaque jour.
- **Morceaux** : une seule liste de cartes à déplier, les morceaux commencés en premier. Repliée, la
  carte montre le niveau de difficulté (petite jauge grise) et, seulement si le morceau est
  commencé, une ligne « En cours » avec sa barre d'avancement et les révisions à faire. Dépliée, elle
  montre une ligne pour tout le morceau (icône de partition), puis chaque passage avec une case par
  main (gauche, droite, ensemble). Toucher une case la choisit, sans rien lancer ; à l'ouverture,
  c'est l'étape conseillée qui est choisie. En haut de la carte, un bloc dit ce qui est choisi ;
  « Jouer » l'ouvre, et « Écouter » et « Commencer » sont alors côte à côte, sans que rien ne démarre
  seul. Dans un long morceau, ce bloc reste visible en défilant. Le menu
  « ••• » renomme, imprime et ouvre les réglages du morceau (tempo visé, découpage, ne plus l'apprendre).
  Un morceau pas encore commencé s'affiche de la même façon, découpé d'office par 4 mesures
  (modifiable dans « ••• ») ; il passe « En cours » quand un premier passage est joué. Le
  catalogue des morceaux fournis et « Ajouter » restent en bas de l'écran.
  L'engrenage règle l'écoute du piano, le métronome et la lecture des photos et des PDF.
- **Écrire une partition** (« Ajouter », puis « Écrire une partition ») : titre (obligatoire), une ou deux
  portées, mesure, tonalité et tempo, puis les notes au clavier, avec leur durée (de la ronde à
  la double croche, pointée ou non). Un piano miniature montre l'octave affichée et permet d'en
  changer. Silences, accords, écoute et annulation ; les barres de
  mesure se placent seules et une note trop longue est coupée et liée. Toucher une note la
  remplace, l'efface ou permet d'insérer avant ; la suite de la main se décale. Toucher le titre
  rouvre les réglages. La partition est enregistrée en quittant (« Continuer à écrire » pour la
  reprendre), puis s'écoute, s'apprend et s'exporte comme les autres. Pas de triolets, de nuances,
  de paroles ni de seconde voix dans une main.
- **Apprendre un morceau** : une partition est découpée en passages (modifiables),
  joués en trois rubriques : main gauche, main droite, mains ensemble. Chacune garde,
  par passage, le tempo atteint et la prochaine révision ; une main seule n'affiche que sa
  portée. L'appli propose le passage à jouer maintenant. « Commencer » lance un
  compte à rebours (3, 2, 1, Go !), puis une barre avance sur l'extrait gravé au tempo choisi ; « Écouter » joue
  seulement les mesures affichées, et une seule main si on n'en joue qu'une. C'est le même lecteur
  que pour un morceau entier : barre à déplacer, tempo, pédale, mesures par ligne, plein écran.
  Pendant que la barre avance, le piano est écouté, au micro ou en MIDI (au choix avec le
  bouton métronome du lecteur, ou l'engrenage de « Morceaux ») : chaque note passe en vert si elle est juste et en rythme, en rouge sinon, avec un
  bilan à la fin. Au micro, les accords sont reconnus parmi les notes attendues, et le
  métronome se tait après le compte à rebours. « Sans écoute », la barre avance sans rien juger.
  Le métronome bat les temps de la mesure, la blanche, la noire ou la croche, ou se coupe. Une fois le passage joué, le bouton devient une
  flèche en boucle pour le rejouer.
  Les gammes ne sont pas écoutées. À la fin, on indique
  soi-même « difficile », « réussi » ou « facile », ce qui fixe la date de révision. Le temps
  passé compte dans l'objectif du jour.
- **Jouer un morceau** en entier, sans l'apprendre : ni passages ni avancement, le morceau reste
  « pas commencé ». Le même écran fait écouter la partition (« Écouter ») et la fait jouer
  (« Commencer ») : même barre au tempo et même écoute du piano que pour un passage, avec le
  même compte à rebours, reprises comprises ; la ligne jouée monte en haut de l'écran. La barre se
  déplace avec le doigt, d'une ligne à l'autre, à l'arrêt comme pendant la lecture : « Écouter » et
  « Commencer » partent de là, et la note la plus proche est retenue au lâcher. Le temps joué
  compte dans Progrès ; il est enregistré en quittant la partition, à partir de 15 secondes.
- **Intervalles, accords, groupes** (lecture) : deux notes superposées dont on nomme
  l'intervalle (de la seconde à l'octave), accords de trois notes (tierces superposées) à
  jouer au clavier dans n'importe quel ordre, ou groupes de notes en mouvement mélodique
  (degrés conjoints et petits sauts, avec passages d'une portée à l'autre) pour lire en
  avance. Statistiques à part pour les intervalles et les accords.
- **Armures et altérations** (lecture) : armure de 7 bémols à 7 dièses, et altérations
  accidentelles (dièses, bémols, bécarres) plus ou moins fréquentes. Une page d'exercice
  est une mesure : une altération vaut jusqu'à la fin de la page (en défilement continu,
  chaque note porte son signe). Les touches noires du clavier répondent ; une touche
  noire vaut pour le dièse comme pour le bémol. Une altération oubliée est signalée et
  comptée à part dans les confusions.
- **Apprendre les notes**, par notes repères (lecture ou écriture) : on apprend d'abord quelques
  repères (Do4, Sol4, Do5 en clé de sol ; Do3, Fa3, Do4 en clé de fa), puis leurs voisines
  deux par deux, et enfin les deux clés ensemble. L'étendue se choisit : 1 octave (la portée
  seule, 5 niveaux par clé), 2 octaves (7 niveaux) ou 3 octaves (11 niveaux, jusqu'à 3 lignes
  supplémentaires) ; ce qui est acquis dans une étendue compte dans les autres. Un niveau se
  débloque quand toutes les notes vues sont trouvées justes et sans hésiter ; les nouvelles
  notes sortent plus souvent. En cas d'erreur, un indice donne l'intervalle depuis le repère
  le plus proche (« Repère : Sol4 (2e ligne) · une seconde au-dessus ») sans donner la réponse.
- **Mode adaptatif** : les notes mal connues reviennent plus souvent. Une note n'est
  considérée comme maîtrisée que trouvée juste **et** vite (une réponse juste mais lente
  compte en partie comme une erreur), et les réponses anciennes pèsent moins : une note
  réussie il y a longtemps revient pour être révisée.
- **Confusions** : les erreurs les plus fréquentes (« Fa3 → répondu Ré ») et des conseils
  ciblés quand elles trahissent une lecture dans la mauvaise clé ou une confusion
  ligne / interligne (statistiques et fin de séance).
- **Progrès**, en deux onglets, sur 7, 30 ou 90 jours ou depuis le début (à choisir dans les Réglages) :
  - *Solfège* : précision par jour et par type d'exercice, temps de réponse, leçons de théorie
    acquises, maîtrise note par note sur les deux portées (sol et fa), confusions.
  - *Morceaux* : passages au tempo, part de notes justes (quand le piano est écouté), minutes
    par jour, passages à rejouer, avancement de chaque morceau.
  - Dans chaque onglet, l'historique des dernières séances se déplie en touchant sa ligne.
- **Planning** : jours de séance, heure, objectif en minutes, relance si la
  séance n'est pas faite, suivi de la semaine, série en cours et taux de respect du planning.
  Sur l'accueil, chaque pastille de la semaine montre le solfège à gauche et le piano à droite.
  Tout exercice compte, dans la séance du jour ou en dehors ; les leçons de théorie ne comptent pas.
  Un second planning, facultatif, concerne les morceaux : ses propres jours, heure, objectif et
  rappel. Les changements s'appliquent avec « Enregistrer ».
- **Niveau** : chaque partition importée reçoit un niveau, de « Premiers pas » à « Avancé », avec une
  petite jauge à quatre barres, la même que pour les morceaux livrés. Il est estimé d'après la densité des notes, l'étendue, la longueur, les
  altérations, les accords larges et l'armure.
- **Partitions** : photos d'une partition imprimée (scanner de documents de Google :
  recadrage et perspective ; ou photos de la galerie), réunies en une seule partition de 20 pages au
  plus, à ranger avant la lecture ; ou PDF, lus sur le téléphone
  par [homr](https://github.com/liebharc/homr), le même lecteur sert, en option,
  sur un serveur (un Mac, ou un VPS qui y ajoute le son de MuseScore). On obtient une partition
  MusicXML et en fichier MuseScore `.mscz`. Import direct de fichiers MusicXML
  (`.mxl`/`.musicxml`). La partition est regravée pour l'écran du téléphone (accords,
  plusieurs voix, deux portées, ligatures, liaisons, triolets, armures, changements de
  clé, nuances, soufflets, accents), et un curseur suit la musique pendant la lecture. Le son est
  fabriqué sur le téléphone, sans connexion, avec des notes de piano embarquées, plus ou moins
  fort selon les nuances et les accents. Le bouton « Ped » ajoute la pédale, morceau par morceau :
  celle de la partition si elle y est écrite, sinon une pédale devinée d'après les accords (sur une
  photo ou un PDF, elle est toujours devinée : le lecteur ne reconnaît pas ce signe). Sur une photo ou un PDF, les mots
  (« cresc. », « dim. ») ne sont pas lus. Si le serveur est choisi pour les lire, il rend aussi l'audio
  avec MuseScore, utilisé dès qu'il est prêt. Changer le tempo agit tout de suite, même en cours de
  lecture : le son est étiré sur l'appareil, sans changer la hauteur des notes, pendant qu'une
  version exacte se prépare, utilisée à la pause suivante. Les 6 derniers tempos
  rendus sont gardés sur le téléphone.

  Toucher une note, ou glisser sur la barre de progression, y place la lecture ; reprises et cases de 1re/2e fois sont respectées.
  Le bandeau du haut s'efface pendant la lecture et revient à la pause. Le bouton plein écran
  (quatre coins, dans la barre de lecture) le masque aussi à l'arrêt, avec les barres d'Android ;
  le même bouton, ou le retour du téléphone, le fait revenir.
  « − 3 mesures + », en haut, règle le nombre de mesures par ligne, de 1 à 8, pour cette partition ;
  la taille des notes suit (moins de mesures, notes plus grandes), et une ligne qui resterait
  illisible est coupée. Toucher le nombre permet de revenir en automatique.
  **Corriger les notes** (crayon en haut de la partition) rattrape les erreurs de reconnaissance :
  toucher une note pour la monter, la descendre, l'altérer ou la supprimer, compléter un
  accord, mettre une note à la place d'un silence. Les corrections s'enregistrent sur la
  partition ou dans une copie ; la version d'origine est conservée. Les durées ne se
  corrigent pas dans l'appli : passer par MuseScore, puis réimporter en MusicXML.
  Export `.mscz`, MusicXML ou audio `.ogg` vers le stockage du téléphone.
- **Impression** (« Imprimer », en touchant un morceau ou dans le menu ••• d'une partition) : pages A4
  en noir sur blanc, même en mode sombre, par la fenêtre d'impression d'Android (imprimantes
  Wi-Fi ou « Enregistrer en PDF »). Sur ordinateur, dans le navigateur.
- **Suppression** : « Supprimer », dans le menu ••• d'un morceau déplié ou d'une partition ouverte, après
  confirmation. Un morceau du catalogue peut y être repris ensuite.

- **Catalogue** (en bas de « Morceaux ») : 193 morceaux libres de droits, livrés
  avec l'appli, de « Frère Jacques » à « Clair de lune ». Ils sont rangés par type (chansons,
  Noël, danses, études, préludes, sonates, ragtimes…) ou par niveau, de 1 à 4. Le champ en haut
  de l'écran cherche dans le titre, le compositeur et le type, sans tenir compte des accents. Ils
  ne se mélangent pas avec les partitions importées. Un morceau du catalogue que l'on apprend
  s'affiche dans « Morceaux », comme une copie faite par l'utilisateur. L'écran « Sources et droits » donne l'origine de
  chacun. Les nuances, les ornements et les doigtés ne sont pas affichés.
- **Théorie** : 18 leçons courtes en 5 chapitres (clavier et portée, rythme, tonalités,
  intervalles et accords, lecture d'une partition). Les portées, claviers et rythmes se
  touchent et s'écoutent. Chaque leçon finit par 5 questions tirées au hasard (4 bonnes
  réponses pour la valider) et propose l'exercice de l'appli qui va avec. Le contenu est dans
  `solfege/core/theory.py`.
- **Aide-mémoire** (dans Théorie) : toutes les notes sur 3 octaves en clé de sol, en clé de fa ou sur les deux
  portées, avec les repères des lignes et interlignes et la numérotation des octaves.
- **Sauvegarde** (Réglages > Données) : enregistrer statistiques, réglages et partitions dans un
  fichier `.zip`, et le restaurer sur un autre téléphone. Une copie est aussi confiée à la
  sauvegarde Google du téléphone (limitée à 25 Mo : seul ce fichier y est inclus) et reprise à
  la réinstallation. Le jeton du serveur, les sons, les PDF et les photos n'y sont pas.
- **Mode sombre** (Réglages > Apparence) : fond presque noir et boutons ambre, partitions comprises.
  Le changement est immédiat : l'appli recrée ses écrans avec les couleurs de `solfege/ui/theme.py`.
- **Rapport d'erreur** : après un arrêt inattendu, l'appli propose de l'envoyer à l'ouverture
  suivante ; rien ne part sans l'accord de l'utilisateur.
- **Visite guidée** : au premier lancement, chaque partie de l'accueil est éclairée tour à tour et
  expliquée, le reste étant assombri. Les autres écrans ont leurs propres explications, à leur
  première ouverture. On peut les passer, et les revoir depuis Aide. Après une mise à jour, ceux qui
  connaissent déjà la visite ne voient que les nouveautés.
- **Aide et suggestions** (« Aide », sur l'accueil) : proposer une amélioration, signaler un problème
  ou poser une question par un e-mail prêt à compléter, et réponses aux questions courantes.
  L'adresse de contact est `CONTACT_EMAIL`, dans `solfege/core/support.py`.
- **Orientation** : portrait ou paysage (portée dans la longueur du téléphone), y compris
  pendant un exercice : l'écran suit le téléphone quand on le tourne, et l'icône en haut
  à droite le fait basculer aussi, même si la rotation du téléphone est bloquée. Les marges des barres système d'Android 15 (edge-to-edge) sont
  respectées.
- **Gravure** : police SMuFL [Bravura](https://github.com/steinbergmedia/bravura) et cotes de
  gravure officielles (épaisseur des lignes, hampes, lignes supplémentaires).

## Arborescence

```
main.py                       application Kivy (navigation, sons, sauvegarde)
launcher.py                   mode test : lance le code téléchargé à la place de celui de l'APK
solfege/core/                 logique sans interface, testée
  notes.py                    notes, clés, positions sur la portée, tirage aléatoire
  exercise.py                 moteur des 4 modes (temps injecté)
  mastery.py                  maîtrise des notes (justesse, vitesse, oubli) et confusions
  levels.py                   niveaux en solfège et au piano : objectifs et mesure
  course.py                   les 100 niveaux du parcours de solfège
  journey.py                  « Mon parcours » : prochaine étape et allure
  path.py                     parcours par notes repères (pistes, niveaux, indices)
  keys.py                     armures, altérations affichées (règle de la mesure)
  score_drill.py              exercices tirés d'une partition (au hasard, dans l'ordre)
  rhythm.py                   lecture rythmique (mesures, temps attendus, correction)
  practice.py                 travail au piano : auto-évaluation, révision espacée, minuteur
  scales.py                   gammes et arpèges : notes, doigtés, niveaux, suivi
  pieces.py                   apprendre une partition : passages, avancement, extrait de partition
  listening.py                jeu au piano comparé à la partition (juste, en rythme)
  daily.py                    composition de la séance du jour
  i18n.py                     langue de l'appli : tr(), pluriels, noms des notes, dates
  storage.py                  SQLite : séances, réponses, réglages
  planning.py                 planning, statuts de la semaine, série, assiduité
  synth.py                    génération des sons (WAV) en Python pur
  musicxml.py                 lecture des partitions MusicXML (.mxl, .musicxml)
  score_edit.py               correction des notes d'une partition MusicXML
  composer.py                 écriture d'une partition : saisie, mesures, MusicXML
  playback.py                 chronologie de lecture (reprises, tempo, nuances, pédale)
  phone_sound.py              son d'une partition fabriqué sur l'appareil, sans serveur
  audio_sync.py               correspondance audio MuseScore ↔ partition (curseur)
  stretch.py                  étirement du son sans changer sa hauteur (ordinateur)
  engrave.py                  gravure d'une partition pour l'écran (liste d'affichage)
  library.py                  bibliothèque de partitions et suivi des conversions
  catalogue.py                morceaux libres livrés avec l'appli : types, niveaux, recherche
  difficulty.py               niveau d'une partition, estimé d'après ses notes (critères et poids)
  rotation.py                 retour à la rotation automatique après un appui sur « tourner l'écran »
  page_stack.py               photos réunies en une seule partition, avant la lecture
  page_reader.py              lecture d'une photo de partition sur l'appareil, avec homr
  hairpins.py                 soufflets (crescendo, diminuendo) cherchés sur l'image de la page
  dynamics.py                 volume de chaque note : nuances, soufflets, accents
  pedal.py                    pédale à l'écoute : écrite, ou devinée d'après l'harmonie
  omr_client.py               client HTTP du serveur de conversion
  backup.py                   sauvegarde des données : fichier à garder, restauration, copie pour Google
  crash.py                    garde la dernière erreur inattendue pour le rapport
  tour.py                     visites guidées : explications de chaque écran, visites déjà vues
  support.py                  aide : adresse de contact, messages, questions courantes
  dev_code.py                 mode test : téléchargement du code d'une branche GitHub
  keyboard_room.py            place à laisser au clavier du téléphone, mesurée ou estimée
  feedback.py                 message en préparation pour Claude : texte, captures et pièces jointes
  attachment.py               photo ou fichier du téléphone : réduction, nom, limite de poids
  outbox.py                   messages à Claude en cours d'envoi, l'un après l'autre
  remark_post.py              messages à Claude dans un dépôt GitHub privé
  talks.py                    discussions avec Claude relues de ce dépôt : messages, captures, état
solfege/platform/reminders.py pont pyjnius vers le receiver Android
solfege/platform/display.py   marges des barres système Android (insets)
solfege/platform/keyboard.py  clavier Android : correction du texte, hauteur
solfege/platform/native_text.py  champ de texte d'Android, pour écrire à Claude
solfege/platform/files.py     choix de fichiers / enregistrement (Storage Access Framework)
solfege/platform/note_input.py clavier MIDI et micro (MidiInput, MicInput en Java)
solfege/platform/sounds.py    sons courts des exercices sur Android (SoundPool)
solfege/platform/crash_report.py  rapport d'erreur : version, téléphone, partage
solfege/platform/dev_mode.py  mode test : redémarrage de l'appli, ouverture d'une page
solfege/platform/github_key.py  clé d'accès GitHub, gardée hors des sauvegardes
solfege/platform/share.py     partage d'images et d'un texte avec l'appli Claude
solfege/platform/phone_render.py fabrication du son d'une partition en tâche de fond
solfege/platform/page_reading.py lecture des photos sur Android : pages d'un PDF, écran allumé
solfege/platform/onnx_android.py calculs de homr sur Android (ONNX Runtime en Java)
solfege/platform/media.py     lecture d'un fichier audio à vitesse réglable (Android, SDL)
assets/catalogue/             morceaux libres livrés avec l'appli (MusicXML) et leur description
assets/sounds/                sons des exercices (piano MuseScore, effets synthétisés), embarqués dans l'APK
assets/piano/                 notes de piano longues (une touche sur trois), pour le son des partitions
tools/gen_piano_samples.py    rend les notes de assets/sounds et assets/piano avec MuseScore (image Docker du serveur)
tools/gen_sounds.py           régénère les effets (et les notes absentes) de assets/sounds
tools/build_catalogue.py      construit assets/catalogue depuis Mutopia et tools/catalogue/
tools/ly2xml.py               convertit une partition de piano LilyPond en MusicXML
tools/screenshots.py          captures d'écran de l'appli (README et présentation)
tools/demo_data.py            suivi d'exemple pour ces captures (option --demo)
tools/native_id.py            note dans l'APK ce qui demande une nouvelle compilation, et sa version
tools/ticket.py, tickets/     suivi du développement : tickets et idées
tools/vscode-tickets/         extension VS Code qui affiche les tickets
solfege/ui/                   thème, portée, clavier, graphiques, écrans
  score_view.py, player.py    affichage d'une partition et lecteur audio
  feedback.py                 bouton pour écrire à Claude, par-dessus les écrans
  captures.py                 ce qu'on joint aux messages : photo, fichier, captures en réserve
  talks.py                    liste des discussions avec Claude, et leurs messages
  screens/passage.py          jouer un passage : le lecteur de score.py, réduit à quelques mesures
  play_along.py               jouer avec la partition : barre au tempo, notes jugées
android_src/                  ReminderReceiver.java (rappels), FileHelper.java (copie de fichiers),
                              ScanHelper.java (scanner de documents ML Kit), MidiInput.java et
                              MicInput.java (entrées), PitchDetector.java, ChordDetector.java et
                              NoteTracker.java (reconnaissance des notes au micro),
                              OnnxSession.java et PdfPages.java (lecture des photos et des PDF)
solfege/vendor/homr/          homr 1.0.0, copié sans changement (AGPL-3.0 et permission pour les applis)
omr_server/                   serveur de lecture des photos et PDF (sur un Mac, ou un VPS avec Docker)
p4a_hook.py                   receiver des rappels et règles de sauvegarde dans l'AndroidManifest
recipes/                      recettes Kivy et OpenCV allégées pour python-for-android
build_apk.sh                  compilation de l'APK
.github/                      compilation de l'APK par GitHub (bouton, image)
buildozer.spec                configuration de compilation Android
docs/                         site GitHub Pages : présentation (docs/presentation/), démo web (docs/demo/) et
                              politique de confidentialité (docs/confidentialite/)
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
`task sr` (serveur OMR local), `task st` (tests du serveur), `task demo` (site en local),
`task k` (tickets), `task idea -- "..."` (noter une idée).

Le développement est suivi dans `tickets/` ; les règles sont dans [CLAUDE.md](CLAUDE.md).

Les rappels ne sont actifs que sur Android ; sur ordinateur, le planning et le suivi
fonctionnent mais aucune notification n'est envoyée. Pour tester les partitions sur
ordinateur, le serveur de conversion peut tourner en local :

```bash
docker build -f omr_server/Dockerfile -t omr-server .
docker run --rm -p 127.0.0.1:8000:8000 -e OMR_TOKEN=$(openssl rand -hex 16) omr-server
# Dans l'appli, engrenage de l'écran « Morceaux », Lecture des partitions : adresse http://127.0.0.1:8000, jeton ci-dessus
```

## Tester sur le téléphone sans compiler

**Réglages > Mode test**, dans l'appli : choisir une branche, **Mettre à jour**, redémarrer. Le
code Python et les ressources sont téléchargés depuis GitHub (environ 10 Mo) et remplacent ceux
de l'APK ; les données ne changent pas. Une modification doit donc être poussée pour être testée,
mais pas forcément fusionnée.

La liste montre `main`, les branches sans pull request, puis les autres par numéro de pull request,
de la plus récente à la plus ancienne : « n° 50 · Trois couleurs, chacune avec un rôle ».

Ensuite, pas besoin d'y revenir : l'accueil propose chaque nouvelle version de la branche utilisée,
et un bouton reste dans « Mes discussions » tant qu'elle n'est pas installée. Il la télécharge, puis
redémarre l'appli.

- **Dépôt privé** : il faut la clé GitHub de **Réglages > Discuter avec Claude**, avec accès à ce dépôt.
- **Retour en arrière** : « Revenir au code de l'APK ». C'est automatique si le nouveau code
  plante avant de s'afficher ; l'erreur est alors montrée dans la carte Mode test.
- **Nouvel APK installé** : il remplace le code téléchargé.
- **Version en cours** : la carte Mode test affiche la date, la branche et le commit de l'APK
  installé, et le code utilisé.
- **Il faut un nouvel APK** quand `android_src/`, `recipes/`, `p4a_hook.py` ou `buildozer.spec`
  changent (hors version, icônes et listes de fichiers `source.*`). L'appli le signale et ouvre la page de compilation.

### Discuter avec Claude en testant

**Réglages > Discuter avec Claude > Bouton pour écrire à Claude** affiche une pastille sur tous les
écrans (elle se déplace en la faisant glisser). La toucher ouvre les
discussions, avec leur état ; le nouveau message s'écrit en bas de la liste. **Rester appuyé** dessus
capture l'écran sans le quitter, et garde l'image dans une réserve. Le « + » à gauche du
message joint une photo ou un fichier du téléphone (3 Mo au plus par message), ou des captures de cette
réserve, qu'on peut aussi y supprimer ; son nombre dit combien il en reste. Une capture envoyée quitte la réserve, une capture retirée du message y retourne. Toucher une discussion montre les réponses de Claude et permet d'y
répondre ; la pastille compte celles à lire. Claude donne à chaque discussion un titre qui la résume.
Le menu « ••• » d'une discussion, dans la liste ou en haut de ses messages, la termine ou la supprime : un nouveau
message rouvre une discussion terminée, et une discussion supprimée disparaît de l'appli mais reste sur GitHub
(fermée, étiquette `supprimé`). La pastille
s'efface dans les discussions, pour ne cacher aucun message : l'ampoule en haut à droite capture alors l'écran. Un
message envoyé s'affiche aussitôt dans sa discussion, avec ses captures en grand. On peut écrire la
suite sans attendre : les messages partent l'un après l'autre, et reviennent dans la barre si l'envoi
échoue. Absent de la version Play Store.

- **Avec une clé GitHub** (même rubrique > Ajouter une clé GitHub) : une issue par discussion dans le
  dépôt privé `MGL56/Pianauta-remarques`, un commentaire par message. Chaque envoi lance une tâche du
  projet Claude, qui lit et répond avec `python3 tools/remarques.py`. La clé lit le code et écrit des
  issues, rien d'autre ; elle reste sur le téléphone, hors des sauvegardes.
- **Réponses** : relues quand l'appli est ouverte, sans notification.
- **Images et choix de Claude** : ses maquettes s'affichent dans la discussion (les toucher les agrandit,
  deux doigts ou un double appui zooment) et ses questions ont des boutons. Seul le dernier message de
  Claude attend un choix. `tools/remarques.py` les envoie avec `--image` et `--choice`, et vérifie qu'un
  choix vient bien de la clé du téléphone. Claude peut aussi ouvrir une discussion (`--open`), par exemple
  pour demander une fusion ; la pastille la signale en deux minutes environ.
- **Sans clé** : partage vers l'appli Claude (Android 10 ou plus), sans réponse dans l'appli. Les
  captures passent par l'album « Pianauta » de la galerie, vidé au message suivant.

## Compiler l'APK Android

### Depuis GitHub, sans PC

Onglet **Actions** du dépôt > **Compiler l'APK** > **Run workflow**. L'APK se télécharge en
bas de la page de la compilation (5 jours, connecté à GitHub), après 3 à 4 minutes. Python, Kivy et les outils
Android sont déjà compilés dans une image (`.github/android/Dockerfile`, gardée sur ghcr.io),
refaite automatiquement quand `buildozer.spec` (hors version, icônes et `source.*`), `build_apk.sh`,
`p4a_hook.py`, `recipes/` ou l'image changent (15 à 30 minutes de plus cette fois-là).

Le menu **Version à compiler** propose aussi **Play Store** : le fichier `.aab` signé, à envoyer
dans la Play Console, et un `-essai.apk` au contenu identique pour l'essayer. C'est une appli à
part (`org.solfege.pianauta`), sans le mode test, que Google interdit. Android n'accepte pas
l'appli du Play Store par-dessus cet essai : le désinstaller avant. La clé d'envoi est
faite à partir de `ANDROID_DEBUG_KEYSTORE_B64` (`.github/android/play-key.sh`).

À faire une fois, sur le PC : donner à GitHub la clé de signature, pour que l'APK s'installe
par-dessus l'appli existante. `base64 -w0 ~/.android/debug.keystore | xclip -selection clipboard`
copie la clé (sous WSL : `| clip.exe`), sans rien perdre à la sélection ; la coller
dans **Settings > Secrets and variables > Actions > New repository secret**, sous le nom
`ANDROID_DEBUG_KEYSTORE_B64`. Ne la mettre nulle part ailleurs.

### Sur un PC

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

Sans câble, par le « Débogage sans fil » d'Android : `task wifi:pair -- adresse:port` une
seule fois, puis `task wifi -- adresse:port` et `task i`.

Il faut Android 7 ou plus récent, sur un téléphone 64 bits.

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
- `solfege/platform/media.py` lit l'audio MuseScore sans passer par l'API audio de Kivy, qui
  ne permet ni positionnement ni changement de vitesse : `MediaPlayer` et `PlaybackParams`
  sur Android, SDL et `core/stretch.py` sur ordinateur (module `audioop`, donc Python ≤ 3.12).
  En secours, SDL_mixer (déjà chargé par Kivy, retrouvé dans `/proc/self/maps`) joue à
  vitesse fixe ; SDL_mixer ≥ 2.6 requis (2.6.3 dans python-for-android).
- Buildozer veut toujours la dernière version des build-tools Android ; si c'est une
  préversion introuvable, installer la version stable à la main :
  `sdkmanager --sdk_root=~/.buildozer/android/platform/android-sdk "build-tools;35.0.0"`.

## Licence des ressources

Police Bravura © Steinberg Media Technologies GmbH, SIL Open Font License 1.1
(`assets/fonts/OFL.txt`). Réponses de Claude en Source Serif 4 © The Source Serif 4 Project
Authors, même licence (`assets/fonts/SourceSerif4-OFL.txt`), réduite aux caractères latins. Sons
de piano faits avec la banque MuseScore_General © S. Christian Collins, licence MIT.

Catalogue de morceaux (`assets/catalogue/`) : 163 pièces du projet
[Mutopia](https://www.mutopiaproject.org/), dont les fichiers sont dans le domaine public (CC0),
converties en MusicXML par `tools/ly2xml.py` ; `catalogue.json` donne pour chacune la page
d'origine, l'édition et la personne qui l'a recopiée. Les 30 autres, des airs connus et des chants de
Noël, sont arrangés pour l'appli (`tools/catalogue/*.ly`). La liste des morceaux est dans
`tools/build_catalogue.py` et `tools/catalogue/repertoire.txt`.

Lecture des photos : [homr](https://github.com/liebharc/homr), licence AGPL-3.0 avec une permission
pour les applis (`solfege/vendor/homr/LICENSE.txt` et `LICENSE_EXCEPTION.txt`). Ses modèles,
téléchargés au premier scan, sont sous licence CC BY-SA 4.0.
