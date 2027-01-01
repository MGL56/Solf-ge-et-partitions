#!/usr/bin/env python3
"""Lit les remarques envoyées depuis l'appli (dépôt privé MGL56/Pianauta-remarques), avec ``gh``.

    python3 tools/remarques.py             # affiche les envois ouverts, enregistre les captures
    python3 tools/remarques.py --out DIR   # dossier des captures (/tmp/remarques par défaut)
    python3 tools/remarques.py --close 3   # une fois les tickets créés : ferme l'envoi n° 3
"""
import argparse
import base64
import json
import os
import re
import subprocess

API = "repos/MGL56/Pianauta-remarques/issues"
HEAD = re.compile(r"capture (\d+) (\d+)/(\d+) (jpg|png)\s+```\s+([A-Za-z0-9+/=\s]+)```")


def gh(*args):
    return json.loads(subprocess.run(["gh", "api", *args], check=True, capture_output=True, text=True).stdout)


def pages(path):
    found, page = [], 1
    while True:
        part = gh(f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}")
        found += part
        if len(part) < 100:
            return found
        page += 1


def images(bodies):
    """``{numéro: (extension, contenu)}``, sans les captures incomplètes."""
    parts = {}
    for body in bodies:
        match = HEAD.match(body.replace("\r", ""))
        if match:
            number, part, total, extension, text = match.groups()
            parts.setdefault((int(number), int(total), extension), {})[int(part)] = "".join(text.split())
    return {number: (extension, base64.b64decode("".join(texts[i] for i in sorted(texts))))
            for (number, total, extension), texts in parts.items() if len(texts) == total}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default="/tmp/remarques")
    parser.add_argument("--close", type=int, metavar="N")
    args = parser.parse_args()
    if args.close:
        gh("-X", "PATCH", f"{API}/{args.close}", "-f", "state=closed")
        print(f"Envoi {args.close} fermé.")
        return
    found = pages(f"{API}?state=open&direction=asc")
    for issue in found:
        print(f"=== Envoi {issue['number']} · {issue['title']} · {issue['created_at']}\n{issue['body']}")
        folder = os.path.join(args.out, str(issue["number"]))
        os.makedirs(folder, exist_ok=True)
        shots = images(c["body"] for c in pages(f"{API}/{issue['number']}/comments"))
        for number, (extension, data) in sorted(shots.items()):
            path = os.path.join(folder, f"{number}.{extension}")
            with open(path, "wb") as f:
                f.write(data)
            print("capture :", path)
        print()
    if not found:
        print("Aucune remarque en attente.")


if __name__ == "__main__":
    main()
