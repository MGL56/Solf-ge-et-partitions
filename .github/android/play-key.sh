#!/usr/bin/env bash
# Écrit dans $2 la clé d'envoi vers Google Play, faite à partir de debug.keystore ($1).
# Google refuse le certificat « Android Debug » : même clé, avec un certificat à notre nom.
# Il doit être identique à chaque compilation, d'où le numéro et les dates fixes.
# Google signe ensuite l'appli avec sa propre clé ; celle-ci se remplace dans la Play Console.
set -euo pipefail
umask 077
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT

keytool -importkeystore -noprompt -srckeystore "$1" -srcstorepass android \
    -srcalias androiddebugkey -srckeypass android \
    -destkeystore "$dir/src.p12" -deststoretype PKCS12 -deststorepass android 2> /dev/null
openssl pkcs12 -in "$dir/src.p12" -passin pass:android -nodes -nocerts -out "$dir/key.pem"

cat > "$dir/ca.cnf" <<EOF
[ca]
default_ca = play
[play]
database = $dir/index
serial = $dir/serial
new_certs_dir = $dir
default_md = sha256
policy = policy
[policy]
commonName = supplied
[req]
distinguished_name = dn
[dn]
EOF
: > "$dir/index"
echo 01 > "$dir/serial"
openssl req -new -config "$dir/ca.cnf" -key "$dir/key.pem" -subj "/CN=Pianauta" -out "$dir/req.pem"
openssl ca -batch -notext -selfsign -config "$dir/ca.cnf" -keyfile "$dir/key.pem" -in "$dir/req.pem" \
    -startdate 20260101000000Z -enddate 20610101000000Z -out "$dir/cert.pem" 2> /dev/null
openssl pkcs12 -export -inkey "$dir/key.pem" -in "$dir/cert.pem" -name pianauta \
    -passout pass:android -out "$2"
echo "Clé d'envoi. $(openssl x509 -in "$dir/cert.pem" -noout -fingerprint -sha256)"
