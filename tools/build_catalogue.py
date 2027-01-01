"""Construit ``assets/catalogue/`` : les morceaux libres de droits livrés avec l'appli.

Les pièces du répertoire viennent des fichiers LilyPond du projet Mutopia (domaine public,
CC0), lus dans une copie de son dépôt ; les airs débutants sont dans ``tools/catalogue/``.

    git clone --depth 1 https://github.com/MutopiaProject/MutopiaProject /tmp/mutopia
    python3 tools/build_catalogue.py /tmp/mutopia

Refuse une pièce dont le fichier n'est pas marqué CC0 ou dont la conversion a un défaut.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
import tempfile

import ly2xml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "assets", "catalogue")
SITE = "https://www.mutopiaproject.org/cgibin/piece-info.cgi?id="
LIST = "https://www.mutopiaproject.org/cgibin/make-table.cgi?Composer="

BACH, BURGMULLER, TCHAIKOVSKI, CHOPIN, SCHUMANN = (
    "Johann Sebastian Bach (1685-1750)", "Friedrich Burgmüller (1806-1874)",
    "Piotr Ilitch Tchaïkovski (1840-1893)", "Frédéric Chopin (1810-1849)",
    "Robert Schumann (1810-1856)")
PETZOLD = "Christian Petzold (1677-1733)"
BGA, LITOLFF = "Bach-Gesellschaft, XIXe siècle", "Collection Litolff, XIXe siècle"

# niveau, type, identifiant, titre, compositeur, tempo de départ (noires par minute), édition, source
PIECES = [
    (1, "chanson", "frere-jacques", "Frère Jacques", "Air traditionnel", 88, None, None),
    (1, "chanson", "au-clair-de-la-lune", "Au clair de la lune", "Air traditionnel", 88, None, None),
    (1, "chanson", "ah-vous-dirai-je-maman", "Ah ! vous dirai-je, maman", "Air traditionnel", 88, None, None),
    (1, "chanson", "a-la-claire-fontaine", "À la claire fontaine", "Air traditionnel", 96, None, None),
    (1, "chanson", "ode-a-la-joie", "Ode à la joie", "Ludwig van Beethoven (1770-1827)", 96, None, None),
    (2, "danse", "petzold-menuet-sol-majeur", "Menuet en sol majeur, BWV Anh. 114", PETZOLD, 104, BGA,
     "BachJS/BWVAnh114/anna-magdalena-04/anna-magdalena-04.ly"),
    (2, "danse", "petzold-menuet-sol-mineur", "Menuet en sol mineur, BWV Anh. 115", PETZOLD, 96, BGA,
     "BachJS/BWVAnh115/anna-magdalena-05/anna-magdalena-05.ly"),
    (2, "danse", "mozart-menuet-k2", "Menuet en fa majeur, K. 2",
     "Wolfgang Amadeus Mozart (1756-1791)", 100, "Breitkopf & Härtel, 1877-1910",
     "MozartWA/KV2/menuet_k2/menuet_k2.ly"),
    (2, "piece", "tchaikovski-vieille-chanson-francaise", "Vieille chanson française, op. 39 n° 16",
     TCHAIKOVSKI, 70, "Schirmer, 1904",
     "TchaikovskyPI/O39/16OldFrenchSong/16OldFrenchSong.ly"),
    (2, "etude", "burgmuller-candeur", "La Candeur, op. 100 n° 1", BURGMULLER, 112, LITOLFF,
     "BurgmullerJFF/O100/25EF-01/25EF-01.ly"),
    (2, "danse", "bach-musette", "Musette en ré majeur, BWV Anh. 126", "Anonyme (XVIIIe siècle)", 80, BGA,
     "BachJS/BWVAnh126/anna-magdalena-22/anna-magdalena-22.ly"),
    (2, "etude", "burgmuller-arabesque", "L'Arabesque, op. 100 n° 2", BURGMULLER, 104, LITOLFF,
     "BurgmullerJFF/O100/25EF-02/25EF-02.ly"),
    (3, "etude", "burgmuller-pastorale", "La Pastorale, op. 100 n° 3", BURGMULLER, 90, LITOLFF,
     "BurgmullerJFF/O100/25EF-03/25EF-03.ly"),
    (3, "etude", "burgmuller-innocence", "Innocence, op. 100 n° 5", BURGMULLER, 88, LITOLFF,
     "BurgmullerJFF/O100/25EF-05/25EF-05.ly"),
    (3, "piece", "tchaikovski-priere-du-matin", "Prière du matin, op. 39 n° 1", TCHAIKOVSKI, 63,
     "Schirmer, 1904", "TchaikovskyPI/O39/01MorningPrayer/01MorningPrayer.ly"),
    (3, "piece", "tchaikovski-soldats-de-bois", "Marche des soldats de bois, op. 39 n° 5", TCHAIKOVSKI,
     100, "Schirmer, 1904",
     "TchaikovskyPI/O39/05MarchOfTheWoodenSoldiers/05MarchOfTheWoodenSoldiers.ly"),
    (3, "sonate", "clementi-sonatine", "Sonatine en do majeur, op. 36 n° 1",
     "Muzio Clementi (1752-1832)", (144, 66, 144), "Schirmer, 1893",
     "ClementiM/O36/sonatina-1/sonatina-1.ly"),
    (3, "etude", "burgmuller-ballade", "Ballade, op. 100 n° 15", BURGMULLER, 112, LITOLFF,
     "BurgmullerJFF/O100/25EF-15/25EF-15.ly"),
    (3, "prelude", "bach-prelude-do-majeur", "Prélude en do majeur, BWV 846", BACH, 66, None,
     "BachJS/BWV846/wtk1-prelude1/wtk1-prelude1.ly"),
    (3, "piece", "satie-gymnopedie-1", "Gymnopédie n° 1", "Erik Satie (1866-1925)", 72,
     "réimpression Dover", "SatieE/gymnopedie_1/gymnopedie_1.ly"),
    (3, "piece", "schumann-gens-et-pays-etrangers", "Gens et pays étrangers, op. 15 n° 1", SCHUMANN, 66,
     "Leichte Stücke, 1900", "SchumannR/O15/SchumannOp15No01/SchumannOp15No01.ly"),
    (3, "prelude", "chopin-prelude-7", "Prélude en la majeur, op. 28 n° 7", CHOPIN, 84, "Peters",
     "ChopinFF/O28/Chop-28-7/Chop-28-7-lys/chopin_prelude_op28_no7.ly"),
    (3, "prelude", "chopin-prelude-4", "Prélude en mi mineur, op. 28 n° 4", CHOPIN, 56, "Peters, 1879",
     "ChopinFF/O28/Chop-28-4/Chop-28-4.ly"),
    (4, "prelude", "bach-invention-4", "Invention n° 4 en ré mineur, BWV 775", BACH, 92, BGA,
     "BachJS/BWV775/bach-invention-04/bach-invention-04.ly"),
    (4, "piece", "beethoven-lettre-a-elise", "La Lettre à Élise, WoO 59",
     "Ludwig van Beethoven (1770-1827)", 66, "Breitkopf & Härtel, 1888",
     "BeethovenLv/WoO59/fur_Elise_WoO59/fur_Elise_WoO59.ly"),
    (4, "piece", "schumann-reverie", "Rêverie, op. 15 n° 7", SCHUMANN, 60, "Leichte Stücke, 1900",
     "SchumannR/O15/SchumannOp15No07/SchumannOp15No07.ly"),
    (4, "danse", "chopin-valse-si-mineur", "Valse en si mineur, op. 69 n° 2", CHOPIN, 138,
     "Peters, 1900", "ChopinFF/O69/w10-h-moll-cfi/w10-h-moll-cfi.ly"),
    (4, "ragtime", "joplin-entertainer", "The Entertainer", "Scott Joplin (1868-1917)", 72,
     "édition originale, 1902", "JoplinS/entertainer/entertainer.ly"),
    (4, "piece", "debussy-clair-de-lune", "Clair de lune", "Claude Debussy (1862-1918)", 66,
     "Fromont, 1905",
     "DebussyC/L75/debussy_Ste_Bergamesq_Clair/debussy_Ste_Bergamesq_Clair.ly"),
]


# Reprises écrites à la main dans la source, réécrites avec les commandes habituelles de LilyPond.
REPAIRS = {
    "mozart-marche-turque": [
        (r"\\set Score\.repeatCommands = #'\(start-repeat\).*?\\barNumberCheck #98",
         r"\\repeat volta 2 { \\rightco } \\alternative { { \\rightcoa } { \\rightcoat } }"),
        (r"\\leftc\s+\\set Timing.*?a8-\. a8-\.",
         r"\\repeat volta 2 { \\leftc } \\alternative { { a,4 } { \\stra a8-. a8-. } }"),
    ],
}


def read_repertoire() -> list[tuple]:
    """Morceaux de ``tools/catalogue/repertoire.txt``."""
    pieces = []
    with open(os.path.join(ROOT, "tools", "catalogue", "repertoire.txt"), encoding="utf-8") as f:
        for line in f:
            if not line.startswith("#"):
                level, kind, key, title, composer, tempo, source = line.rstrip("\n").split("|")
                pieces.append((int(level), kind, key, title, composer, int(tempo), None,
                               source or None))
    return pieces


def _repaired(path: str, key: str, folder: str) -> str:
    """Copie de la source dans ``folder``, avec les corrections de ``REPAIRS``."""
    copy = shutil.copytree(os.path.dirname(path), os.path.join(folder, key))
    left = list(REPAIRS[key])
    for name in os.listdir(copy):
        with open(os.path.join(copy, name), encoding="utf-8") as f:
            text = f.read()
        for repair in list(left):
            text, found = re.subn(*repair, text, count=1, flags=re.S)
            if found:
                left.remove(repair)
        with open(os.path.join(copy, name), "w", encoding="utf-8") as f:
            f.write(text)
    assert not left, f"{key} : la source a changé"
    return os.path.join(copy, os.path.basename(path))


def _header(path: str) -> dict:
    """Champs d'en-tête : ceux du fichier, puis ceux qui n'y sont pas, lus à côté de lui."""
    fields: dict = {}
    folder, own = os.path.split(path)
    for name in sorted(os.listdir(folder), key=lambda n: (n != own, n)):
        if name.endswith((".ly", ".ily")):
            with open(os.path.join(folder, name), encoding="utf-8", errors="replace") as f:
                for key, value in re.findall(r'(?m)^\s*(\w+)\s*=\s*"([^"]*)"', f.read()):
                    if key == "license":
                        fields.setdefault(key, set()).add(value)
                    elif not (key == "footer" and not value.startswith("Mutopia-")):
                        fields.setdefault(key, value)
    return fields


def _page(header: dict, source: str) -> str:
    """Page du morceau, ou liste du compositeur s'il n'a pas encore de numéro."""
    if "footer" in header:
        return SITE + header["footer"].rsplit("-", 1)[1]
    return LIST + source.split("/")[0]


def build(mutopia: str):
    os.makedirs(OUT, exist_ok=True)
    entries, errors = [], []
    for level, kind, key, title, composer, tempo, edition, source in PIECES + read_repertoire():
        entry = {"id": key, "level": level, "kind": kind, "title": title, "composer": composer}
        if source:
            path = os.path.join(mutopia, "ftp", source)
            header = _header(path)
            if header.get("license") != {"CC0-1.0"}:
                errors.append(f"{key} : licence {header.get('license')}")
            entry.update(source="Mutopia", url=_page(header, source),
                         typesetter=header.get("maintainer") or header.get("enteredby", "Anonymous"))
            if edition:
                entry["edition"] = edition
        else:
            path = os.path.join(ROOT, "tools", "catalogue", key + ".ly")
            entry["source"] = "Arrangement écrit pour l'appli"
        with tempfile.TemporaryDirectory() as folder:
            converter = ly2xml.Converter(_repaired(path, key, folder) if key in REPAIRS else path)
        errors += [f"{key} : {p}" for p in converter.problems]
        entry["measures"] = sum(len(bars) for _perf, bars in converter.movements)
        entry["tempo"] = tempo[0] if isinstance(tempo, tuple) else tempo
        converter.write(os.path.join(OUT, key + ".mxl"), title, composer, tempo,
                        rights="Domaine public (CC0 1.0)",
                        source=entry.get("url", entry["source"]))
        entries.append(entry)
    with open(os.path.join(OUT, "catalogue.json"), "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"{len(entries)} morceaux dans {os.path.relpath(OUT, ROOT)}")
    if errors:
        sys.exit("\n".join(errors))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    build(sys.argv[1])
