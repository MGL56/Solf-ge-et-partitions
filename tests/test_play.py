"""Version Play Store : sans mode test, contrôlée avant l'envoi à Google."""
import importlib
import io
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import check_play  # noqa: E402

from solfege.core import edition, i18n  # noqa: E402


def elf(align):
    header = b"\x7fELF\x02" + bytes(27) + struct.pack("<Q", 64) + bytes(14) + struct.pack("<HH", 56, 1)
    header = header.ljust(64, b"\0")
    return header + struct.pack("<I", 1) + bytes(44) + struct.pack("<Q", align)


def bundle(path, align=0x4000, modules=("main.pyc",)):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name in modules:
            tar.addfile(tarfile.TarInfo("./" + name))
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("base/assets/private.tar", buf.getvalue())
        z.writestr("base/lib/arm64-v8a/liba.so", elf(align))
    return path


def test_play_file_is_checked(tmp_path):
    path = tmp_path / "a.aab"
    assert check_play.problems(bundle(path)) == []
    assert "16 Ko" in check_play.problems(bundle(path, align=0x1000))[0]
    assert "mode test" in check_play.problems(
        bundle(path, modules=("main.pyc", "solfege/core/dev_code.pyc")))[0]
    assert "inattendu" in check_play.problems(bundle(path, modules=()))[0]


def test_app_works_without_the_test_mode(tmp_path):
    """compile.sh retire ces fichiers : rien d'autre ne doit les importer au chargement."""
    compile_sh = (ROOT / ".github/android/compile.sh").read_text(encoding="utf-8")
    removed = re.search(r"^ +rm (launcher.*)$", compile_sh, re.M)[1].split()
    assert {f.removesuffix(".py") for f in removed} == set(check_play.FORBIDDEN)
    shutil.copytree(ROOT / "solfege", tmp_path / "solfege")
    shutil.copy(ROOT / "main.py", tmp_path)
    for name in removed:
        (tmp_path / name).unlink(missing_ok=True)
    pattern = re.compile(r"^(from|import) .*\b(dev_code|dev_card|launcher)\b", re.M)
    for path in [tmp_path / "main.py", *(tmp_path / "solfege").rglob("*.py")]:
        assert not pattern.search(path.read_text(encoding="utf-8")), path
    out = subprocess.run(
        [sys.executable, "-c",
         "from solfege.core import edition; print(edition.dev_code(), edition.play_store())"],
        cwd=tmp_path, capture_output=True, text=True,
        env={"ANDROID_PRIVATE": "/x", "ANDROID_ARGUMENT": "/x"})
    assert out.stdout.strip() == "None True", out.stderr
    assert not edition.play_store()


@pytest.fixture
def hook(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT))
    return importlib.import_module("p4a_hook")


@pytest.mark.parametrize("app_id", [None, "org.solfege.pianauta"])
def test_play_app_has_its_own_id(hook, tmp_path, monkeypatch, app_id):
    gradle = tmp_path / "build.gradle"
    gradle.write_text("namespace 'x'\ndefaultConfig {\n}\njniLibs {\n}\n")
    monkeypatch.delenv("PLAY_APP_ID", raising=False)
    if app_id:
        monkeypatch.setenv("PLAY_APP_ID", app_id)
    hook._patch_gradle(tmp_path)
    hook._patch_gradle(tmp_path)
    assert gradle.read_text().count("applicationId") == (1 if app_id else 0)


def test_privacy_policy_is_published():
    page = (ROOT / "docs/confidentialite/index.html").read_text(encoding="utf-8")
    assert edition.PRIVACY_URL.endswith("/confidentialite/")
    for language in i18n.LANGUAGES:
        anchor = edition.privacy_url(language).partition("#")[2]
        assert not anchor or f'id="{anchor}"' in page
