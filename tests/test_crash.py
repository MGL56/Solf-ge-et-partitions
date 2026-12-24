"""Rapport d'erreur : ce qui est gardé, et ce qui ne doit pas l'être."""
import sys
import threading

from solfege.core import crash


def test_errors_of_all_threads_are_kept_and_still_reported(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(sys, "excepthook", lambda *a: seen.append("main"))
    monkeypatch.setattr(threading, "excepthook", lambda a: seen.append("fil"))
    log = crash.CrashLog(str(tmp_path), lambda: "0.6.0 · écran home")
    log.install()
    assert log.pending() is None
    try:
        raise ValueError("aïe")
    except ValueError:
        sys.excepthook(*sys.exc_info())
    text = crash.as_text(log.pending())
    assert "Arrêt de l'appli" in text and "0.6.0 · écran home" in text
    assert "ValueError: aïe" in text and "test_crash.py" in text

    thread = threading.Thread(target=lambda: 1 / 0)
    thread.start()
    thread.join()
    assert "arrière-plan" in crash.as_text(log.pending())
    assert "ZeroDivisionError" in log.pending()["trace"]
    assert seen == ["main", "fil"]
    log.clear()
    assert log.pending() is None


def test_normal_exit_is_ignored_and_a_broken_context_is_not_fatal(tmp_path):
    log = crash.CrashLog(str(tmp_path), lambda: 1 / 0)
    log.record(KeyboardInterrupt, KeyboardInterrupt(), None, fatal=True)
    assert log.pending() is None
    log.record(ValueError, ValueError("x" * 20000), None, fatal=True)
    report = log.pending()
    assert "indisponible" in report["context"] and len(report["trace"]) <= crash.MAX_TRACE
    (tmp_path / crash.FILE).write_text("{abîmé")
    assert log.pending() is None
