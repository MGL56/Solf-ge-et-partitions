"""Son d'une partition fabriqué sur l'appareil."""
import os
import wave
from array import array

import pytest

from solfege.core import musicxml, phone_sound, playback
from solfege.core.audio_sync import AudioSync
from solfege.core.phone_sound import Cancelled, PhoneSounds, Piano

ROOT = os.path.join(os.path.dirname(__file__), "..")
PIANO = os.path.join(ROOT, "assets", "piano")
FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "sample_piano.musicxml")


@pytest.fixture
def timeline():
    return playback.build_timeline(musicxml.load(FIXTURE))


def _samples(path):
    with wave.open(str(path)) as w:
        return array("h", w.readframes(w.getnframes())), w.getframerate()


def _simple(*notes, duration=2.0):
    """Chronologie faite de ``(début, fin, touche)``."""
    t = playback.Timeline(order=[0], occurrence_start=[0.0], duration=duration, base_tempo=60.0)
    t.events = [playback.NoteEvent(a, b, midi, i, 0) for i, (a, b, midi) in enumerate(notes)]
    t.index()
    return t


def _pitch(samples, rate, midi):
    """Force de la fréquence de ``midi`` (algorithme de Goertzel)."""
    import math
    w = 2 * math.pi * 440 * 2 ** ((midi - 69) / 12) / rate
    a = b = 0.0
    for x in samples:
        a, b = x + 2 * math.cos(w) * a - b, a
    return a * a + b * b - 2 * math.cos(w) * a * b


def test_all_piano_keys_have_the_right_pitch():
    piano = Piano(PIANO)
    for midi in (33, 34, 35, 60, 61, 62, 63, 90):
        samples = piano.note(midi)[3200:16000]
        near = {m: _pitch(samples, piano.rate, m) for m in range(midi - 2, midi + 3)}
        assert max(near, key=near.get) == midi
    assert piano.note(21) and piano.note(108)


def test_mix_equals_a_plain_sum():
    piano = Piano(PIANO)
    frames = 8000
    pieces = [(offset, piano.held(midi, 0.1)[:4 * (frames - offset)])
              for offset, midi in ((0, 60), (0, 61), (777, 40), (5000, 90))]
    expected = [0] * frames
    for offset, data in pieces:
        for i, x in enumerate(array("i", data)):
            expected[offset + i] += x
    mixed = array("i", phone_sound._mix(pieces, frames).to_bytes(4 * frames, "little"))
    # Retenues : bien moins que 1 << SHIFT, donc moins d'une unité en 16 bits.
    assert max(abs(a - b) for a, b in zip(mixed, expected)) <= len(pieces)


def test_notes_start_and_stop_on_time(tmp_path):
    path = tmp_path / "a.wav"
    phone_sound.render(_simple((0.7, 1.2, 60)), 60, Piano(PIANO), str(path))
    samples, rate = _samples(path)
    loud = [i / rate for i, x in enumerate(samples) if abs(x) > 200]
    assert loud[0] == pytest.approx(0.7, abs=0.01)
    assert 1.2 < loud[-1] < 1.2 + phone_sound.RELEASE
    assert len(samples) / rate == pytest.approx(2.0 + phone_sound.TAIL, abs=0.01)


def test_tempo_changes_length_and_cursor_follows(timeline, tmp_path):
    path = tmp_path / "a.wav"
    tempo = timeline.base_tempo * 2
    phone_sound.render(timeline, tempo, Piano(PIANO), str(path))
    samples, rate = _samples(path)
    assert len(samples) / rate == pytest.approx(
        timeline.duration / 2 + phone_sound.TAIL, abs=0.01)
    sync = AudioSync(timeline, phone_sound.measure_starts(timeline, tempo), len(samples) / rate)
    assert sync.tempo_ratio == pytest.approx(2, rel=0.01)
    middle = timeline.duration / 2
    assert sync.to_audio(middle) == pytest.approx(middle / 2, abs=0.01)


def test_loud_chords_do_not_saturate(tmp_path):
    path = tmp_path / "a.wav"
    phone_sound.render(_simple(*((0.0, 1.0, m) for m in range(40, 90, 2))), 60,
                       Piano(PIANO), str(path))
    samples, _rate = _samples(path)
    assert 0.8 * phone_sound.PEAK * 32767 < max(map(abs, samples)) <= phone_sound.PEAK * 32767 + 1


def test_same_note_in_two_voices_is_played_once():
    assert phone_sound._notes(_simple((0.0, 0.5, 60), (0.0, 1.0, 60)), 1.0) == [
        (0.0, 60, 1.0, 1.0)]


def test_cancelled_render_leaves_nothing(timeline, tmp_path):
    with pytest.raises(Cancelled):
        phone_sound.render(timeline, 90, Piano(PIANO), str(tmp_path / "a.wav"), lambda: True)
    assert os.listdir(tmp_path) == []


def test_files_are_found_again_and_old_ones_removed(timeline, tmp_path, monkeypatch):
    monkeypatch.setattr(phone_sound, "KEPT_FILES", 2)
    sounds = PhoneSounds(str(tmp_path / "audio"), PIANO)
    version = ("score.mxl", 1)
    for n, tempo in enumerate((200, 210, 220)):
        path = sounds.make(1, version, tempo, timeline)
        os.utime(path, (n + 1, n + 1))
    sounds._prune(path)
    assert sounds.find(1, version, 220) == path
    assert sounds.find(1, version, 200) is None
    assert sounds.find(1, ("score.mxl", 2), 220) is None  # partition corrigée
