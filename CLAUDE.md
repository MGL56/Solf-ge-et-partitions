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
- **Idée de l'utilisateur** (« idée : ... », « note que... ») : `idea "..."`, sans la développer.
  Ne pas transformer une idée en ticket (`promote N`) sans qu'il le demande.
- **« remarques »** (remarques envoyées depuis l'appli) : `python3 tools/remarques.py` les affiche et
  enregistre les captures, à regarder une par une. Un ticket par remarque, sauf si elle en rejoint un ;
  puis `--close N` et un résumé à l'utilisateur.
- **Problème découvert hors sujet** : créer un ticket plutôt que de le corriger au passage.
- Ne jamais annuler ni committer les modifications non committées d'une autre session.
