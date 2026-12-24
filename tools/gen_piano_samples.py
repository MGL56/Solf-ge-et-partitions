"""Remplace les notes de assets/sounds par le piano de MuseScore.

Chaque note est rendue par MuseScore 3 avec la banque MuseScore_General
(licence MIT), celle qui sert à l'audio des partitions sur le serveur. Le
rendu se fait dans l'image Docker du serveur OMR, qui contient déjà les deux :

    docker build -t omr-server:dev omr_server     # si l'image n'existe pas
    python3 tools/gen_piano_samples.py [--image omr-server:dev]

Les WAV obtenus sont ramenés en mono, débarrassés du silence initial,
raccourcis avec un fondu de sortie et normalisés ensemble (l'équilibre entre
graves et aigus du piano est conservé).
"""
from __future__ import annotations

import argparse
import array
import json
import os
import shutil
import subprocess
import sys
import tempfile
import wave

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from solfege.core.notes import CLEFS, note_range  # noqa: E402

OUT = os.path.join(ROOT, "assets", "sounds")
LENGTH = 1.6  # secondes gardées
FADE = 0.35  # fondu de sortie (secondes)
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
      <sound dynamics="80" tempo="40"/></direction>
    <note><pitch><step>{step}</step>{alter}<octave>{octave}</octave></pitch>
      <duration>1</duration><type>quarter</type></note>
  </measure></part>
</score-partwise>
"""


def musicxml(midi: int) -> str:
    step = STEPS[midi % 12]
    alter = "<alter>1</alter>" if STEPS[midi % 12] == STEPS[(midi - 1) % 12] else ""
    clef = ("G", 2) if midi >= 60 else ("F", 4)
    return MUSICXML.format(step=step, alter=alter, octave=midi // 12 - 1,
                           clef=clef[0], line=clef[1])


def render(midis: list[int], image: str, work: str):
    """Un seul lancement de MuseScore pour toutes les notes (fichier de travaux)."""
    jobs = []
    for midi in midis:
        with open(os.path.join(work, f"n{midi}.musicxml"), "w") as f:
            f.write(musicxml(midi))
        jobs.append({"in": f"n{midi}.musicxml", "out": f"n{midi}.wav"})
    with open(os.path.join(work, "job.json"), "w") as f:
        json.dump(jobs, f)
    cmd = ["docker", "run", "--rm", "--user", f"{os.getuid()}:{os.getgid()}",
           "-e", "HOME=/tmp", "-e", "QT_QPA_PLATFORM=offscreen",
           "-v", f"{work}:/w", "-w", "/w", "--entrypoint", "mscore3", image, "-j", "job.json"]
    result = subprocess.run(cmd, capture_output=True, text=True)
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


def shape(samples: list[float], rate: int) -> list[float]:
    """Coupe le silence initial, garde LENGTH secondes, fondu de sortie."""
    threshold = 0.002
    start = next((i for i, s in enumerate(samples) if abs(s) > threshold), 0)
    start = max(0, start - int(rate * 0.002))
    out = samples[start:start + int(rate * LENGTH)]
    fade = int(rate * FADE)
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
    args = parser.parse_args()
    if not shutil.which("docker"):
        sys.exit("docker introuvable")

    # Mêmes notes que tools/gen_sounds.py : notes naturelles sur 3 octaves.
    naturals = [n.midi for clef in CLEFS for n in note_range(clef, 3)]
    # Toutes les touches (noires comprises, pour les dièses et les bémols), avec un
    # demi-ton de marge : mi bémol sous la note la plus grave, sol dièse au-dessus.
    midis = list(range(min(naturals) - 1, max(naturals) + 2))
    with tempfile.TemporaryDirectory() as work:
        render(midis, args.image, work)
        shaped = {}
        for midi in midis:
            samples, rate = load_mono(os.path.join(work, f"n{midi}.wav"))
            shaped[midi] = (shape(samples, rate), rate)
    loudest = max(max(abs(s) for s in samples) for samples, _ in shaped.values())
    scale = PEAK / max(loudest, 1e-9)
    for midi, (samples, rate) in shaped.items():
        write(os.path.join(OUT, f"note_{midi}.wav"), samples, rate, scale)
    print(f"{len(midis)} notes MuseScore dans {OUT}")


if __name__ == "__main__":
    main()
