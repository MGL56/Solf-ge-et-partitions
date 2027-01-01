import io
import json
import os
import subprocess
import sys
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import launcher
from solfege.core import dev_code
from solfege.core.dev_code import DevCode, DevCodeError

SHA = "0123456789abcdef0123456789abcdef01234567"
FILES = {"main.py": b"print('nouveau')\n", "solfege/core/dev_code.py": b"", "assets/a.txt": b"a",
         "buildozer.spec": b"version = 1\nrequirements = kivy\n", "android_src/A.java": b"A"}


def archive(files=FILES, sha=SHA):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in {**files, "README.md": b"x"}.items():
            z.writestr("depot-main/" + name, data)
        z.comment = sha.encode()
    return buf.getvalue()


@pytest.fixture
def dev(tmp_path):
    app = tmp_path / "app"
    (app / "assets").mkdir(parents=True)
    (app / "private.version").write_text("apk1")
    (app / "assets" / "native.txt").write_text(dev_code.native_id(FILES) + "\n")
    return DevCode(str(tmp_path), str(app))


def select(dev):
    return launcher.select(dev.root, dev.app_dir)


def test_unpack_keeps_useful_files_only():
    sha, files = dev_code.unpack(archive())
    assert sha == SHA and files == FILES
    with pytest.raises(DevCodeError):
        dev_code.unpack(archive()[:50])
    with pytest.raises(DevCodeError):
        dev_code.unpack(archive({**FILES, "solfege/../../x.py": b""}))


def test_installed_code_is_launched_then_kept_once_confirmed(dev):
    assert select(dev) is None
    dev.install("main", SHA, FILES)
    code = select(dev)
    assert sorted(os.listdir(code)) == ["assets", "main.py", "solfege"]
    dev.confirm()
    assert select(dev) == code == select(dev)
    dev.remove()
    assert select(dev) is None and not os.path.exists(code)


def test_code_that_never_shows_is_dropped(dev):
    dev.install("main", SHA, FILES)
    assert select(dev)
    assert select(dev) is None
    assert dev.state["error"]
    dev.install("main", SHA, FILES)  # on peut réessayer
    assert select(dev)


def test_new_apk_wins_over_downloaded_code(dev):
    dev.install("main", SHA, FILES)
    select(dev)
    dev.confirm()
    with open(os.path.join(dev.app_dir, "private.version"), "w") as f:
        f.write("apk2")
    assert select(dev) is None and dev.state == {}


def test_branch_without_test_mode_is_refused(dev):
    files = {k: v for k, v in FILES.items() if k != "solfege/core/dev_code.py"}
    with pytest.raises(DevCodeError):
        dev.install("vieille", SHA, files)


def test_syntax_error_is_refused_and_current_code_kept(dev):
    dev.install("main", SHA, FILES)
    before = dev.state
    with pytest.raises(DevCodeError):
        dev.install("main", SHA, {**FILES, "solfege/x.py": b"def ("})
    assert dev.state == before


def test_needs_apk_only_for_native_changes(dev):
    assert not dev.needs_apk({**FILES, "main.py": b"autre"})
    assert not dev.needs_apk({**FILES, "buildozer.spec": b"version = 2\nrequirements = kivy\n"})
    assert dev.needs_apk({**FILES, "buildozer.spec": b"version = 1\nrequirements = kivy,x\n"})
    assert dev.needs_apk({**FILES, "android_src/A.java": b"B"})
    cosmetic = b"# note\nversion = 2\nicon.filename = b.png\nsource.include_exts = py\nrequirements = kivy\n"
    assert not dev.needs_apk({**FILES, "buildozer.spec": cosmetic})
    assert dev.needs_apk({**FILES, "buildozer.spec": cosmetic + b"android.permissions = CAMERA\n"})
    os.remove(os.path.join(dev.app_dir, "assets", "native.txt"))  # APK sans empreinte
    assert not dev.needs_apk({**FILES, "android_src/A.java": b"B"})


def launch(dev):
    env = {**os.environ, "ANDROID_PRIVATE": os.path.dirname(dev.root), "ANDROID_ARGUMENT": dev.app_dir}
    code = "import launcher; launcher.run(); print('apk')"
    root = os.path.dirname(os.path.abspath(launcher.__file__))
    return subprocess.run([sys.executable, "-c", code], cwd=root, env=env, capture_output=True, text=True)


def test_launcher_runs_downloaded_code_and_recovers_from_a_crash(dev):
    assert launch(dev).stdout == "apk\n"
    dev.install("main", SHA, FILES)
    assert launch(dev).stdout == "nouveau\n"
    dev.install("main", SHA, {**FILES, "main.py": b"raise RuntimeError('oups')\n"})
    assert launch(dev).returncode != 0
    assert launch(dev).stdout == "apk\n"
    assert "oups" in dev.state["error"]


def test_apk_build_is_shown_when_known(dev):
    path = os.path.join(dev.app_dir, "assets", "build.json")
    assert dev.apk_build() == {}  # APK d'avant
    for text, expected in (("[]", {}), ('{"time": 5}', {}),
                           (f'{{"time": 5, "branch": "main", "sha": "{SHA}"}}',
                            {"time": 5.0, "branch": "main", "sha": SHA})):
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        assert dev.apk_build() == expected


def test_branches_are_named_and_sorted_by_pull_request_number(monkeypatch):
    def pull(number, ref, title, state="closed", merged="2026-12-01", repo=dev_code.REPO):
        return {"number": number, "title": title, "state": state, "merged_at": merged,
                "head": {"ref": ref, "repo": repo and {"full_name": repo}}}

    pulls = [pull(100, "a", "Trois couleurs (ticket 081)", "open", None), pull(99, "d", "Copie", repo="x/y"),
             pull(98, "d", "Copie supprimée", repo=None), pull(9, "b", "Récente"), pull(8, "b", "Ancienne"),
             pull(20, "c", "Abandon (tickets 1 et 2)", merged=None), pull(7, "supprimee", "Autre")]
    names = [{"name": n} for n in ("a", "b", "c", "d", "main")]
    monkeypatch.setattr(dev_code, "_get", lambda url, timeout=0, key="": json.dumps(
        pulls if "/pulls?" in url else names).encode())
    assert dev_code.branches() == [
        ("main", "main"), ("d", "d"), ("a", "n° 100 · Trois couleurs"),
        ("c", "n° 20 · Abandon (fermée)"), ("b", "n° 9 · Récente (fusionnée)")]


def test_key_is_not_sent_past_github(monkeypatch):
    sent = []

    class Redirect(BaseHTTPRequestHandler):
        def do_GET(self):
            sent.append((self.path, self.headers.get("Authorization")))
            if self.path.startswith("/api"):
                self.send_response(302)
                self.send_header("Location", "/archive")
            else:
                self.send_response(200)
            self.end_headers()
            self.wfile.write(b"zip" if self.path == "/archive" else b"")

        def log_message(self, *_args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Redirect)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(dev_code, "API", f"http://127.0.0.1:{server.server_port}/api")
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    try:
        assert dev_code.download("a/b", "cle") == b"zip"
    finally:
        server.shutdown()
        server.server_close()
    assert sent == [("/api/zipball/refs/heads/a/b", "Bearer cle"), ("/archive", None)]


def test_running_code_and_latest_commit(dev, monkeypatch):
    assert dev.running() == ("", "")
    with open(os.path.join(dev.app_dir, dev_code.BUILD_FILE), "w") as f:
        json.dump({"time": 1, "branch": "main", "sha": "abc"}, f)
    assert dev.running() == ("main", "abc")
    dev.install("essai", SHA, FILES)
    assert dev.running() == ("essai", SHA)
    monkeypatch.setattr(dev_code, "_get", lambda url, timeout=0, key="": json.dumps({"object": {"sha": SHA}}))
    assert dev_code.latest("a/b") == SHA
    monkeypatch.setattr(dev_code, "_get", lambda url, timeout=0, key="": b"[]")
    with pytest.raises(DevCodeError):
        dev_code.latest("main")
