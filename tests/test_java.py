"""Détection de hauteur du micro (Java, android_src/) : compilée et testée si un JDK est là."""
import os
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES = [os.path.join(ROOT, "android_src", "org", "solfege", "pianonotes", f)
           for f in ("PitchDetector.java", "NoteTracker.java")]


@pytest.mark.skipif(not shutil.which("javac"), reason="pas de JDK")
def test_pitch_detection(tmp_path):
    test = os.path.join(ROOT, "tests", "java", "PitchTest.java")
    subprocess.run(["javac", "-d", str(tmp_path), *SOURCES, test], check=True)
    out = subprocess.run(["java", "-cp", str(tmp_path), "PitchTest"], capture_output=True,
                         text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    assert out.stdout.strip().endswith("OK")


@pytest.mark.skipif(not shutil.which("javac"), reason="pas de JDK")
def test_expected_notes_are_heard(tmp_path):
    """Notes et accords mélangés à partir des sons de piano de l'appli."""
    test = os.path.join(ROOT, "tests", "java", "ChordTest.java")
    detector = os.path.join(ROOT, "android_src", "org", "solfege", "pianonotes",
                            "ChordDetector.java")
    subprocess.run(["javac", "-encoding", "UTF-8", "-d", str(tmp_path), detector, test], check=True)
    out = subprocess.run(["java", "-cp", str(tmp_path), "ChordTest",
                          os.path.join(ROOT, "assets", "sounds")], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
