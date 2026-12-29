"""Dessine les drapeaux du choix de la langue dans assets/flags (à relancer pour une langue de plus).

    .venv/bin/python tools/gen_flags.py        # demande Pillow

Un fichier par code de langue. L'anglais a le drapeau du Royaume-Uni.
"""
import os

from PIL import Image, ImageDraw

OUT = os.path.join(os.path.dirname(__file__), "..", "assets", "flags")
WIDTH, HEIGHT = 180, 120
FINE = 4  # dessiné plus grand puis réduit, pour des bords lisses
W, H = WIDTH * FINE, HEIGHT * FINE
WHITE = "#FFFFFF"


def stripes(colors, vertical=False, weights=(1, 1, 1)):
    image = Image.new("RGB", (W, H))
    draw = ImageDraw.Draw(image)
    done, total = 0, sum(weights)
    for color, weight in zip(colors, weights):
        a, b = done / total, (done + weight) / total
        draw.rectangle((W * a, 0, W * b, H) if vertical else (0, H * a, W, H * b), fill=color)
        done += weight
    return image


def united_kingdom():
    blue, red = "#012169", "#C8102E"
    image = Image.new("RGB", (W, H), blue)
    draw = ImageDraw.Draw(image)
    u = H / 30  # le drapeau fait 30 unités de haut
    cx, cy = W / 2, H / 2
    for x, y in ((0, 0), (W, 0)):
        draw.line((x, y, W - x, H - y), fill=WHITE, width=round(6 * u))
    # Diagonales rouges : décalées, dans le sens des aiguilles d'une montre.
    for x, y, dx, dy in ((0, 0, 0, 1), (W, 0, -1, 0), (W, H, 0, -1), (0, H, 1, 0)):
        shift = 2 * u
        across = (x, y, x + dx * shift, y + dy * shift,
                  cx + dx * shift, cy + dy * shift, cx, cy)
        draw.polygon(across, fill=red)
    for color, half in ((WHITE, 5 * u), (red, 3 * u)):
        draw.rectangle((cx - half, 0, cx + half, H), fill=color)
        draw.rectangle((0, cy - half, W, cy + half), fill=color)
    return image


FLAGS = {
    "fr": lambda: stripes(("#0055A4", WHITE, "#EF4135"), vertical=True),
    "en": united_kingdom,
    "de": lambda: stripes(("#000000", "#DD0000", "#FFCE00")),
    "it": lambda: stripes(("#009246", WHITE, "#CE2B37"), vertical=True),
    "es": lambda: stripes(("#AA151B", "#F1BF00", "#AA151B"), weights=(1, 2, 1)),
}


def main():
    os.makedirs(OUT, exist_ok=True)
    mask = Image.new("L", (W, H))
    box, radius = (0, 0, W - 1, H - 1), 14 * FINE
    ImageDraw.Draw(mask).rounded_rectangle(box, radius, fill=255)
    for code, draw in FLAGS.items():
        flag = draw()
        # Filet gris : le blanc se détache d'un bouton blanc.
        ImageDraw.Draw(flag).rounded_rectangle(box, radius, outline="#A8A8A8", width=3 * FINE)
        flag.putalpha(mask)
        flag.resize((WIDTH, HEIGHT), Image.LANCZOS).save(os.path.join(OUT, f"{code}.png"), optimize=True)


if __name__ == "__main__":
    main()
