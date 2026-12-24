#!/usr/bin/env python3
"""Suivi de développement : un fichier Markdown par ticket dans tickets/, idées dans tickets/IDEES.md.

Python standard uniquement. Un verrou évite que deux sessions prennent le même
ticket ou créent le même numéro en même temps.

Le titre et la ligne de statut sous l'en-tête sont régénérés à chaque écriture. Le journal
est du plus récent au plus ancien, avec un titre « ### date · événement » par entrée.
"""
import argparse
import fcntl
import os
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

DIR = Path(os.environ.get("TICKETS_DIR") or Path(__file__).resolve().parent.parent / "tickets")
STATUSES = {"en-cours": "EN COURS", "a-faire": "À FAIRE", "fait": "FAIT", "abandonne": "ABANDONNÉ"}
TYPES = {"bug": "bug", "evolution": "évolution", "technique": "technique"}
FIELDS = ("titre", "type", "statut", "session", "fichiers", "maj")
IDEAS_HEAD = "# Boîte à idées\n\nUne ligne par idée, en vrac. `task ticket -- promote N` en fait un ticket.\n\n"


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def one_line(text):
    return " ".join(text.split())


def clean(text):
    """Garde paragraphes et listes, sans espaces en fin de ligne ni lignes vides répétées."""
    return re.sub(r"\n{3,}", "\n\n", "\n".join(line.rstrip() for line in text.strip().splitlines()))


def ticket_path(number):
    found = list(DIR.glob(f"{number:03d}-*.md"))
    if len(found) != 1:
        sys.exit(f"Ticket {number} introuvable." if not found else f"Numéro {number} en double : {found}")
    return found[0]


def read(path):
    match = re.match(r"---\n(.*?)\n---\n(.*)", path.read_text(encoding="utf-8"), re.S)
    if not match:
        sys.exit(f"En-tête illisible : {path}")
    meta = dict.fromkeys(FIELDS, "")
    for line in match[1].splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    if meta["statut"] not in STATUSES:
        sys.exit(f"Statut inconnu « {meta['statut']} » dans {path} (attendu : {', '.join(STATUSES)})")
    return meta, re.sub(r"\A\s*# \d{3} · .*\n(\s*\*\*.*\*\* · .*\n)?", "", match[2])


def render(path, meta, body):
    head = "\n".join(f"{k}: {v}".rstrip() for k, v in meta.items())
    status = f"**{STATUSES[meta['statut']].capitalize()}** · {TYPES.get(meta['type'], meta['type'])} · mis à jour le {meta['maj']}"
    return f"---\n{head}\n---\n\n# {path.name[:3]} · {meta['titre']}\n\n{status}\n\n{body.strip()}\n"


def write(path, meta, body):
    meta["maj"] = now()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(render(path, meta, body), encoding="utf-8")
    tmp.replace(path)


def tickets():
    return [(int(p.name[:3]), *read(p)) for p in sorted(DIR.glob("[0-9][0-9][0-9]-*.md"))]


def create(title, kind, description=""):
    title = one_line(title)
    number = max((int(p.name[:3]) for p in DIR.glob("[0-9][0-9][0-9]-*.md")), default=0) + 1
    ascii_title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_title)[:50].strip("-") or "ticket"
    path = DIR / f"{number:03d}-{slug}.md"
    meta = dict(zip(FIELDS, (title, kind, "a-faire", "", "", "")))
    write(path, meta, f"\n## Description\n\n{clean(description) or title}\n\n## Journal\n")
    print(f"Ticket {number} créé : {path}")


def log(body, event, text=""):
    """Ajoute une entrée en tête du journal."""
    entry = f"### {now()} · {event}\n\n{clean(text)}".rstrip()
    before, _, journal = re.sub(r"^## Journal[ \t]*$", "\0", body, count=1, flags=re.M).partition("\0")
    return f"{before.rstrip()}\n\n## Journal\n\n{entry}\n\n{journal.strip()}\n"


def ideas():
    path = DIR / "IDEES.md"
    text = path.read_text(encoding="utf-8") if path.exists() else IDEAS_HEAD
    lines = text.splitlines()
    return path, lines, [i for i, line in enumerate(lines) if line.startswith("- ")]


def cmd_list(args):
    rows = tickets()
    for status, name in STATUSES.items():
        group = [r for r in rows if r[1]["statut"] == status]
        if not group or (status in ("fait", "abandonne") and not args.all):
            continue
        print(f"\n{name}")
        for number, meta, _ in group:
            print(f"  {number:03d} [{meta['type']}] {meta['titre']}")
            if status == "en-cours":
                print(f"      session {meta['session'] or '?'}, maj {meta['maj']}, "
                      f"fichiers : {meta['fichiers'] or 'non précisés'}")
    print(f"\n{len(ideas()[2])} idée(s) dans la boîte (commande : ideas)")


def cmd_show(args):
    print(ticket_path(args.number).read_text(encoding="utf-8"))


def cmd_new(args):
    create(args.title, args.type, args.description)


def cmd_take(args):
    path = ticket_path(args.number)
    meta, body = read(path)
    if meta["statut"] != "a-faire" and not args.force:
        sys.exit(f"Refusé : ticket {args.number} « {meta['statut']} » (session {meta['session'] or '-'}). "
                 "--force pour le reprendre, avec l'accord de l'utilisateur.")
    files = args.files or meta["fichiers"].split()
    for number, other, _ in tickets():
        common = set(files) & set(other["fichiers"].split())
        if number != args.number and other["statut"] == "en-cours" and common:
            print(f"ATTENTION : le ticket {number} en cours touche aussi {', '.join(sorted(common))}")
    session = one_line(args.session or os.environ.get("CLAUDE_CODE_SESSION_ID") or "manuel")
    meta.update(statut="en-cours", session=session, fichiers=" ".join(files))
    write(path, meta, log(body, f"Pris (session {session[:8]})"))
    print(f"Ticket {args.number} en cours : {path}")


def cmd_note(args):
    path = ticket_path(args.number)
    meta, body = read(path)
    write(path, meta, log(body, "Note", args.text))
    print(f"Note ajoutée au ticket {args.number}")


CLOSED = {"fait": "Fait", "a-faire": "Rendu, à continuer", "abandonne": "Abandonné"}


def close(status):
    def run(args):
        path = ticket_path(args.number)
        meta, body = read(path)
        meta["statut"] = status
        if status == "a-faire":
            meta["session"] = ""
        write(path, meta, log(body, CLOSED[status], args.text))
        print(f"Ticket {args.number} : {status}")
    return run


def cmd_idea(args):
    path, lines, _ = ideas()
    lines.append(f"- {one_line(args.text)} ({now()[:10]})")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Idée notée.")


def cmd_ideas(_args):
    _, lines, found = ideas()
    for n, index in enumerate(found, 1):
        print(f"{n}. {lines[index][2:]}")
    if not found:
        print("Aucune idée.")


def cmd_promote(args):
    path, lines, found = ideas()
    if not 1 <= args.number <= len(found):
        sys.exit(f"Idée {args.number} introuvable.")
    text = lines.pop(found[args.number - 1])[2:]
    title = re.sub(r" \(\d{4}-\d\d-\d\d\)$", "", text)
    create(args.title or title, args.type, text)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(prog="ticket", description="Tickets et idées de développement")
    sub = parser.add_subparsers(dest="command")

    def add(name, func, help_text, *names):
        p = sub.add_parser(name, help=help_text)
        for arg in names:
            p.add_argument(arg, **({"type": int} if arg == "number" else {}))
        p.set_defaults(func=func)
        return p

    add("list", cmd_list, "tableau des tickets").add_argument("--all", action="store_true",
                                                              help="avec les tickets fermés")
    add("show", cmd_show, "affiche un ticket", "number")
    p = add("new", cmd_new, "crée un ticket", "title")
    p.add_argument("-t", "--type", choices=TYPES, default="evolution")
    p.add_argument("-d", "--description", default="")
    p = add("take", cmd_take, "prend un ticket", "number")
    p.add_argument("-f", "--files", nargs="+", default=[], help="fichiers que la session va modifier")
    p.add_argument("-s", "--session", help="nom de la session")
    p.add_argument("--force", action="store_true")
    add("note", cmd_note, "ajoute une ligne au journal", "number", "text")
    add("done", close("fait"), "clôt un ticket avec un résumé", "number", "text")
    add("release", close("a-faire"), "rend un ticket non terminé, avec où on en est", "number", "text")
    add("drop", close("abandonne"), "abandonne un ticket, avec la raison", "number", "text")
    add("idea", cmd_idea, "note une idée", "text")
    add("ideas", cmd_ideas, "liste les idées")
    p = add("promote", cmd_promote, "transforme une idée en ticket", "number")
    p.add_argument("-t", "--type", choices=TYPES, default="evolution")
    p.add_argument("--title")

    args = parser.parse_args(sys.argv[1:] or ["list"])
    DIR.mkdir(exist_ok=True)
    with open(DIR / ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        args.func(args)


if __name__ == "__main__":
    main()
