"""Contenu du dépôt public : le site et homr, et rien du code de l'appli."""
import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import publish_site  # noqa: E402

PRIVACY = "confidentialite/index.html"


@pytest.fixture
def clone(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    return tmp_path


def test_only_the_site_and_homr_are_public():
    files = publish_site.content()
    tops = {name.split("/")[0] for name in files}
    assert tops <= {"README.md", ".nojekyll", "homr", *publish_site.SITE}
    assert {"homr/LICENSE.txt", "homr/LICENSE_EXCEPTION.txt", "homr/main.py"} <= set(files)
    assert all(name.startswith("homr/") for name in files if name.endswith(".py"))
    assert not [p for p in publish_site.problems(files) if PRIVACY not in p]


def test_a_link_to_the_code_repository_is_refused():
    files = {**publish_site.content(), "index.html": b"github.com/MGL56/Solf-ge-et-partitions"}
    assert "index.html : lien vers le dépôt du code" in publish_site.problems(files)


def test_the_clone_is_replaced(clone, monkeypatch, capsys):
    files = {"index.html": b"new", "homr/main.py": b"x"}
    monkeypatch.setattr(publish_site, "content", lambda: files)
    monkeypatch.setattr(publish_site, "problems", lambda _files: [])
    (clone / "old.html").write_text("old")
    assert publish_site.main([str(clone), "--check"]) == 0
    assert (clone / "old.html").exists() and not (clone / "index.html").exists()
    assert publish_site.main([str(clone)]) == 0
    assert publish_site.existing(clone) == files
    assert (clone / ".git").is_dir()
    assert publish_site.main([str(clone)]) == 0
    assert "Déjà à jour" in capsys.readouterr().out


def test_another_folder_is_refused(tmp_path):
    for folder in (tmp_path, publish_site.ROOT):
        with pytest.raises(SystemExit):
            publish_site.main([str(folder)])
