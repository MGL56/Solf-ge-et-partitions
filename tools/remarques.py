#!/usr/bin/env python3
"""Lit les messages envoyés depuis l'appli (dépôt privé MGL56/Pianauta-remarques) et y répond, avec ``gh``.

    python3 tools/remarques.py             # affiche les discussions à prendre, enregistre les captures
    python3 tools/remarques.py --show 3    # affiche la discussion n° 3, même déjà prise
    python3 tools/remarques.py --take 3    # avant de traiter la n° 3 : les autres sessions la laissent
    python3 tools/remarques.py --reply 3 "texte" [--working] [--link URL]
                                           # répond dans l'appli ; --working : le travail continue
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

from solfege.core.talks import ANSWERED, SENDING, TAKEN, TRIAL, images, read_message, title  # noqa: E402

REPO = "repos/MGL56/Pianauta-remarques"
API = f"{REPO}/issues"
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


def conversation(issue, comments):
    """Messages dans l'ordre, avec le texte complet (écrans et versions compris)."""
    found = [(read_message(issue["body"], issue["created_at"], first=True), issue["body"])]
    for comment in comments:
        message = read_message(comment["body"], comment["created_at"])
        if message:
            found.append((message, comment["body"]))
    return found


def show(issue, out):
    number = issue["number"]
    print(f"=== Discussion {number} · {title(issue)} · {issue['user']['login']}")
    folder = os.path.join(out, str(number))
    os.makedirs(folder, exist_ok=True)
    comments = pages(f"{API}/{number}/comments")
    shots = images(c["body"] for c in comments)
    for message, body in conversation(issue, comments):
        who = "Claude" if message["claude"] else "Maxime"
        print(f"\n--- {who} · {message['time']}" + (f" · fil {message['link']}" if message["link"] else ""))
        print(body.strip())
        numbers = message["captures"]
        for n in sorted(n for n in shots if n < 1_000_000) if numbers is None else numbers:
            if n not in shots:
                print(f"capture {n} : incomplète")
                continue
            extension, data = shots[n]
            path = os.path.join(folder, f"{n}.{extension}")
            with open(path, "wb") as f:
                f.write(data)
            print("capture :", path)
    print()


def set_label(number, name):
    gh("-X", "PUT", f"{API}/{number}/labels", "-f", f"labels[]={name}")


def set_title(number, text):
    text = " ".join(text.split())
    if not 0 < len(text) <= TITLE:
        sys.exit(f"Titre de {len(text)} caractères : il en faut entre 1 et {TITLE}.")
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


def reply(number, text, working, link):
    issue = gh(f"{API}/{number}")
    late = unanswered(conversation(issue, pages(f"{API}/{number}/comments")))
    gh("-X", "POST", f"{API}/{number}/comments", "-f", f"body=<!-- claude{' ' + link if link else ''} -->\n{text}")
    set_label(number, TAKEN if working else ANSWERED)
    print(f"Réponse envoyée dans la discussion {number}.")
    if not issue["milestone"]:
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
    parser.add_argument("--title", nargs=2, metavar=("N", "TITRE"))
    parser.add_argument("--working", action="store_true")
    parser.add_argument("--link", default="")
    args = parser.parse_args()
    if args.title:  # avant la réponse : renommer ensuite la ferait passer pour non lue
        set_title(int(args.title[0]), args.title[1])
        if not args.reply:
            return
    if args.reply:
        reply(int(args.reply[0]), args.reply[1], args.working, args.link)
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
