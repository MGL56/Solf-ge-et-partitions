"""Prépare le contenu du dépôt public de Pianauta : le site et le code de homr.

    python3 tools/publish_site.py ../pianauta            # met à jour le clone du dépôt public
    python3 tools/publish_site.py ../pianauta --check    # dit seulement ce qui changerait

Tout se modifie ici, jamais dans le dépôt public : ses fichiers sont remplacés à chaque fois.
Seuls ``docs/`` et ``solfege/vendor/homr/`` en sortent. Rien n'est committé ni envoyé.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ("index.html", "presentation", "demo", "confidentialite")  # dans docs/
HOMR = "solfege/vendor/homr"
README = "tools/site_public/README.md"
CODE_REPO = b"Solf-ge-et-partitions"  # le site ne doit pas renvoyer vers le dépôt du code


def content(root: Path = ROOT) -> dict[str, bytes]:
    """Fichiers du dépôt public, par chemin."""
    sources = {"README.md": root / README, ".nojekyll": None}
    for base, names, target in ((root / "docs", SITE, ""), (root / HOMR, None, "homr/")):
        for path in sorted(base.rglob("*")):
            rel = path.relative_to(base)
            if path.is_file() and "__pycache__" not in rel.parts and (not names or rel.parts[0] in names):
                sources[target + rel.as_posix()] = path
    return {name: path.read_bytes() if path else b"" for name, path in sources.items()}


def problems(files: dict[str, bytes]) -> list[str]:
    found = [f"{n} : absent" for n in ("index.html", "confidentialite/index.html", "homr/LICENSE.txt",
                                       "homr/LICENSE_EXCEPTION.txt") if n not in files]
    return found + [f"{n} : lien vers le dépôt du code" for n, data in files.items() if CODE_REPO in data]


def existing(target: Path) -> dict[str, bytes]:
    return {p.relative_to(target).as_posix(): p.read_bytes() for p in target.rglob("*")
            if p.is_file() and ".git" not in p.relative_to(target).parts}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("target", type=Path, help="clone du dépôt public")
    parser.add_argument("--check", action="store_true", help="ne rien écrire")
    args = parser.parse_args(argv)
    target = args.target.resolve()
    if not (target / ".git").exists():  # le contenu du dossier est remplacé : jamais au hasard
        parser.error(f"{target} n'est pas un clone git")
    if target == ROOT or (target / "buildozer.spec").exists():
        parser.error("c'est le dépôt du code, pas le dépôt public")
    files = content()
    errors = problems(files)
    if errors:
        print("Rien n'est écrit :\n- " + "\n- ".join(errors), file=sys.stderr)
        return 1
    old = existing(target)
    changed = sorted(n for n in files if old.get(n) != files[n])
    removed = sorted(set(old) - set(files))
    for name in changed + removed:
        print(("- " if name in removed else "+ ") + name)
        if args.check:
            continue
        path = target / name
        if name in removed:
            path.unlink()
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(files[name])
    print(f"{len(changed)} fichier(s) à jour, {len(removed)} retiré(s)." if changed or removed
          else "Déjà à jour.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
