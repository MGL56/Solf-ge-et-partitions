"""Préparation des photos de partitions pour Audiveris.

Audiveris attend des scans nets et à plat. Une photo de téléphone est prise un
peu de biais, sur une page parfois courbée, avec un éclairage inégal : telle
quelle, la reconnaissance échoue. Pour chaque photo :

1. éclairage aplani (division par le fond du papier) ;
2. inclinaison globale corrigée (rotation) ;
3. redressement fin : les lignes de portée sont rendues horizontales et les
   barres de mesure et hampes verticales, par un champ de déformation
   polynomial ajusté sur ces traits ;
4. mise à l'échelle : interligne de portée de 20 px (rapide et fiable) ;
5. binarisation et marge blanche (l'accolade touche souvent le bord).

Les pages préparées sont assemblées en un PDF (sans perte, 300 dpi) qu'Audiveris
lit comme un scan.
"""
from __future__ import annotations

import logging
from pathlib import Path

import cv2
import img2pdf
import numpy as np

log = logging.getLogger("omr.photo")

DPI = 300
MARGIN = 150  # px de blanc ajoutés autour de la page
# px entre deux lignes de portée après mise à l'échelle. Mesuré sur une photo
# réelle : à 20 px, Audiveris est deux fois plus rapide qu'à 30 px et reconnaît
# plus de notes (158 contre 148 sur ~160) ; 17 px et 23 px font moins bien.
TARGET_INTERLINE = 20.0
MAX_SIDE = 6000  # au-delà, la photo est réduite avant traitement
# Un PDF n'est réduit qu'au-delà de cet interligne (mesuré à 300 dpi). Sur cinq PDF :
# de 26 à 20 px, Audiveris est environ deux fois plus rapide, sans perte nette de
# notes ; agrandir les petites portées le ralentit pour un gain minime.
PDF_MAX_INTERLINE = 22.0
MAX_SKEW = 15.0  # degrés explorés pour l'inclinaison globale
MAX_WARP = 0.06  # déformation maximale admise (fraction de la hauteur)
FIELD_STEP = 16  # px entre deux points de la grille du champ de déformation


class PhotoError(Exception):
    pass


def _terms_h(x, y):
    """Termes du champ vertical (lignes de portée) ; sans terme en y seul,
    absorbé par la position propre de chaque ligne."""
    return [x, x**2, x**3, x * y, x**2 * y, x * y**2, x**3 * y, x**2 * y**2, x * y**3]


def _terms_v(x, y):
    """Termes du champ horizontal (verticales)."""
    return [y, y**2, y**3, x * y, x * y**2, x**2 * y, x**2 * y**2, x**3 * y, x * y**3]


def _flatten(gray: np.ndarray) -> np.ndarray:
    """Éclairage aplani : le papier devient blanc uniforme."""
    k = max(15, (min(gray.shape) // 75) | 1)
    bg = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    bg = cv2.GaussianBlur(bg, (0, 0), k / 3)
    return cv2.divide(gray, bg, scale=255)


def _ink(norm: np.ndarray) -> np.ndarray:
    _, bw = cv2.threshold(norm, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return 255 - bw


def _skew_angle(ink: np.ndarray) -> float:
    """Inclinaison (degrés) qui rend les lignes de portée horizontales : celle qui
    maximise le contraste du profil des lignes."""
    scale = 1000 / max(ink.shape)
    small = cv2.resize(ink, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    h, w = small.shape
    center = (w / 2, h / 2)

    def score(angle):
        m = cv2.getRotationMatrix2D(center, angle, 1.0)
        rotated = cv2.warpAffine(small, m, (w, h), flags=cv2.INTER_NEAREST)
        rows = rotated.sum(axis=1, dtype=np.float64)
        return float(np.square(np.diff(rows)).sum())

    best = max(np.arange(-MAX_SKEW, MAX_SKEW + 0.01, 1.0), key=score)
    return float(max(np.arange(best - 1, best + 1.01, 0.1), key=score))


def _rotate(img: np.ndarray, angle: float) -> np.ndarray:
    if abs(angle) < 0.05:
        return img
    h, w = img.shape
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    cos, sin = abs(m[0, 0]), abs(m[0, 1])
    nw, nh = int(h * sin + w * cos), int(h * cos + w * sin)
    m[0, 2] += nw / 2 - w / 2
    m[1, 2] += nh / 2 - h / 2
    return cv2.warpAffine(img, m, (nw, nh), flags=cv2.INTER_LINEAR, borderValue=255)


def _segments(mask: np.ndarray, horizontal: bool, min_len: int, max_thick: int, step: int):
    """Points échantillonnés le long des traits : (abscisses, ordonnées, n° de trait)."""
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    xs_all, ys_all, ids = [], [], []
    k = 0
    for i in range(1, n):
        x0, y0, ww, hh, _ = stats[i]
        length, thick = (ww, hh) if horizontal else (hh, ww)
        if length < min_len or thick > max_thick:
            continue
        ys, xs = np.nonzero(labels[y0:y0 + hh, x0:x0 + ww] == i)
        if horizontal:
            for c in range(0, ww, step):
                sel = ys[xs == c]
                if len(sel):
                    xs_all.append(x0 + c); ys_all.append(y0 + sel.mean()); ids.append(k)
        else:
            for r in range(0, hh, step):
                sel = xs[ys == r]
                if len(sel):
                    xs_all.append(x0 + sel.mean()); ys_all.append(y0 + r); ids.append(k)
        k += 1
    return np.array(xs_all), np.array(ys_all), np.array(ids, dtype=int), k


def _fit(along, across, ids, count, terms, size):
    """Ajuste across = c_id + Σ a_i·terme_i(x, y) ; renvoie les coefficients a_i,
    les positions c_id, après une passe de rejet des traits aberrants."""
    w, h = size
    keep = np.ones(count, dtype=bool)
    for _ in range(2):
        rows = keep[ids]
        xn, yn = along[0][rows] / w - 0.5, along[1][rows] / h - 0.5
        used = np.flatnonzero(keep)
        index = {k: j for j, k in enumerate(used)}
        dummies = np.zeros((rows.sum(), len(used)))
        dummies[np.arange(rows.sum()), [index[k] for k in ids[rows]]] = 1
        a = np.column_stack(terms(xn, yn) + [dummies])
        coef, *_ = np.linalg.lstsq(a, across[rows], rcond=None)
        resid = np.abs(across[rows] - a @ coef)
        per = np.zeros(count)
        for k in used:
            per[k] = resid[ids[rows] == k].mean()
        limit = max(2.0, 3 * np.median(per[used]))
        bad = keep & (per > limit)
        if not bad.any():
            break
        keep &= ~bad
    positions = dict(zip(used, coef[len(terms(np.zeros(1), np.zeros(1))):]))
    return coef[:len(terms(np.zeros(1), np.zeros(1)))], positions


def _interline(line_positions: list[float]) -> float | None:
    ys = np.sort(np.array(line_positions))
    gaps = np.diff(ys)
    gaps = gaps[(gaps > 4) & (gaps < 200)]
    if len(gaps) < 4:
        return None
    small = gaps[gaps <= np.percentile(gaps, 60) * 1.25]
    return float(np.median(small)) if len(small) else None


def _page_interline(gray: np.ndarray) -> float | None:
    """Interligne (px) d'une page déjà droite ; None si aucune portée n'est trouvée."""
    ink = _ink(gray)
    w = ink.shape[1]
    lines = cv2.morphologyEx(ink, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (w // 25, 1)))
    lines = cv2.dilate(lines, cv2.getStructuringElement(cv2.MORPH_RECT, (w // 50, 3)))
    _, ys, ids, count = _segments(lines, True, int(w * 0.15), 60, 15)
    return _interline([ys[ids == k].mean() for k in range(count)]) if count else None


def shrink_pdf(source: Path, target: Path, work: Path) -> bool:
    """Réduit les pages d'un PDF dont les portées sont plus grandes que nécessaire.

    Audiveris lit les PDF à 300 dpi : la page est rendue à la résolution qui donne
    ``TARGET_INTERLINE``. Renvoie False, sans écrire ``target``, si aucune page n'a
    besoin d'être réduite."""
    import pypdfium2

    def render(page, dpi):
        image = page.render(scale=dpi / 72, grayscale=True).to_numpy()
        return image.reshape(image.shape[:2])

    with pypdfium2.PdfDocument(source) as pdf:
        resolutions = []
        for page in pdf:
            # Une photo enregistrée en PDF peut avoir une page immense : mesure à taille bornée.
            dpi = min(DPI, MAX_SIDE * 72 / max(page.get_size()))
            interline = _page_interline(render(page, dpi))
            full = interline * DPI / dpi if interline else 0
            resolutions.append(DPI * TARGET_INTERLINE / full if full > PDF_MAX_INTERLINE else dpi)
            log.info("PDF page %d : interligne %.1f px", len(resolutions), full)
        if all(dpi == DPI for dpi in resolutions):
            return False
        pages = []
        for number, (page, dpi) in enumerate(zip(pdf, resolutions), start=1):
            path = work / f"page{number:02d}.png"
            cv2.imwrite(str(path), render(page, dpi))
            pages.append(str(path))
    layout = img2pdf.get_fixed_dpi_layout_fun((DPI, DPI))
    target.write_bytes(img2pdf.convert(pages, layout_fun=layout))
    return True


def prepare(path: Path) -> np.ndarray:
    """Photo → page binarisée et redressée (uint8, 0 = encre, 255 = papier)."""
    gray = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)  # orientation EXIF appliquée
    if gray is None:
        raise PhotoError("Photo illisible")
    if max(gray.shape) > MAX_SIDE:
        f = MAX_SIDE / max(gray.shape)
        gray = cv2.resize(gray, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    norm = _flatten(gray)
    angle = _skew_angle(_ink(norm))
    norm = _rotate(norm, angle)
    ink = _ink(norm)
    h, w = ink.shape

    # Lignes de portée : longs traits horizontaux (recollés s'ils sont coupés).
    lines = cv2.morphologyEx(ink, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (w // 25, 1)))
    lines = cv2.dilate(lines, cv2.getStructuringElement(cv2.MORPH_RECT, (w // 50, 3)))
    hx, hy, hid, hcount = _segments(lines, True, int(w * 0.15), 60, 15)
    if hcount < 5:
        raise PhotoError("Aucune portée reconnue sur la photo")
    hpoly, hpos = _fit((hx, hy), hy, hid, hcount, _terms_h, (w, h))
    interline = _interline(list(hpos.values()))

    # Verticales : barres de mesure et hampes.
    min_v = int(2.3 * interline) if interline else 70
    vert = cv2.morphologyEx(ink, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, min_v)))
    vx, vy, vid, vcount = _segments(vert, False, min_v + 10, 25, 10)

    # Le champ varie lentement : calculé sur une grille grossière puis
    # interpolé (le calculer pixel par pixel coûtait la moitié du temps).
    cw, ch = w // FIELD_STEP + 2, h // FIELD_STEP + 2
    gx, gy = np.meshgrid(np.linspace(0, w - 1, cw, dtype=np.float32),
                         np.linspace(0, h - 1, ch, dtype=np.float32))
    # Hors de la zone couverte par les traits mesurés, le champ est prolongé
    # par sa valeur au bord (un polynôme extrapolé diverge).

    def area(xs, ys):
        return (np.clip(gx, xs.min(), xs.max()) / w - 0.5,
                np.clip(gy, ys.min(), ys.max()) / h - 0.5)

    xn, yn = area(hx, hy)
    dy = sum(c * t for c, t in zip(hpoly, _terms_h(xn, yn)))
    dy -= sum(c * t for c, t in zip(hpoly, _terms_h(np.zeros_like(xn), yn)))
    dx = np.zeros_like(dy)
    if vcount >= 10:
        vpoly, _ = _fit((vx, vy), vx, vid, vcount, _terms_v, (w, h))
        xn, yn = area(vx, vy)
        dx = sum(c * t for c, t in zip(vpoly, _terms_v(xn, yn)))
        dx -= sum(c * t for c, t in zip(vpoly, _terms_v(xn, np.zeros_like(yn))))
    log.info("Redressement : jusqu'à %.0f px en hauteur, %.0f px en largeur",
             np.abs(dy).max(), np.abs(dx).max())
    if np.abs(dy).max() > MAX_WARP * h or np.abs(dx).max() > MAX_WARP * w:
        log.warning("Déformation estimée aberrante : redressement fin ignoré")
        dx, dy = np.zeros_like(dy), np.zeros_like(dy)
    fx, fy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    fx += cv2.resize(dx.astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
    fy += cv2.resize(dy.astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
    page = cv2.remap(norm, fx, fy, cv2.INTER_LINEAR, borderValue=255)
    if interline and not 0.95 < TARGET_INTERLINE / interline < 1.05:
        f = TARGET_INTERLINE / interline
        page = cv2.resize(page, None, fx=f, fy=f,
                          interpolation=cv2.INTER_CUBIC if f > 1 else cv2.INTER_AREA)
    _, page = cv2.threshold(page, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    log.info("Photo %s : inclinaison %.1f°, %d lignes, %d verticales, interligne %s",
             path.name, angle, hcount, vcount, f"{interline:.1f}" if interline else "?")
    return cv2.copyMakeBorder(page, MARGIN, MARGIN, MARGIN, MARGIN, cv2.BORDER_CONSTANT, value=255)


def photos_to_pdf(photos: list[Path], pdf: Path, work: Path) -> None:
    """Prépare chaque photo et les assemble en un PDF, une page par photo."""
    pages = []
    for number, photo in enumerate(photos, start=1):
        try:
            page = prepare(photo)
        except PhotoError as exc:
            raise PhotoError(f"Photo {number} : {exc}") from exc
        target = work / f"page{number:02d}.png"
        cv2.imwrite(str(target), page)
        pages.append(str(target))
    layout = img2pdf.get_fixed_dpi_layout_fun((DPI, DPI))
    pdf.write_bytes(img2pdf.convert(pages, layout_fun=layout))
