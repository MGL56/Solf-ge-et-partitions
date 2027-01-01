# Serveur de lecture des partitions

L'application lit les photos et les PDF sur le téléphone. Ce serveur, facultatif, le fait à sa place :
il reconnaît la partition avec [homr](https://github.com/liebharc/homr), le même lecteur que
l'appli, puis MuseScore 3 en tire un fichier MuseScore (`.mscz`), l'audio (`.ogg`, banque de sons
MuseScore_General HQ) et l'instant de début de chaque mesure (`.mpos`, pour que le curseur suive
l'audio). Toutes les pages envoyées forment une seule partition.

Un MusicXML peut aussi être envoyé : seule l'étape MuseScore a lieu. L'appli
s'en sert pour obtenir le son MuseScore d'une partition importée en MusicXML.

```
Téléphone ──▶ omr (FastAPI) ├─ read_pages.py : photos ou PDF → .mxl (homr)
                            └─ MuseScore 3   : .mxl → .mscz, .ogg, .mpos
```

## Sur un Mac, sans Docker

Il faut un Mac M1 ou plus récent, avec macOS 14 ou plus récent. Dans l'application Terminal :

```bash
export CLE=github_pat_…   # clé d'accès GitHub, la même que pour le mode test de l'appli
curl -fsSL -H "Authorization: Bearer $CLE" -H "Accept: application/vnd.github.raw" https://api.github.com/repos/MGL56/Solf-ge-et-partitions/contents/omr_server/mac.sh | bash
```

La commande affiche l'adresse et le jeton à saisir dans l'appli. La même met le serveur à jour, avec le
même jeton. Pour tout retirer, la terminer par `| bash -s -- retirer`.

- **Place** : environ 600 Mo, dans `~/.pianauta-serveur` (Python, paquets, lecteur de notes).
- **Mémoire** : environ 60 Mo au repos, moins de 1 Go pendant une lecture, rendus à la fin.
- Il se lance à l'ouverture de session. Le Mac doit être allumé, réveillé, et joignable par le
  téléphone : même Wi-Fi, ou réseau privé (Tailscale…).
- MuseScore n'est pas installé : l'appli fait le son sur le téléphone.
- La liaison n'est pas chiffrée par le serveur : ne l'ouvrez pas sur Internet.

## Sur un VPS, avec Docker, en HTTPS

- Linux avec Docker et le plugin Compose, x86_64 ou ARM, 2 Go de RAM au minimum pour le serveur.
- Environ 2 Go de disque pour l'image.
- Un nom de domaine dont l'enregistrement DNS A (ou AAAA) pointe vers le VPS.
- Les ports 80 et 443 ouverts. Le port 80 sert à obtenir le certificat (Caddy, Let's Encrypt).

### Installation

```bash
# Sur le VPS, copier le dépôt (git clone…), puis :
cd omr_server
cp .env.example .env
openssl rand -base64 32          # copier le résultat dans OMR_TOKEN
nano .env                        # renseigner OMR_DOMAIN et OMR_TOKEN
docker compose up -d --build     # 1re fois : quelques minutes
```

Vérification (remplacer le domaine et le jeton) :

```bash
curl https://omr.exemple.fr/health
curl -H "Authorization: Bearer <OMR_TOKEN>" https://omr.exemple.fr/v1/ping
```

## Configurer l'application

Écran **Morceaux > engrenage > Lecture des partitions > Mon Mac** :

- **Adresse** : `http://ADRESSE-DU-MAC:8000`, ou `https://omr.exemple.fr`
- **Jeton** : la valeur de `OMR_TOKEN`

Une fois enregistrés, ils ne sont plus demandés. Pour les changer, touchez **Modifier l'adresse**, qui
apparaît quand le test de connexion échoue.

La conversion continue sur le serveur même si l'application est fermée : son suivi reprend à la
réouverture.

## Exploitation

```bash
docker compose logs -f omr          # journal du service
docker compose pull caddy && docker compose up -d --build   # mise à jour
```

- Les conversions sont gardées sur le serveur pendant `OMR_KEEP_HOURS` (48 h),
  puis effacées. L'application supprime chaque conversion dès qu'elle l'a
  récupérée.
- Une seule conversion tourne à la fois ; les autres attendent dans la file.
  L'application affiche la position dans la file.
- La lecture se fait dans un processus à part, dont la mémoire est rendue à la fin.

## Variables (`.env`)

| Variable | Défaut | Rôle |
|---|---|---|
| `OMR_DOMAIN` | — | Domaine du certificat HTTPS |
| `OMR_TOKEN` | — | Jeton partagé avec l'application, 24 caractères minimum |
| `OMR_MAX_UPLOAD_MB` | `100` | Taille maximale d'un envoi (PDF ou ensemble des photos) |
| `OMR_KEEP_HOURS` | `48` | Durée de conservation des conversions |
| `OMR_TIMEOUT_S` | `1200` | Durée maximale d'une reconnaissance |
| `OMR_DEFAULT_TEMPO` | `90` | Tempo de l'audio quand la partition n'en indique pas et qu'aucun `tempo` n'est demandé |

## API

Toutes les routes `/v1` exigent l'en-tête `Authorization: Bearer <OMR_TOKEN>`.

| Méthode | Route | Réponse |
|---|---|---|
| `GET` | `/health` | `{"ok": true}` (sans jeton) |
| `GET` | `/v1/ping` | Vérifie le jeton |
| `POST` | `/v1/jobs` | Champ multipart `file` = un PDF, un MusicXML (`.mxl`/`.musicxml`), ou plusieurs champs `file` de photos JPEG/PNG (20 au plus, une par page, dans l'ordre), et `tempo` facultatif (20–300, noires par minute : l'audio et le `.mscz` sont rendus à ce tempo). Renvoie `202 {"id", "status": "queued"}` |
| `GET` | `/v1/jobs/{id}` | `status` : `queued` (avec `position`), `running` (avec `step` : `recognize` ou `render`, et `page`/`pages` pendant la reconnaissance), `done` (avec `movements`) ou `failed` (avec `error`) |
| `GET` | `/v1/jobs/{id}/files/{n}.{mxl,musicxml,mscz,ogg,mpos}` | Fichiers du mouvement `n` |
| `DELETE` | `/v1/jobs/{id}` | Supprime la conversion |

## Limites de la reconnaissance

- Les partitions **imprimées** et nettes donnent de bons résultats. Les
  partitions manuscrites ou les scans de mauvaise qualité en donnent de mauvais.
- **Photos** : posez la page à plat, avec une lumière franche et sans ombre, et
  cadrez-la entière. Deux pages de piano photographiées ont pris 50 s sur un ordinateur :
  30 s de lecture et 20 s pour MuseScore.
- Des erreurs restent possibles : note oubliée, rythme faux, voix mélangées.
  Corrigez le `.mscz` dans MuseScore si besoin, puis réimportez-le en MusicXML.
- La lecture dans l'application ignore les agréments (petites notes), les
  D.C./D.S./coda et les signes d'octave (8va).

## Tests

`task server:test` les lance dans l'image. Sans Docker, avec les paquets de `requirements.txt`,
`pytest` et `httpx` : `python -m pytest omr_server/tests`.

## Licences

homr est sous licence AGPL-3.0, ses modèles sous CC BY-SA 4.0, et MuseScore sous GPL. Les utiliser sur
votre propre serveur, pour vous, ne pose pas de problème. Si vous ouvrez ce service à d'autres
personnes, l'AGPL vous oblige à leur donner accès au code source de homr, y compris à vos
éventuelles modifications.
