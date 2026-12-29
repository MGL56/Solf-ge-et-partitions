"""Captures d'écran de l'appli pour le README et la présentation (docs/presentation/).

Lance l'appli dans une fenêtre virtuelle (Xvfb) au format téléphone (412×860, comme
les captures existantes), avec une base de données neuve : seuls les exemples de
assets/examples/ sont présents. Chaque argument NOM=ECRAN[:ARG] produit NOM.png.

    .venv/bin/python tools/screenshots.py ecran10=library ecran11=score:1
    .venv/bin/python tools/screenshots.py --out /tmp/x --list   # écrans disponibles

ECRAN est le nom d'un écran du ScreenManager (home, library, stats, plan, help...).
``score:N`` ouvre la partition d'identifiant N de la bibliothèque (1 = premier exemple).

``language`` est le choix de la langue du premier lancement ; ``--lang de`` met l'appli dans une
autre langue.

Avec ``--demo``, la base contient un suivi d'exemple (``tools/demo_data.py``), et des écrans
en situation sont disponibles : ``exercise:chrono`` (defile, survie, ecriture, accords),
``setup:timed``, ``results``, ``stats:solfege:0.5`` (onglet, défilé à moitié), ``plan:piece``,
``lesson:ID``, ``daily:piano`` (séance du jour), ``notebook``, ``choice`` (écouter ou apprendre),
``tour:1`` (visite guidée, étape 1), ``passage``, ``score:1`` (morceaux de l'exemple). Pour un autre, ajouter un cas dans ``show``.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_OUT = os.path.join(ROOT, "docs", "presentation")


def _parse():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("shots", nargs="*", help="NOM=ECRAN[:ARG], ex. ecran10=library")
    p.add_argument("--out", default=DEFAULT_OUT, help="dossier de sortie (défaut : docs/presentation)")
    p.add_argument("--size", default="412x860", help="taille de la fenêtre (défaut 412x860)")
    p.add_argument("--delay", type=float, default=2.5, help="attente avant chaque capture (s)")
    p.add_argument("--demo", action="store_true", help="suivi d'exemple et écrans en situation")
    p.add_argument("--dark", action="store_true", help="mode sombre")
    p.add_argument("--lang", default="fr", help="langue de l'appli : fr, en, de, it, es")
    p.add_argument("--list", action="store_true", help="liste les écrans disponibles")
    return p.parse_args()


def main():
    args = _parse()
    # Hors d'un serveur X : on se relance dans Xvfb.
    if not os.environ.get("_SCREENSHOTS_CHILD"):
        if not shutil.which("xvfb-run"):
            sys.exit("xvfb-run introuvable (sudo apt install xvfb)")
        env = dict(os.environ, _SCREENSHOTS_CHILD="1")
        env.setdefault("SDL_AUDIODRIVER", "dummy")  # pas de carte son sur un serveur
        env.setdefault("SOLFEGE_DATA_DIR", tempfile.mkdtemp(prefix="solfege-shots-"))
        cmd = ["xvfb-run", "-a", "-s", "-screen 0 1600x1600x24", sys.executable, *sys.argv]
        sys.exit(subprocess.call(cmd, env=env))

    shots = []
    for item in args.shots:
        name, _, target = item.partition("=")
        if not target:
            sys.exit(f"argument invalide : {item!r} (attendu NOM=ECRAN[:ARG])")
        screen, _, arg = target.partition(":")
        shots.append((name, screen, arg))
    if not shots and not args.list:
        sys.exit("rien à capturer (voir --help)")
    os.makedirs(args.out, exist_ok=True)

    width, height = args.size.split("x")
    os.environ["KIVY_NO_ARGS"] = "1"  # nos options ne sont pas celles de Kivy
    from kivy.config import Config
    Config.set("graphics", "width", width)
    Config.set("graphics", "height", height)
    Config.set("graphics", "resizable", "0")
    sys.path.insert(0, ROOT)
    os.chdir(ROOT)
    import runpy
    # Réglages lus par main.py au démarrage
    from solfege.core.storage import Storage
    storage = Storage(os.path.join(os.environ["SOLFEGE_DATA_DIR"], "solfege.db"))
    storage.set("setting_dark", args.dark)
    if not any(screen == "language" for _, screen, _ in shots):  # sinon, premier lancement
        storage.set("setting_language", args.lang)
    storage.close()
    os.environ["LC_ALL"] = args.lang
    app_cls = runpy.run_path(os.path.join(ROOT, "main.py"), run_name="screenshots")["PianoNotesApp"]
    import demo_data
    from kivy.clock import Clock
    from kivy.core.window import Window

    class ShotApp(app_cls):
        def on_start(self):
            super().on_start()
            if args.list:
                print("Écrans :", ", ".join(self.sm.screen_names))
                print("Partitions :", ", ".join(f"{r['id']}={r['title']}" for r in self.library.scores()))
                Clock.schedule_once(lambda *_: self.stop(), 0)
                return
            self._queue = list(shots)
            if args.demo:
                demo_data.fill(self)
            Clock.schedule_once(self._next, 1.0)

        def _show(self, screen, arg):
            if args.demo:
                ready = demo_data.show(self, screen, arg)
                if ready is not False:
                    return ready
            if screen == "score":
                self.sm.current = "score"
                self.sm.get_screen("score").open(int(arg or 1))
            else:
                self.sm.current = screen

        def _next(self, *_):
            if not self._queue:
                self.stop()
                return
            name, screen, arg = self._queue[0]
            ready = self._show(screen, arg)
            if not ready:
                Clock.schedule_once(self._capture, args.delay)
                return

            def act(*_):  # action juste avant la capture (réponses, défilement…)
                if ready() is demo_data.WAIT:  # compte à rebours pas encore terminé
                    Clock.schedule_once(act, 0.3)
                else:
                    Clock.schedule_once(self._capture, 0.15)
            Clock.schedule_once(act, args.delay)

        def _capture(self, *_):
            name = self._queue.pop(0)[0]
            # Window.screenshot ajoute un numéro au nom : on renomme ensuite.
            tmp = Window.screenshot(os.path.join(args.out, f".{name}.png"))
            final = os.path.join(args.out, f"{name}.png")
            os.replace(tmp, final)
            print("capture :", final)
            Clock.schedule_once(self._next, 0)

    ShotApp().run()


if __name__ == "__main__":
    main()
