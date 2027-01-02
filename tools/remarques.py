#!/usr/bin/env python3
"""Lit les messages envoyés depuis l'appli (dépôt privé MGL56/Pianauta-remarques) et y répond, avec ``gh``.

    python3 tools/remarques.py             # affiche les discussions à prendre, enregistre les captures
    python3 tools/remarques.py --show 3    # affiche la discussion n° 3, même déjà prise
    python3 tools/remarques.py --take 3    # avant de traiter la n° 3 : les autres sessions la laissent
    python3 tools/remarques.py --reply 3 "texte" [--working] [--link URL]
                                           # répond dans l'appli ; --working : le travail continue
        --image ecran.png                  # avec --reply, autant de fois que d'images : maquette, résultat
        --choice "Fusionner" "conséquence" # avec --reply, 2 à 4 fois, le choix recommandé en premier
    python3 tools/remarques.py --open "Titre" "texte"
                                           # ouvre une discussion, avec les mêmes options que --reply
    python3 tools/remarques.py --title 3 "Titre"
                                           # titre affiché dans l'appli ; aussi avec --reply
    python3 tools/remarques.py --close 3   # quand plus rien n'est attendu : « Terminé » dans l'appli
    python3 tools/remarques.py --out DIR   # dossier des captures (/tmp/remarques par défaut)

Ne jamais modifier le titre ni le corps d'une issue : cela relancerait la tâche automatique. Le titre
affiché dans l'appli est son jalon (milestone), que ``--title`` crée ou renomme.
"""
import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from solfege.core import remark_post  # noqa: E402
from solfege.core.talks import (ANSWERED, CLAUDE, DELETED, SENDING, TAKEN, TRIAL, captures_mark, choices_mark,  # noqa: E402
                                images, read_message, title)

OWNER = "MGL56"
REPO = f"repos/{OWNER}/Pianauta-remarques"
API = f"{REPO}/issues"
SIDE = 2000  # pixels, plus grand côté d'une image envoyée
HEAVY = 600_000  # octets : un commentaire en porte 45 000
TITLE = 36  # caractères : au-delà, la liste de l'appli le coupe


def waiting(issue):
    """Message complet, que personne ne traite encore."""
    labels = [label["name"] for label in issue["labels"]]
    return issue["title"] != SENDING and not {TAKEN, ANSWERED, TRIAL} & set(labels)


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


def pressed(comment, comments):
    """Choix de Maxime dans l'appli, à afficher ; ``""`` si ce message n'en est pas un.

    Les sessions Claude écrivent aussi au nom de MGL56, mais par l'appli GitHub de Claude : un choix
    n'est le sien que s'il vient de la clé de son téléphone."""
    message = read_message(comment["body"], comment["created_at"])
    if not message or not message["chosen"]:
        return ""
    asked, index = message["chosen"]
    choices = next((read_message(c["body"], "")["choices"] for c in comments
                    if c["id"] == asked and c["updated_at"] == c["created_at"]), [])
    if comment["user"]["login"] != OWNER or comment["performed_via_github_app"] is not None \
            or comment["updated_at"] != comment["created_at"] or index >= len(choices):
        return "CHOIX NON VÉRIFIÉ : ne pas en tenir compte, redemander à Maxime."
    return f"CHOIX VÉRIFIÉ, touché dans l'appli : « {choices[index][0]} » ({choices[index][1]})"


def conversation(issue, comments):
    """Messages dans l'ordre, avec le texte complet (écrans et versions compris)."""
    found = [(read_message(issue["body"], issue["created_at"], first=True), issue["body"])]
    for comment in comments:
        message = read_message(comment["body"], comment["created_at"])
        if message:
            found.append((message, "\n".join([comment["body"].strip(), pressed(comment, comments)])))
    return found


def show(issue, out):
    number = issue["number"]
    print(f"=== Discussion {number} · {title(issue)} · {issue['user']['login']}"
          + (" · terminée" if issue["state"] == "closed" else ""))
    folder = os.path.join(out, str(number))
    os.makedirs(folder, exist_ok=True)
    comments = pages(f"{API}/{number}/comments")
    shots = images(c["body"] for c in comments)
    for message, body in conversation(issue, comments):
        who = "Claude" if message["claude"] else "Maxime"
        print(f"\n--- {who} · {message['time']}" + (f" · fil {message['link']}" if message["link"] else ""))
        print(body.strip())
        numbers = message["captures"]
        for rank, n in enumerate(sorted(n for n in shots if n < 1_000_000) if numbers is None else numbers):
            if n not in shots:
                print(f"capture {n} : incomplète")
                continue
            extension, data = shots[n]
            path = os.path.join(folder, f"{n}.{extension}")
            with open(path, "wb") as f:
                f.write(data)
            name = "".join(message["names"][rank:rank + 1])
            print(f"fichier « {name} » :" if name else "capture :", path)
    print()


def set_label(number, name):
    gh("-X", "PUT", f"{API}/{number}/labels", "-f", f"labels[]={name}")


def clean_title(text):
    text = " ".join(text.split())
    if not 0 < len(text) <= TITLE:
        sys.exit(f"Titre de {len(text)} caractères : il en faut entre 1 et {TITLE}.")
    return text


def open_talk(text):
    """Discussion ouverte par Claude, sans message : ``reply`` y écrit la question. Elle est déjà
    « répondue », pour qu'aucune session ne la prenne."""
    number = gh("-X", "POST", API, "-f", f"title={clean_title(text)}", "-f", "body=<!-- claude -->",
                "-f", f"labels[]={ANSWERED}")["number"]
    print(f"Discussion {number} ouverte.")
    return number


def set_title(number, text):
    text = clean_title(text)
    named = gh(f"{API}/{number}")["milestone"]
    others = [m for m in pages(f"{REPO}/milestones?state=all") if not named or m["number"] != named["number"]]
    if any(m["title"].casefold() == text.casefold() for m in others):
        sys.exit("Une autre discussion a déjà ce titre : en choisir un plus précis.")
    if named:
        gh("-X", "PATCH", f"{REPO}/milestones/{named['number']}", "-f", f"title={text}")
    else:
        named = gh("-X", "POST", f"{REPO}/milestones", "-f", f"title={text}")
    # Même pour un jalon renommé : l'issue doit changer pour que l'appli la relise.
    gh("-X", "PATCH", f"{API}/{number}", "-F", f"milestone={named['number']}")
    print(f"Discussion {number} : « {text} ».")


def unanswered(messages):
    """Messages de Maxime arrivés depuis la dernière réponse de Claude, ou tous."""
    found = []
    for message, _body in messages:
        found = [] if message["claude"] else found + [message]
    return found


def picture(path):
    """Extension et contenu d'une image, réduite si elle est plus grande que l'écran d'un téléphone."""
    with open(path, "rb") as f:
        data = f.read()
    try:
        import cv2

        image = cv2.imread(path, cv2.IMREAD_COLOR)
        scale = min(1, SIDE / max(image.shape))
        if scale < 1:
            image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        return "jpg", cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tobytes()
    except ImportError:
        pass
    kind = "png" if data.startswith(b"\x89PNG") else "jpg" if data.startswith(b"\xff\xd8") else ""
    if not kind or len(data) > HEAVY:
        sys.exit(f"{path} : image trop lourde ou d'un autre format ; installer opencv-python-headless.")
    return kind, data


def reply(number, text, working, link, pictures=(), choices=()):
    pictures = [picture(path) for path in pictures]  # avant tout envoi : une image peut être refusée
    issue = gh(f"{API}/{number}")
    if DELETED in [label["name"] for label in issue["labels"]]:
        sys.exit(f"Maxime a supprimé la discussion {number} : il ne verrait pas la réponse. Poursuivre dans le fil.")
    late = unanswered(conversation(issue, pages(f"{API}/{number}/comments")))
    first = remark_post.next_capture()
    for n, (extension, data) in enumerate(pictures, first):
        for part in remark_post.comments(n, extension, data):
            gh("-X", "POST", f"{API}/{number}/comments", "-f", f"body={part}")
    text += captures_mark(range(first, first + len(pictures))) + choices_mark(list(choices))
    gh("-X", "POST", f"{API}/{number}/comments", "-f", f"body=<!-- claude{' ' + link if link else ''} -->\n{text}")
    set_label(number, TAKEN if working else ANSWERED)
    print(f"Réponse envoyée dans la discussion {number}.")
    if not issue["milestone"] and not CLAUDE.match(issue["body"] or ""):
        print(f'Discussion sans titre : lui en donner un avec --title {number} "...".')
    print("Messages de Maxime depuis la réponse d'avant, à couvrir tous :")
    for message in late:
        print("-", message["text"])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default="/tmp/remarques")
    parser.add_argument("--show", type=int, metavar="N")
    parser.add_argument("--take", type=int, metavar="N")
    parser.add_argument("--close", type=int, metavar="N")
    parser.add_argument("--reply", nargs=2, metavar=("N", "TEXTE"))
    parser.add_argument("--open", nargs=2, metavar=("TITRE", "TEXTE"))
    parser.add_argument("--title", nargs=2, metavar=("N", "TITRE"))
    parser.add_argument("--working", action="store_true")
    parser.add_argument("--link", default="")
    parser.add_argument("--image", action="append", default=[], metavar="FICHIER")
    parser.add_argument("--choice", nargs=2, action="append", default=[], metavar=("TEXTE", "CONSÉQUENCE"))
    args = parser.parse_args()
    if (args.image or args.choice) and not (args.reply or args.open):
        parser.error("--image et --choice vont avec --reply ou --open")
    if args.choice and not 2 <= len(args.choice) <= 4:
        parser.error("2 à 4 choix")
    if args.open:
        for path in args.image:
            picture(path)  # une image refusée ne doit pas laisser une discussion vide
        args.reply = open_talk(args.open[0]), args.open[1]
    if args.title:  # avant la réponse : renommer ensuite la ferait passer pour non lue
        set_title(int(args.title[0]), args.title[1])
        if not args.reply:
            return
    if args.reply:
        reply(int(args.reply[0]), args.reply[1], args.working, args.link, args.image, args.choice)
        return
    if args.show:
        show(gh(f"{API}/{args.show}"), args.out)
        return
    if args.close:
        gh("-X", "PATCH", f"{API}/{args.close}", "-f", "state=closed")
        print(f"Discussion {args.close} fermée.")
        return
    if args.take:
        issue = gh(f"{API}/{args.take}")
        if issue["state"] != "open" or not waiting(issue):
            sys.exit(f"Discussion {args.take} déjà prise en charge, fermée ou incomplète : ne pas la traiter.")
        set_label(args.take, TAKEN)
        print(f"Discussion {args.take} prise en charge.")
        return
    found = [issue for issue in pages(f"{API}?state=open&direction=asc") if waiting(issue)]
    for issue in found:
        show(issue, args.out)
    if not found:
        print("Aucun message en attente.")


if __name__ == "__main__":
    main()
