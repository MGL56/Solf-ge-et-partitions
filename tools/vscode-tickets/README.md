# Tickets (extension VS Code)

Panneau « Tickets » dans la barre d'activité, en lecture seule : tickets de `tickets/` par statut et boîte à idées.

- Pastille sur l'icône : nombre de tickets en cours.
- Survol : description, dernière ligne du journal et, pour un ticket en cours, session et fichiers touchés.
- Clic : aperçu du ticket ; crayon : fichier Markdown.
- Loupe (ou « Tickets : Rechercher un ticket » dans la palette) : recherche dans les titres et descriptions.
- Mise à jour automatique dès qu'une session modifie un ticket.

Les modifications passent toujours par `tools/ticket.py`.

Installer ou mettre à jour : `task tickets:vscode`, puis « Developer: Reload Window ».
Tests : `npm test` dans ce dossier.
