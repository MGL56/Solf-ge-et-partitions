# Serveur de conversion PDF / photos → partition

L'application envoie un PDF de partition, ou des photos (une par page), à ce
serveur. Les photos sont d'abord préparées (`photo.py`, OpenCV) : éclairage
aplani, inclinaison corrigée, portées redressées (lignes horizontales, barres
de mesure verticales), puis assemblées en PDF. Un PDF aux grandes portées est réduit
(interligne de 20 px), ce qui accélère nettement la reconnaissance. Le serveur reconnaît ensuite la partition avec
[Audiveris](https://github.com/Audiveris/audiveris) (reconnaissance optique de
musique), puis MuseScore 3 en tire un fichier MuseScore (`.mscz`), l'audio de la
partition (`.ogg`, banque de sons MuseScore_General HQ) et l'instant de début de
chaque mesure (`.mpos`, pour que le curseur suive l'audio). L'application
récupère la partition en MusicXML (`.mxl`) pour l'afficher et la jouer.

Un MusicXML peut aussi être envoyé : seule l'étape MuseScore a lieu. L'appli
s'en sert pour obtenir le son MuseScore d'une partition importée en MusicXML.

```
Téléphone ──HTTPS──▶ Caddy (certificat Let's Encrypt) ──▶ omr (FastAPI)
                                                            ├─ photo.py       : photos → PDF redressé
                                                            ├─ Audiveris 5.11 : PDF → .mxl
                                                            └─ MuseScore 3    : .mxl → .mscz, .ogg, .mpos
```

## Prérequis

- Un VPS **x86_64** sous Linux avec Docker et le plugin Compose.
- **4 Go de RAM au minimum**. Audiveris reçoit 3 Go par défaut (`OMR_JAVA_XMX`).
- 2 vCPU conseillés. Comptez de 15 s à 1 min par page.
- Environ 3 Go de disque pour l'image.
- Un nom de domaine dont l'enregistrement DNS A (ou AAAA) pointe vers le VPS.
- Les ports 80 et 443 ouverts. Le port 80 sert à obtenir le certificat.

## Installation

```bash
# Sur le VPS, copier le dossier omr_server/ (scp, git…), puis :
cd omr_server
cp .env.example .env
openssl rand -base64 32          # copier le résultat dans OMR_TOKEN
nano .env                        # renseigner OMR_DOMAIN et OMR_TOKEN
docker compose up -d --build     # 1re fois : ~5 min (téléchargement d'Audiveris)
```

Vérification (remplacer le domaine et le jeton) :

```bash
curl https://omr.exemple.fr/health
curl -H "Authorization: Bearer <OMR_TOKEN>" https://omr.exemple.fr/v1/ping
```

## Configurer l'application

Dans l'application, écran **Partitions → engrenage** (en haut à droite) :

- **Adresse** : `https://omr.exemple.fr`
- **Jeton** : la valeur de `OMR_TOKEN`

Le bouton **Tester la connexion** vérifie l'adresse et le jeton. Ensuite, dans
**Partitions → Photographier** ou **PDF**, la conversion se lance et la partition
apparaît dans la liste une fois prête. La conversion continue sur le serveur
même si l'application est fermée : son suivi reprend à la réouverture.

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
- Pour changer de version d'Audiveris, modifiez `AUDIVERIS_VERSION` dans le
  `Dockerfile`. Le paquet `ubuntu24.04-x86_64.deb` de la version doit exister sur
  la page des releases.

## Variables (`.env`)

| Variable | Défaut | Rôle |
|---|---|---|
| `OMR_DOMAIN` | — | Domaine du certificat HTTPS |
| `OMR_TOKEN` | — | Jeton partagé avec l'application, 24 caractères minimum |
| `OMR_JAVA_XMX` | `3g` | Mémoire Java d'Audiveris (prise en compte à la construction de l'image) |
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
| `GET` | `/v1/jobs/{id}` | `status` : `queued` (avec `position`), `running` (avec `step` : `prepare`, `recognize` ou `render`, et `page`/`pages` pendant la reconnaissance), `done` (avec `movements`) ou `failed` (avec `error`) |
| `GET` | `/v1/jobs/{id}/files/{n}.{mxl,musicxml,mscz,ogg,mpos}` | Fichiers du mouvement `n` |
| `DELETE` | `/v1/jobs/{id}` | Supprime la conversion |

Quand Audiveris détecte plusieurs mouvements, chacun devient une partition
distincte dans l'application.

## Limites de la reconnaissance

- Les partitions **imprimées** et nettes donnent de bons résultats. Les
  partitions manuscrites ou les scans de mauvaise qualité en donnent de mauvais.
- **Photos** : posez la page à plat, avec une lumière franche et sans ombre, et
  cadrez-la entière. Sur une photo test d'une page de méthode (prise un peu de
  biais), 28 mesures sur 28 et environ 97 % des notes ont été reconnues, en
  50 s environ (préparation 4 s, Audiveris 30 s, MuseScore 15 s) ; sans
  préparation, Audiveris ne reconnaissait rien. Une page très courbée (près de la
  reliure d'un livre épais) reste difficile.
- Des erreurs restent possibles : note oubliée, rythme faux, voix mélangées.
  Corrigez le `.mscz` dans MuseScore si besoin, puis réimportez-le en MusicXML.
- La lecture dans l'application ignore les agréments (petites notes), les
  D.C./D.S./coda et les signes d'octave (8va).

## Tests

```bash
docker build -t omr-server .
docker run --rm --user root -v "$PWD":/srv/src -w /srv/src omr-server \
    sh -c "/srv/venv/bin/pip install -q pytest httpx && /srv/venv/bin/python -m pytest -q tests"
```

## Licences

Audiveris est sous licence AGPL-3.0 et MuseScore sous GPL. Les utiliser sur
votre propre serveur, pour vous, ne pose pas de problème. Si vous ouvrez ce
service à d'autres personnes, l'AGPL vous oblige à leur donner accès au code
source d'Audiveris, y compris à vos éventuelles modifications.
