"""Remplace les notes de assets/sounds par le piano de MuseScore.

Chaque note est rendue par MuseScore 3 avec la banque MuseScore_General
(licence MIT), celle qui sert à l'audio des partitions sur le serveur. Le
rendu se fait dans l'image Docker du serveur OMR, qui contient déjà les deux :

    docker build -t omr-server:dev omr_server     # si l'image n'existe pas
    python3 tools/gen_piano_samples.py [--image omr-server:dev]

Les WAV obtenus sont ramenés en mono, débarrassés du silence initial,
raccourcis avec un fondu de sortie et normalisés ensemble (l'équilibre entre
graves et aigus du piano est conservé).

Avec ``--long``, ce sont les notes longues de assets/piano qui sont refaites : elles
servent à fabriquer le son des partitions sur le téléphone (``core/phone_sound.py``).
``--mscore mscore3`` utilise le MuseScore de l'ordinateur au lieu de Docker (paquets
musescore3 et musescore-general-soundfont).
"""
from __future__ import annotations

import argparse
import array
import json
import math
import operator
import os
import shutil
import subprocess
import sys
import tempfile
import wave

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from solfege.core.notes import CLEFS, note_range  # noqa: E402
from solfege.core.phone_sound import SAMPLED  # noqa: E402

OUT = os.path.join(ROOT, "assets", "sounds")
LENGTH = 1.6  # secondes gardées
FADE = 0.35  # fondu de sortie (secondes)
LONG_OUT = os.path.join(ROOT, "assets", "piano")
LONG_LENGTH = (6.0, 1.2)  # secondes gardées : note la plus grave, la plus aiguë
LONG_FADE = 0.8
LONG_RATE = 32000
PEAK = 0.9  # crête de la note la plus forte
STEPS = ["C", "C", "D", "D", "E", "F", "F", "G", "G", "A", "A", "B"]

MUSICXML = """<?xml version="1.0" encoding="UTF-8"?>
<score-partwise version="3.1">
  <part-list><score-part id="P1"><part-name>Piano</part-name>
    <score-instrument id="P1-I1"><instrument-name>Piano</instrument-name></score-instrument>
    <midi-instrument id="P1-I1"><midi-channel>1</midi-channel><midi-program>1</midi-program></midi-instrument>
  </score-part></part-list>
  <part id="P1"><measure number="1">
    <attributes><divisions>1</divisions><time><beats>1</beats><beat-type>4</beat-type></time>
      <clef><sign>{clef}</sign><line>{line}</line></clef></attributes>
    <direction placement="above"><direction-type><dynamics><mf/></dynamics></direction-type>
      <sound dynamics="80" tempo="{tempo}"/></direction>
    <note><pitch><step>{step}</step>{alter}<octave>{octave}</octave></pitch>
      <duration>1</duration><type>quarter</type></note>
  </measure></part>
</score-partwise>
"""


def musicxml(midi: int, tempo: int) -> str:
    step = STEPS[midi % 12]
    alter = "<alter>1</alter>" if STEPS[midi % 12] == STEPS[(midi - 1) % 12] else ""
    clef = ("G", 2) if midi >= 60 else ("F", 4)
    return MUSICXML.format(step=step, alter=alter, octave=midi // 12 - 1, tempo=tempo,
                           clef=clef[0], line=clef[1])


def render(midis: list[int], tempo: int, image: str, mscore: str | None, work: str):
    """Un seul lancement de MuseScore pour toutes les notes (fichier de travaux)."""
    jobs = []
    for midi in midis:
        with open(os.path.join(work, f"n{midi}.musicxml"), "w") as f:
            f.write(musicxml(midi, tempo))
        jobs.append({"in": f"n{midi}.musicxml", "out": f"n{midi}.wav"})
    with open(os.path.join(work, "job.json"), "w") as f:
        json.dump(jobs, f)
    cmd = ["docker", "run", "--rm", "--user", f"{os.getuid()}:{os.getgid()}",
           "-e", "HOME=/tmp", "-e", "QT_QPA_PLATFORM=offscreen",
           "-v", f"{work}:/w", "-w", "/w", "--entrypoint", "mscore3", image, "-j", "job.json"]
    env = None
    if mscore:
        cmd, env = [mscore, "-j", "job.json"], {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=work, env=env)
    missing = [m for m in midis if not os.path.exists(os.path.join(work, f"n{m}.wav"))]
    if result.returncode != 0 or missing:
        sys.exit(f"MuseScore a échoué (notes manquantes : {missing})\n{result.stdout[-2000:]}"
                 f"{result.stderr[-2000:]}")


def load_mono(path: str) -> tuple[list[float], int]:
    with wave.open(path) as w:
        if w.getsampwidth() != 2:
            sys.exit(f"{path} : WAV 16 bits attendu")
        channels, rate = w.getnchannels(), w.getframerate()
        data = array.array("h", w.readframes(w.getnframes()))
    if sys.byteorder == "big":
        data.byteswap()
    mono = [sum(data[i:i + channels]) / channels / 32768 for i in range(0, len(data), channels)]
    return mono, rate


def resample(samples: list[float], rate: int, target: int) -> list[float]:
    """Change la fréquence d'échantillonnage (sinus cardinal fenêtré, 32 points)."""
    half, cut = 16, 0.95 * min(1.0, target / rate)
    phases = target // math.gcd(rate, target)
    kernels = []
    for phase in range(phases):
        shift = (phase * rate / target) % 1.0
        kernel = []
        for k in range(1 - half, half + 1):
            x = k - shift
            window = 0.5 + 0.5 * math.cos(math.pi * x / half) if abs(x) < half else 0.0
            kernel.append(window * (cut if x == 0 else math.sin(math.pi * cut * x)
                                    / (math.pi * x)))
        kernels.append(kernel)
    padded = [0.0] * (half - 1) + samples + [0.0] * (half + 1)
    return [sum(map(operator.mul, padded[at:at + 2 * half], kernels[n % phases]))
            for n in range(len(samples) * target // rate)
            for at in (n * rate // target,)]


def shape(samples: list[float], rate: int, length: float, fade_time: float) -> list[float]:
    """Coupe le silence initial, garde ``length`` secondes, fondu de sortie."""
    threshold = 0.002
    start = next((i for i, s in enumerate(samples) if abs(s) > threshold), 0)
    start = max(0, start - int(rate * 0.002))
    out = samples[start:start + int(rate * length)]
    fade = int(rate * fade_time)
    n = len(out)
    for i in range(max(0, n - fade), n):
        x = (n - i) / fade
        out[i] *= x * x
    return out


def write(path: str, samples: list[float], rate: int, scale: float):
    data = array.array("h", (max(-32767, min(32767, int(s * scale * 32767))) for s in samples))
    if sys.byteorder == "big":
        data.byteswap()
    tmp = path + ".tmp"
    with wave.open(tmp, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(data.tobytes())
    os.replace(tmp, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--image", default="omr-server:dev", help="image Docker avec mscore3")
    parser.add_argument("--mscore", help="commande MuseScore locale, à la place de Docker")
    parser.add_argument("--long", action="store_true", help="notes longues de assets/piano")
    args = parser.parse_args()
    if not shutil.which(args.mscore or "docker"):
        sys.exit(f"{args.mscore or 'docker'} introuvable")

    if args.long:
        midis, out, tempo = list(SAMPLED), LONG_OUT, 8  # une noire : 7,5 s
    else:
        # Mêmes notes que tools/gen_sounds.py : notes naturelles sur 3 octaves.
        naturals = [n.midi for clef in CLEFS for n in note_range(clef, 3)]
        # Toutes les touches (noires comprises, pour les dièses et les bémols), avec un
        # demi-ton de marge : mi bémol sous la note la plus grave, sol dièse au-dessus.
        midis, out, tempo = list(range(min(naturals) - 1, max(naturals) + 2)), OUT, 40
    os.makedirs(out, exist_ok=True)

    def length(midi):
        if not args.long:
            return LENGTH
        low, high = LONG_LENGTH
        return low + (high - low) * (midi - midis[0]) / (midis[-1] - midis[0])

    with tempfile.TemporaryDirectory() as work:
        render(midis, tempo, args.image, args.mscore, work)
        shaped = {}
        for midi in midis:
            samples, rate = load_mono(os.path.join(work, f"n{midi}.wav"))
            fade = min(LONG_FADE, length(midi) / 2) if args.long else FADE
            samples = shape(samples, rate, length(midi), fade)
            if args.long:
                samples, rate = resample(samples, rate, LONG_RATE), LONG_RATE
            shaped[midi] = (samples, rate)
    loudest = max(max(abs(s) for s in samples) for samples, _ in shaped.values())
    scale = PEAK / max(loudest, 1e-9)
    for midi, (samples, rate) in shaped.items():
        write(os.path.join(out, f"note_{midi}.wav"), samples, rate, scale)
    print(f"{len(midis)} notes MuseScore dans {out}")


if __name__ == "__main__":
    main()
