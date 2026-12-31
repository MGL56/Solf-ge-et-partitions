"""Lit les photos ou le PDF d'un travail avec homr, le lecteur de l'appli (``solfege/core/page_reader``).

    python read_pages.py DOSSIER_DU_TRAVAIL

Lancé par ``app.py`` dans un processus à part : la mémoire est rendue à la fin, et une lecture trop
longue peut être arrêtée. Écrit ``score.mxl``, ou ``error.txt`` (message pour l'utilisateur). Les
lignes « Page 2/3 » de la sortie donnent l'avancement.
"""
from __future__ import annotations

import os
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Dans l'image, ``solfege`` est à côté de ce fichier ; dans le dépôt, un dossier plus haut.
sys.path.insert(0, str(HERE if (HERE / "solfege").is_dir() else HERE.parent))

from solfege.core.page_reader import Models, PageReader, ReaderError  # noqa: E402

MODELS = os.environ.get("OMR_MODELS", str(HERE / "models"))
PDF_WIDTH = 2000  # px, comme sur le téléphone : 240 points par pouce pour une page A4


def pdf_pages(pdf: Path, folder: Path) -> list[str]:
    import cv2
    import pypdfium2
    paths = []
    try:
        with pypdfium2.PdfDocument(pdf) as document:
            for number in range(len(document)):
                page = document[number]
                image = page.render(scale=PDF_WIDTH / page.get_width(), grayscale=True).to_numpy()
                path = folder / f"{number + 1:03d}.png"
                cv2.imwrite(str(path), image)
                paths.append(str(path))
    except pypdfium2.PdfiumError as exc:
        raise ReaderError("PDF illisible ou protégé par un mot de passe") from exc
    return paths


def read(job: Path, reader: PageReader):
    work = job / "lecture"
    work.mkdir(exist_ok=True)
    pages = sorted(str(p) for p in job.glob("photo*.*") if p.suffix in (".jpg", ".png"))
    pages = pages or pdf_pages(job / "input.pdf", work)
    shown = 0

    def on_step(_text, part):
        nonlocal shown
        page = min(len(pages), int((part or 0) * len(pages) + 1e-6) + 1)
        if page != shown:
            shown = page
            print(f"Page {page}/{len(pages)}", flush=True)

    result = work / "score.musicxml"
    reader.read(pages, str(result), on_step)
    ET.parse(result)  # jamais de partition illisible
    with zipfile.ZipFile(job / "score.mxl", "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("META-INF/container.xml",
                    '<?xml version="1.0" encoding="UTF-8"?>\n<container><rootfiles>'
                    '<rootfile full-path="score.xml"/></rootfiles></container>')
        zf.write(result, "score.xml")


def main(job: Path) -> int:
    try:
        read(job, PageReader(Models(MODELS)))
    except ReaderError as exc:
        (job / "error.txt").write_text(str(exc))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
