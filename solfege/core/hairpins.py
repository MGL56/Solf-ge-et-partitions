"""Soufflets (crescendo, diminuendo) d'une page de partition.

Le lecteur de notes, homr, reconnaît les nuances écrites en lettres (pp, ff…) et les
accents, mais pas les deux traits qui s'écartent ou se rejoignent. On les cherche ici sur
l'image, entre les portées qu'il a trouvées, puis on les ajoute au MusicXML qu'il écrit.

Un soufflet est une paire de traits fins et droits, l'un au-dessus de l'autre, proches d'un
côté et écartés de l'autre. Le reste (liaisons courbes, traits supplémentaires parallèles,
lettres épaisses ou courtes) ne passe pas ces critères. Toutes les cotes sont en interlignes.
"""
from __future__ import annotations

import re
import statistics
import xml.etree.ElementTree as ET
from fractions import Fraction
from typing import Callable, NamedTuple

LINE = 0.42  # épaisseur maximale d'un trait
JUMP = 0.7  # coupure tolérée dans un trait (barre de mesure qui le traverse)
PIECE = 0.9  # longueur minimale où les deux traits se distinguent
SHORTEST = 2.0  # longueur minimale ; en dessous, c'est un accent
STRAIGHT = 0.09  # écart moyen à la droite
OPEN = (0.5, 3.2)  # écartement du côté ouvert
BENT = 0.1  # flèche maximale : au-delà, c'est une liaison
FULL = 0.85  # part du trait vraiment encrée : des lignes supplémentaires à la suite en ont moins
LEVEL = 1.5  # décalage toléré entre les bouts des deux traits, du côté ouvert
CLOSED = 0.4  # écartement du côté fermé, en part du côté ouvert
CUT = 0.75  # le même quand le soufflet continue sur la ligne voisine
AROUND = 6.5  # hauteur explorée au-dessus et en dessous d'un système


class Hairpin(NamedTuple):
    kind: str  # crescendo / diminuendo, comme en MusicXML
    system: int  # rang de la ligne de musique dans la page
    left: float  # dans les coordonnées de l'image reçue
    right: float
    y: float
    staff: int  # portée (0…) de la ligne de musique, sous laquelle il est écrit en général
    unit: float


# ------------------------------------------------------------ recherche des traits
def _chains(ink, top, bottom, x0: int, unit: float) -> list:
    """Traits fins de l'image binaire ``ink`` entre les courbes ``top`` et ``bottom`` (une
    hauteur par colonne) : listes de points (x, y)."""
    import numpy as np

    thickest = max(2, round(LINE * unit))
    reach, near = JUMP * unit, max(1.6, 0.11 * unit)
    done, active = [], []
    for column in range(len(top)):
        lo, hi = max(0, int(top[column])), min(ink.shape[0], int(bottom[column]))
        if hi - lo < 3:
            continue
        x = x0 + column
        edges = np.flatnonzero(np.diff(ink[lo:hi, x], prepend=0, append=0))
        centers = [(a + b - 1) / 2 + lo for a, b in zip(edges[::2].tolist(), edges[1::2].tolist())
                   if b - a <= thickest]
        still = []
        for chain in active:
            (done if x - chain[-1][0] > reach else still).append(chain)
        active = still
        pairs = []
        for i, chain in enumerate(active):
            (xa, ya), (xb, yb) = chain[max(0, len(chain) - 1 - int(1.5 * unit))], chain[-1]
            slope = (yb - ya) / (xb - xa) if xb - xa >= 0.5 * unit else 0.0
            expected = yb + max(-0.3, min(0.3, slope)) * (x - xb)
            for j, y in enumerate(centers):
                if abs(y - expected) <= near:
                    pairs.append((abs(y - expected) - 0.001 * len(chain), i, j))
        used_chains, used_centers = set(), set()
        for _d, i, j in sorted(pairs):
            if i not in used_chains and j not in used_centers:
                active[i].append((x, centers[j]))
                used_chains.add(i)
                used_centers.add(j)
        active += [[(x, y)] for j, y in enumerate(centers) if j not in used_centers]
    found = []
    for chain in done + active:
        if chain[-1][0] - chain[0][0] >= PIECE * unit:
            found += _split(np.array(chain), unit)
    return [c for c in found if c[-1][0] - c[0][0] >= PIECE * unit
            and len(c) >= FULL * (c[-1][0] - c[0][0])]


def _fit(points):
    """(pente, hauteur à l'origine, écart moyen) de la droite la plus proche."""
    import numpy as np

    xs, ys = points.T
    slope, base = np.polyfit(xs, ys, 1)
    return slope, base, float(np.sqrt(np.mean((ys - slope * xs - base) ** 2)))


def _split(chain, unit: float) -> list:
    """Coupe en deux un trait brisé : un crescendo suivi de près par un diminuendo."""
    import numpy as np

    limit = max(0.5, 0.5 * STRAIGHT * unit)
    if _fit(chain)[2] <= limit:
        return [chain]
    (xa, ya), (xb, yb) = chain[0], chain[-1]
    away = np.abs(chain[:, 1] - ya - (yb - ya) * (chain[:, 0] - xa) / (xb - xa))
    corner = int(away.argmax())
    halves = [chain[:corner], chain[corner + 1:]]
    if all(len(h) >= PIECE * unit and _fit(h)[2] <= limit for h in halves):
        return halves
    return [chain]


def _tip(ink, x: float, apex: float, y) -> float:
    """Pointe d'un soufflet dont on ne distingue plus les deux traits à partir de ``x`` :
    l'encre continue jusque vers ``apex``, où ils se croisent. ``y(x)`` : milieu des traits."""
    step = 1 if apex > x else -1
    last, missing = x, 0
    for column in range(int(x), int(apex + 0.25 * (apex - x)), step):
        row = round(float(y(column)))
        if not (0 <= column < ink.shape[1] and 1 <= row < ink.shape[0] - 1):
            break
        if ink[row - 1:row + 2, column].any():
            last, missing = column, 0
        else:
            missing += 1
            if missing > 4:
                break
    return last


def _pair(a, b, axis, ink, unit: float, edges: tuple):
    """(sens, gauche, droite, y) si les traits ``a`` et ``b`` forment un soufflet, sinon None.
    ``axis(x)`` : hauteur d'une ligne de la portée, pour compter à partir d'elle."""
    import numpy as np

    left, right = max(a[0][0], b[0][0]), min(a[-1][0], b[-1][0])
    start, end = min(a[0][0], b[0][0]), max(a[-1][0], b[-1][0])
    if right - left < max(PIECE * unit, 0.45 * (end - start)):
        return None
    lines = []
    for chain in (a, b):
        points = chain[(chain[:, 0] >= left) & (chain[:, 0] <= right)]
        xs, ys = points.T
        slope, base, error = _fit(np.column_stack((xs, ys - axis(xs))))
        # Droit à l'œil, ou le long d'une portée courbée par la photo.
        bend = min(abs(np.polyfit(xs - left, y, 2)[0]) for y in (ys, ys - axis(xs)))
        if error > max(0.7, STRAIGHT * unit) \
                or bend * ((right - left) / 2) ** 2 > max(1.2, BENT * unit):
            return None
        lines.append((slope, base))
    lines.sort(key=lambda line: line[0] * (left + right) / 2 + line[1])
    (up, base_up), (down, base_down) = lines
    opening = down - up  # positif : les traits s'écartent vers la droite
    ends = [chain[-1 if opening > 0 else 0][0] for chain in (a, b)]
    if abs(ends[0] - ends[1]) > LEVEL * unit:
        return None
    if abs(up + down) > 1.2 * abs(opening) or up * opening > 0.15 * opening ** 2 \
            or down * opening < -0.15 * opening ** 2:
        return None  # les deux traits doivent s'écarter chacun de son côté

    def gap(x):
        return opening * x + base_down - base_up

    def center(x):
        return (up + down) / 2 * x + (base_up + base_down) / 2 + axis(x)

    kind = "crescendo" if opening > 0 else "diminuendo"
    apex = (base_up - base_down) / opening
    if gap(start if opening > 0 else end) < unit:
        if opening > 0:
            start = min(start, _tip(ink, left, apex, center))
        else:
            end = max(end, _tip(ink, right, apex, center))
    wide, narrow = (gap(end), gap(start)) if opening > 0 else (gap(start), gap(end))
    if not OPEN[0] * unit <= wide <= OPEN[1] * unit or gap(left) <= 0 or gap(right) <= 0:
        return None
    cut = (start - edges[0] < 2.5 * unit) if opening > 0 else (edges[1] - end < 2.5 * unit)
    if narrow > (CUT if cut else CLOSED) * wide or end - start < SHORTEST * unit:
        return None
    return kind, float(start), float(end), float(center((start + end) / 2))


def find(image, systems: list) -> list[Hairpin]:
    """Soufflets de ``image`` (gris), dans l'ordre des lignes puis de gauche à droite.

    ``systems`` : une ligne de musique par élément, ``(xs, lignes)`` où ``lignes[k]`` donne la
    hauteur de la k-ième ligne de portée (cinq par portée, de haut en bas) à chaque ``xs``."""
    import cv2
    import numpy as np

    found = []
    if not systems:
        return found
    units = [float(np.median(np.diff(np.asarray(lines)[:5], axis=0))) for _xs, lines in systems]
    unit = float(np.median(units))
    smooth = cv2.GaussianBlur(image, (3, 3), 0)
    ink = cv2.adaptiveThreshold(smooth, 1, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV,
                                2 * round(1.2 * unit) + 1, 12).astype(np.int8)
    for number, ((xs, lines), unit) in enumerate(zip(systems, units)):
        xs, lines = np.asarray(xs, float), np.asarray(lines, float)
        x0, x1 = max(0, int(xs[0])), min(image.shape[1], int(xs[-1]) + 1)
        columns = np.arange(x0, x1)
        heights = [np.interp(columns, xs, line) for line in lines]
        staves = len(lines) // 5
        margin = 0.35 * unit  # la ligne de portée elle-même
        above = heights[0] - AROUND * unit
        below = heights[-1] + AROUND * unit
        for other, (oxs, olines) in enumerate(systems):  # sans déborder sur les voisins
            if other < number:
                bottom = np.interp(columns, oxs, olines[-1])
                above = np.maximum(above, np.where(bottom < heights[0], bottom + margin, above))
            elif other > number:
                top = np.interp(columns, oxs, olines[0])
                below = np.minimum(below, np.where(top > heights[-1], top - margin, below))
        for band in range(staves + 1):
            top = above if band == 0 else heights[5 * band - 1] + margin
            bottom = below if band == staves else heights[5 * band] - margin
            reference = lines[0] if band == 0 else lines[5 * band - 1]

            def axis(x, reference=reference):
                return np.interp(x, xs, reference)

            chains = _chains(ink, top, bottom, x0, unit)
            candidates = []
            for i, a in enumerate(chains):
                for b in chains[i + 1:]:
                    hit = _pair(a, b, axis, ink, unit, (x0, x1))
                    if hit:
                        candidates.append(hit)
            candidates.sort(key=lambda c: c[1] - c[2])  # les plus longs d'abord
            kept = []
            for c in candidates:
                if all(c[2] <= k[1] + unit or c[1] >= k[2] - unit for k in kept):
                    kept.append(c)
            found += [Hairpin(kind, number, left, right, y, max(0, band - 1), unit)
                      for kind, left, right, y in kept]
    # Un même soufflet, entre deux lignes de musique, est vu depuis chacune : on garde la
    # plus proche.
    def distance(h):
        xs, lines = systems[h.system]
        return min(abs(h.y - float(np.interp(h.left, xs, line))) for line in lines)

    result = []
    for h in sorted(found, key=distance):
        if all(h.system == o.system or abs(h.y - o.y) > h.unit
               or h.right <= o.left or h.left >= o.right for o in result):
            result.append(h)
    return sorted(result, key=lambda h: (h.system, h.left))


# ------------------------------------------------------------ ajout au MusicXML
class Page:
    """Soufflets d'une page, relevés pendant sa lecture par homr."""

    def __init__(self, image, multi_staffs, to_input: Callable):
        """``multi_staffs`` : lignes de musique de homr. ``to_input`` : d'un point de
        ``image`` à un point de la photo, où homr note la position de chaque note."""
        systems = [self._lines(m.staffs) for m in multi_staffs]
        self.parts = max((len(m.staffs) for m in multi_staffs), default=0)
        self.middles = []  # par ligne de musique : points de son axe, sur la photo
        for xs, lines in systems:
            self.middles.append([to_input((x, (top + bottom) / 2))
                                 for x, top, bottom in zip(xs, lines[0], lines[-1])])
        self.hairpins = []
        for h in find(image, systems):
            (left, y), (right, _y) = to_input((h.left, h.y)), to_input((h.right, h.y))
            # Portée de la ligne → partie et portée de cette partie (deux pour un piano).
            staff, part = h.staff, 0
            for part, s in enumerate(multi_staffs[h.system].staffs):
                count = 2 if s.is_grandstaff else 1
                if staff < count:
                    break
                staff -= count
            scale = (right - left) / max(1.0, h.right - h.left)
            self.hairpins.append((part, h._replace(left=left, right=right, y=y, staff=staff,
                                                   unit=h.unit * scale)))

    @staticmethod
    def _lines(staffs):
        """Lignes de portée d'une ligne de musique, là où toutes ses portées sont connues."""
        import numpy as np

        grids = []
        for staff in staffs:
            count = 10 if staff.is_grandstaff else 5
            points = [p for p in staff.grid if len(p.y) == count]
            grids.append(([p.x for p in points], np.array([p.y for p in points], float).T))
        xs = grids[0][0]
        return xs, np.vstack([[np.interp(xs, gx, line) for line in lines] for gx, lines in grids])

    def write(self, path: str) -> int:
        """Ajoute les soufflets au fichier MusicXML de la page ; renvoie leur nombre."""
        if not self.hairpins:
            return 0
        tree = ET.parse(path, ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
        parts = tree.getroot().findall("part")
        if len(parts) != self.parts:
            return 0  # disposition qui change en cours de page : place des soufflets inconnue
        added = 0
        for number, part in enumerate(parts):
            mine = [h for owner, h in self.hairpins if owner == number]
            added += _annotate(part, mine, self.middles) if mine else 0
        if added:
            tree.write(path, encoding="UTF-8", xml_declaration=True)
        return added


_POSITION = re.compile(r"imgpos: (-?[\d.]+), (-?[\d.]+)")


class _Bar:
    """Mesure : son début (en noires depuis le début de la page) et la place de ses notes."""

    def __init__(self, element, start: Fraction, divisions: int):
        self.element, self.start, self.divisions = element, start, divisions
        self.length = Fraction(0)
        self.places = []  # (instant, x, y)


def _bars(part) -> list[_Bar]:
    bars, start, divisions = [], Fraction(0), 1
    for element in part.findall("measure"):
        bar = _Bar(element, start, divisions)
        at = begin = Fraction(0)
        for child in element:
            if child.tag == "attributes":
                divisions = bar.divisions = int(child.findtext("divisions") or divisions)
            if child.tag not in ("note", "backup", "forward"):
                continue
            duration = Fraction(int(child.findtext("duration") or 0), divisions)
            if child.tag == "backup":
                at -= duration
                continue
            if child.find("chord") is None:
                begin = at
                at += duration
            bar.length = max(bar.length, at)
            if child.tag == "note" and child.find("grace") is None:
                for comment in child:
                    if comment.tag is ET.Comment:
                        found = _POSITION.search(comment.text or "")
                        if found:
                            bar.places.append((start + begin, float(found[1]), float(found[2])))
        start += bar.length
        bars.append(bar)
    return bars


def _system_of(bar: _Bar, middles: list):
    """Ligne de musique de la mesure : celle dont l'axe est le plus proche de ses notes."""
    votes = []
    for _t, x, y in bar.places:
        def distance(k):
            near = min(middles[k], key=lambda p: abs(p[0] - x))
            return abs(near[1] - y)
        votes.append(min(range(len(middles)), key=distance))
    return statistics.mode(votes) if votes else None


def _ruler(bars: list[_Bar]) -> list[tuple[float, Fraction]]:
    """``(x, instant)`` des notes d'une ligne de musique, x toujours croissant. Les positions
    données par homr sont approchées : on prend celle du milieu pour chaque instant, puis on
    fait la moyenne des voisines qui se croisent."""
    by_time: dict = {}
    for bar in bars:
        for t, x, _y in bar.places:
            by_time.setdefault(t, []).append(x)
    blocks: list = []  # [somme, nombre, instants]
    for t in sorted(by_time):
        blocks.append([statistics.median(by_time[t]), 1, [t]])
        while len(blocks) > 1 and blocks[-2][0] / blocks[-2][1] >= blocks[-1][0] / blocks[-1][1]:
            total, count, times = blocks.pop()
            blocks[-1][0] += total
            blocks[-1][1] += count
            blocks[-1][2] += times
    return [(total / count, t) for total, count, times in blocks for t in times]


def _annotate(part, hairpins: list[Hairpin], middles: list) -> int:
    bars = _bars(part)
    lines: dict = {}
    for bar in bars:
        lines.setdefault(_system_of(bar, middles), []).append(bar)
    spans = []  # [sens, début, fin, portée, début de la ligne, fin de la ligne]
    for h in hairpins:
        line = lines.get(h.system)
        ruler = _ruler(line) if line else []
        if not ruler:
            continue
        last = line[-1].start + line[-1].length
        # Il commence sous une note, ou juste après la nuance écrite sous elle ; il finit
        # sous une note ou juste avant.
        begin = max((t for x, t in ruler if x <= h.left + 1.4 * h.unit), default=ruler[0][1])
        end = min((t for x, t in ruler if x >= h.right - 1.3 * h.unit and t > begin), default=last)
        if end <= begin:
            continue
        previous = spans[-1] if spans else None
        if previous and previous[0] == h.kind and previous[3] == h.staff \
                and previous[2] == previous[5] == begin == line[0].start:
            previous[2], previous[5] = end, last  # suite du soufflet de la ligne précédente
        else:
            spans.append([h.kind, begin, end, h.staff, line[0].start, last])
    for kind, begin, end, staff, _first, _last in reversed(spans):
        _insert(next(b for b in reversed(bars) if b.start < end), end, "stop", staff)
        _insert(next(b for b in reversed(bars) if b.start <= begin), begin, kind, staff)
    return len(spans)


def _insert(bar: _Bar, at: Fraction, kind: str, staff: int):
    direction = ET.Element("direction", placement="below")
    ET.SubElement(ET.SubElement(direction, "direction-type"), "wedge", type=kind)
    offset = round((at - bar.start) * bar.divisions)
    if offset:
        ET.SubElement(direction, "offset").text = str(offset)
    ET.SubElement(direction, "staff").text = str(staff + 1)
    index = 0
    for index, child in enumerate(bar.element):
        if child.tag in ("note", "backup", "forward", "direction"):
            break
    bar.element.insert(index, direction)
