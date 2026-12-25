"""Sauvegarde : contenu, restauration, reprise après interruption, règles Android."""
import json
import os
import shutil
import xml.etree.ElementTree as ET
import zipfile
from types import SimpleNamespace

import pytest

import p4a_hook
from solfege.core import backup
from solfege.core.library import Library
from solfege.core.storage import Storage

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "sample_piano.musicxml")


def phone(path):
    """Données d'un téléphone : une partition avec son, un PDF en cours, des réglages."""
    os.makedirs(path)
    storage = Storage(os.path.join(path, "solfege.db"))
    library = Library(storage, os.path.join(path, "scores"))
    score_id = library.import_musicxml(FIXTURE, "Ma pièce")
    os.makedirs(os.path.join(library.folder(score_id), "audio"))
    with open(os.path.join(library.folder(score_id), "audio", "80.ogg"), "wb") as f:
        f.write(b"son")
    library.update(score_id, has_audio=1, audio_status="ready")
    pdf = os.path.join(path, "x.pdf")
    with open(pdf, "wb") as f:
        f.write(b"%PDF-1.4")
    library.add_pdf(pdf, "En cours")
    storage.set("setting_naming", "english")
    storage.set("setting_omr_token", "jeton-tres-secret")
    storage.close()
    return str(path)


@pytest.fixture
def old(tmp_path):
    return phone(tmp_path / "ancien")


def export(data_dir, tmp_path):
    dest = str(tmp_path / "s.zip")
    backup.create(data_dir, dest)
    return dest


def titles(data_dir):
    storage = Storage(os.path.join(data_dir, "solfege.db"))
    try:
        return [r[0] for r in storage.db.execute("SELECT title FROM scores")]
    finally:
        storage.close()


def test_backup_holds_data_but_no_secret_sound_or_pdf(old, tmp_path):
    with zipfile.ZipFile(export(old, tmp_path)) as z:
        assert sorted(z.namelist()) == ["sauvegarde.json", "scores/1/score.musicxml", "solfege.db"]
        assert b"jeton-tres-secret" not in z.read("solfege.db")
    assert sorted(os.listdir(tmp_path)) == ["ancien", "s.zip"]  # pas de fichier temporaire


def test_restore_replaces_data_after_confirmation_and_keeps_the_server(old, tmp_path):
    new = str(tmp_path / "neuf")
    os.makedirs(new)
    storage = Storage(os.path.join(new, "solfege.db"))
    Library(storage, os.path.join(new, "scores")).import_musicxml(FIXTURE, "Autre")
    storage.set("setting_omr_token", "jeton-du-neuf")
    storage.close()

    info = backup.prepare_restore(new, export(old, tmp_path))
    assert info["scores"] == 1 and info["sessions"] == 0
    assert not backup.apply_pending(new) and titles(new) == ["Autre"]  # pas confirmée

    backup.prepare_restore(new, export(old, tmp_path))
    backup.confirm_restore(new)
    assert backup.restore_at_startup(new)
    storage = Storage(os.path.join(new, "solfege.db"))
    library = Library(storage, os.path.join(new, "scores"))
    row, = library.scores()
    assert row["title"] == "Ma pièce" and not row["has_audio"]
    assert library.load(row).measure_count == 3
    assert storage.get("setting_naming") == "english"
    assert storage.get("setting_omr_token") == "jeton-du-neuf"
    storage.close()
    assert sorted(os.listdir(new)) == ["scores", "solfege.db"]
    assert not backup.restore_at_startup(new)


@pytest.mark.parametrize("done", [1, 2])
def test_interrupted_restore_resumes(old, tmp_path, monkeypatch, done):
    new = phone(tmp_path / "neuf")
    backup.prepare_restore(new, export(old, tmp_path))
    backup.confirm_restore(new)
    real, calls = os.replace, []

    def replace(src, dst):
        if len(calls) == done:
            raise KeyboardInterrupt
        calls.append(src)
        real(src, dst)

    monkeypatch.setattr(backup.os, "replace", replace)
    with pytest.raises(KeyboardInterrupt):
        backup.apply_pending(new)
    monkeypatch.undo()
    assert backup.apply_pending(new)
    assert titles(new) == ["Ma pièce"]
    assert os.path.exists(os.path.join(new, "scores", "1", "score.musicxml"))


def test_new_install_takes_back_the_automatic_backup(old, tmp_path):
    assert backup.refresh_auto(old) and not backup.refresh_auto(old)  # rien n'a changé
    storage = Storage(os.path.join(old, "solfege.db"))
    storage.set("setting_naming", "latin")
    storage.close()
    assert backup.refresh_auto(old)
    new = str(tmp_path / "neuf")
    shutil.copytree(os.path.join(old, "backup"), os.path.join(new, "backup"))
    assert backup.restore_at_startup(new) and titles(new) == ["Ma pièce"]
    assert not backup.restore_at_startup(old)  # données présentes : on n'y touche pas


def test_score_without_its_file_does_not_block_the_rest(old, tmp_path):
    os.remove(os.path.join(old, "scores", "1", "score.musicxml"))
    assert backup.prepare_restore(old, export(old, tmp_path))["scores"] == 0


def test_unusable_files_are_refused_and_change_nothing(old, tmp_path):
    good = export(old, tmp_path)
    with open(good, "rb") as f:
        data = f.read()
    bad = {"vide": b"", "texte": b"bonjour", "coupe": data[:len(data) // 2],
           "abime": data[:300] + bytes(200) + data[500:]}
    for name, content in bad.items():
        (tmp_path / name).write_bytes(content)
    for name, manifest, base in (("recent", {"format": 99}, b""), ("liste", [], b""),
                                 ("pas-une-base", {"format": 1}, b"abc" * 500)):
        with zipfile.ZipFile(tmp_path / name, "w") as z:
            z.writestr("sauvegarde.json", json.dumps(manifest))
            z.writestr("solfege.db", base)
    for name in (*bad, "recent", "liste", "pas-une-base"):
        with pytest.raises(backup.BackupError):
            backup.prepare_restore(old, str(tmp_path / name))
        assert not os.path.exists(os.path.join(old, "restore"))
    assert "Ma pièce" in titles(old)


def test_files_outside_the_scores_are_ignored(old, tmp_path):
    path = export(old, tmp_path)
    with zipfile.ZipFile(path, "a") as z:
        z.writestr("../dehors.txt", "x")
        z.writestr("scores/1/../../main.py", "x")
    backup.prepare_restore(old, path)
    found = [n for _d, _s, names in os.walk(os.path.join(old, "restore")) for n in names]
    assert sorted(found) == ["score.musicxml", "solfege.db"]
    assert not os.path.exists(os.path.join(old, "dehors.txt"))


def test_android_backs_up_only_the_automatic_file(tmp_path):
    main = tmp_path / "src" / "main"
    main.mkdir(parents=True)
    (main / "AndroidManifest.xml").write_text(
        '<manifest xmlns:android="http://schemas.android.com/apk/res/android">'
        '<application android:allowBackup="True" ></application></manifest>')
    (tmp_path / "build.gradle").write_text("jniLibs {\n}")
    p4a_hook.after_apk_build(SimpleNamespace(_dist=SimpleNamespace(dist_dir=str(tmp_path))))
    ns = "{http://schemas.android.com/apk/res/android}"
    attributes = ET.parse(main / "AndroidManifest.xml").find("application").attrib
    for key in ("dataExtractionRules", "fullBackupContent"):
        rules = ET.parse(main / "res" / (attributes[ns + key].lstrip("@") + ".xml"))
        paths = {e.get("path") for e in rules.iter("include")}
        assert paths == {os.path.relpath(backup.auto_path("/d"), "/d")}
