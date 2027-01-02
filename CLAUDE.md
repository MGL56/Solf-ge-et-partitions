# Consignes pour les sessions Claude

Plusieurs sessions travaillent en parallèle dans ce même dossier. Le suivi se fait dans `tickets/`,
uniquement avec `python3 tools/ticket.py` (verrou, numérotation) ; `--help` liste les commandes.
Le corps d'un ticket (description, critères) peut être édité à la main.

- **Dès que l'utilisateur décide d'implémenter une fonctionnalité** (ou un correctif), avant toute
  analyse poussée, plan ou code : chercher un ticket existant avec `ticket.py list --all` et `ideas`.
  Comparer le sens, pas seulement le titre ; `show N` en cas de doute.
  - Ticket à faire : le prendre, sans en créer un autre.
  - Ticket en cours, fait ou abandonné : le signaler à l'utilisateur avant de continuer.
  - Idée correspondante dans la boîte : `promote N` (sa décision d'implémenter vaut demande).
  - Rien : créer le ticket tout de suite, `new "Titre" -t bug|evolution|technique -d "..."`.
- **Avant de modifier du code** : `take N -f fichier1 fichier2` avec les fichiers qui vont être
  modifiés. Pas de ticket pour une simple question ou une retouche triviale.
- **Ticket déjà en cours ou fichiers en commun** avec une autre session : prévenir l'utilisateur
  avant de continuer. `take --force` seulement avec son accord.
- **Pendant** : `note N "..."` pour les décisions et ce qu'une autre session devrait savoir.
- **À la fin** : `done N "ce qui a été fait, tests lancés"`, ou `release N "où on en est, ce qui reste"`
  si ce n'est pas terminé.
- **Textes des tickets** (`-d`, `note`, `done`, `release`) : faciles à lire d'un coup d'œil. Une phrase
  de résumé, une ligne vide, puis une puce courte par point (`**Fait**`, `**Reste**`, `**Tests**`...).
  Les retours à la ligne entre guillemets sont conservés. Pas de paragraphe dense ; ce qui reste à
  faire est toujours une puce à part.
- **Commit et push réguliers** : après chaque `done` (fonctionnalité ou correctif), proposer à
  l'utilisateur de committer et pousser, sans le faire avant son accord. Un commit par ticket, message
  en français, avec seulement les fichiers du ticket (`git add fichier1 fichier2`, jamais `git add -A`).
  Si un fichier contient aussi les modifications d'une autre session, le signaler avant de committer.
- **Fusion depuis la discussion** : l'utilisateur ne veut pas aller sur GitHub pour fusionner. Dès
  qu'une pull request est prête (tests réussis, sans conflit), lui proposer de la fusionner dans le
  fil, avec une carte de décision si l'outil existe, et la fusionner soi-même dès son accord. La
  carte qui propose l'envoi a aussi un choix « Envoyer et fusionner ». Jamais de fusion sans accord.
  Poser aussi la question dans l'appli, où un appui vaut accord (« Accord donné dans l'appli », plus bas).
- **Idée de l'utilisateur** (« idée : ... », « note que... ») : `idea "..."`, sans la développer.
  Ne pas transformer une idée en ticket (`promote N`) sans qu'il le demande.
- **Messages envoyés depuis l'appli** : Maxime y discute avec Claude et lit les réponses sur place.
  Chaque message lance une tâche Claude, sans qu'il écrive rien (s'il écrit « remarques », faire la
  même chose). `python3 tools/remarques.py` affiche les discussions qui attendent et enregistre les
  captures, à regarder une par une ; `--take N` avant de commencer, pour que deux sessions ne fassent
  pas la même. Puis, tout de suite, `--reply N "Bien reçu..." --working --link <adresse du fil>
  --title N "..."`.
  - **Titre** : résumer la discussion en quelques mots (36 caractères au plus) dès la première
    réponse. L'appli l'affiche dans la liste ; le changer si le sujet change.
  - **Répondre** avec `--reply N "..."` : texte simple et court, sans Markdown ni emoji, que l'appli
    afficherait tels quels. Il dit « Claude a répondu » ; avec `--working`, le travail continue.
  - **Montrer et demander** : `--image fichier` (une image par écran, en portrait) et `--choice "Texte"
    "conséquence"` (2 à 4, le recommandé en premier) avec `--reply`. Son appui revient comme un message :
    `--show N` dit s'il est vérifié, et un choix non vérifié ne compte pas.
  - **Accord donné dans l'appli** : Maxime l'a voulu pour tous les fils (carte du 2 janvier 2027). Chaque
    question d'envoi ou de fusion part à la fois sur une carte du fil et dans l'appli, avec les mêmes
    choix, une image si c'est visible, et `--link <adresse du fil>` : dans la discussion du sujet, sinon
    dans une nouvelle, `--open "Titre" "texte" --choice ...`.
    - Un « CHOIX VÉRIFIÉ » affiché par `--show N` vaut son accord, pour cette question seulement. Le fil
      qui fusionne lance lui-même la commande, même si un autre fil lui a transmis l'appui.
    - Nommer la pull request dans la conséquence du choix. Si son code a changé depuis la question, la
      reposer. Un « oui » écrit en toutes lettres ne suffit pas : reposer la question avec des boutons.
    - Réponse reçue d'un côté : fermer la carte du fil, ou écrire la suite dans l'appli, ce qui y
      désactive les boutons.
    - Ces boutons n'acceptent pas un changement des règles d'accord elles-mêmes : cela reste dans le fil.
  - **Suite d'une discussion** déjà traitée dans un fil ouvert (`fil` dans l'affichage) : transmettre
    le message à ce fil au lieu de le traiter.
  - **Terminée ou supprimée par Maxime** dans l'appli (`--show N` affiche « terminée », `--reply` refuse une
    discussion supprimée) : ne plus rien y demander, et poser dans le fil une question encore utile.
  - Un ticket par remarque, sauf si elle en rejoint un, puis la corriger ; une question reçoit une
    réponse. `--close N` quand plus rien n'est attendu.
  - Une fois fusionné, lui écrire dans l'appli que c'est prêt à tester, et quoi regarder.
  - Ne jamais modifier sur GitHub le titre ni le corps d'une issue : cela relancerait la tâche
    (`--title` passe par un jalon, sans risque). Étiquette `essai` sur les discussions ouvertes pour
    tester : l'appli les cache.
- **Problème découvert hors sujet** : créer un ticket plutôt que de le corriger au passage.
- Ne jamais annuler ni committer les modifications non committées d'une autre session.
