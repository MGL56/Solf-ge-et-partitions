#!/bin/bash
# Installe ou met à jour le serveur sur un Mac (Docker Desktop ouvert) :
#   bash omr_server/mac.sh
# Le jeton du serveur qui tourne déjà est repris : rien à changer dans l'appli.
set -euo pipefail
cd "$(dirname "$0")/.."
NAME=pianauta-serveur
PORT=8000

docker info >/dev/null 2>&1 || { echo "Ouvrez Docker Desktop, attendez qu'il soit prêt, puis relancez."; exit 1; }

token_of() {
    docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' "$1" | sed -n 's/^OMR_TOKEN=//p'
}

old=$(docker ps -q --filter "publish=$PORT" | head -1)
[ -n "$old" ] || old=$(docker ps -aq --filter "name=^$NAME\$" | head -1)
token=${OMR_TOKEN:-}
if [ -z "$token" ] && [ -n "$old" ]; then token=$(token_of "$old"); fi
if [ -z "$token" ] && [ -f omr_server/.env ]; then token=$(sed -n 's/^OMR_TOKEN=//p' omr_server/.env); fi
new=
if [ -z "$token" ]; then token=$(openssl rand -hex 16); new=1; fi

echo "Construction du serveur (quelques minutes la première fois)…"
docker build -f omr_server/Dockerfile -t omr-server .

# L'ancien serveur ne s'arrête qu'une fois le nouveau construit. S'il porte un autre nom, il est
# seulement arrêté : « docker start » le relance.
if docker ps -q --filter "publish=$PORT" | grep -q .; then
    docker stop $(docker ps -q --filter "publish=$PORT") >/dev/null
fi
docker rm -f "$NAME" >/dev/null 2>&1 || true
OMR_TOKEN=$token docker run -d --name "$NAME" --restart unless-stopped -p "$PORT:8000" \
    -e OMR_TOKEN -v pianauta-serveur:/data omr-server >/dev/null

for _ in $(seq 30); do
    if curl -fs "http://127.0.0.1:$PORT/health" >/dev/null; then
        echo "C'est prêt : le serveur lit les partitions avec homr."
        if [ -n "$new" ]; then
            echo "Jeton à recopier dans l'appli : $token"
            echo "Adresse : http://ADRESSE-DU-MAC:$PORT"
        fi
        exit 0
    fi
    sleep 1
done
echo "Le serveur ne répond pas. Son journal :"
docker logs --tail 20 "$NAME"
exit 1
