"""Vérifie le fichier du Play Store : ``python3 tools/check_play.py appli.aab``.

- bibliothèques alignées pour les pages mémoire de 16 Ko, sinon Google refuse le fichier ;
- pas de mode test, qui télécharge du code (voir solfege/core/edition.py).
"""
import io
import struct
import sys
import tarfile
import zipfile

PAGE = 16 * 1024
FORBIDDEN = ("launcher", "solfege/core/dev_code", "solfege/ui/dev_card")
PT_LOAD = 1


def alignment(data: bytes) -> int:
    """Plus petit alignement des segments chargés d'une bibliothèque ELF 64 bits."""
    offset, = struct.unpack_from("<Q", data, 32)
    size, count = struct.unpack_from("<HH", data, 54)
    aligns = []
    for i in range(count):
        kind, = struct.unpack_from("<I", data, offset + i * size)
        if kind == PT_LOAD:
            aligns.append(struct.unpack_from("<Q", data, offset + i * size + 48)[0])
    return min(aligns)


def contents(path):
    """Fichiers de l'appli, archives de python-for-android comprises."""
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            data = z.read(name)
            yield name, data
            if name.endswith((".tar", "libpybundle.so")):
                with tarfile.open(fileobj=io.BytesIO(data)) as tar:
                    for member in tar:
                        if member.isfile():
                            yield f"{name}!{member.name}", tar.extractfile(member).read()


def problems(path) -> list[str]:
    found, libraries, main = [], 0, False
    for name, data in contents(path):
        inner = name.rpartition("!")[2].removeprefix("./")
        stem = inner.rpartition(".")[0]
        main = main or stem == "main"
        if stem in FORBIDDEN:
            found.append(f"mode test présent : {inner}")
        if data[:5] == b"\x7fELF\x02":
            libraries += 1
            if alignment(data) < PAGE:
                found.append(f"pas prêt pour les pages de 16 Ko : {name}")
    if not libraries or not main:
        found.append(f"contenu inattendu ({libraries} bibliothèques, main.py : {main})")
    return found


if __name__ == "__main__":
    errors = problems(sys.argv[1])
    for error in errors:
        print(f"::error::{error}")
    print("Fichier refusé." if errors else "Fichier conforme : 16 Ko, sans mode test.")
    sys.exit(bool(errors))
