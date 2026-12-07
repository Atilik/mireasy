"""Tests for the package entry points: imports, `python -m mireasy`, and the shell."""
import os
import shutil
import subprocess
import sys

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ── package imports ─────────────────────────────────────────

def test_package_exports():
    # Regression: DOCUMENTATION's `from mireasy import ...` used to fail
    # (no __init__.py)
    from mireasy import Stimulus, Session, Participant
    import mireasy.mireasy as core
    assert Stimulus is core.Stimulus
    assert Session is core.Session
    assert Participant is core.Participant


def test_package_unknown_attribute_raises():
    import mireasy
    with pytest.raises(AttributeError):
        mireasy.NotAThing


def test_submodule_import_is_lightweight():
    # Lazy exports: importing a light submodule must not drag in the ML stack
    code = ("import sys, mireasy, mireasy.dsp; "
            "print('torch' in sys.modules, 'essentia' in sys.modules)")
    r = subprocess.run([sys.executable, "-c", code], cwd=REPO,
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    assert r.stdout.strip().endswith("False False")


# ── main() ──────────────────────────────────────────────────

@pytest.fixture
def run_main(monkeypatch):
    """Run mireasy's CLI main() with the terminal clear and the interactive
    console replaced by recorders. Returns (exit_code, namespace, events)."""
    import mireasy.mireasy as core
    captured = {}
    events = []

    def fake_clear():
        events.append("clear")
        print("<<CLEAR>>")

    def fake_interact(banner=None, local=None, **kw):
        events.append("interact")
        captured["ns"] = local

    monkeypatch.setattr(core, "clear", fake_clear)
    monkeypatch.setattr("code.interact", fake_interact)

    def _run(args):
        rc = core.main(args)
        return rc, captured.get("ns"), events
    return _run


def test_main_without_args_prints_usage(run_main, capsys):
    rc, ns, events = run_main([])
    assert rc == 1
    out = capsys.readouterr().out
    assert "Usage: mireasy" in out and "--demo" in out
    assert events == []                        # nothing loaded, no shell
    assert run_main(["--help"])[0] == 1


def test_junk_subfolders_do_not_turn_a_session_into_a_participant(session_folder):
    # Regression: the installed demo folder gained a __pycache__
    # subfolder and loaded as a participant with one empty session. __MACOSX
    # (zip archives) is the same trap for users' own folders.
    from mireasy.mireasy import Session, mireasy as load
    for junk in ("__pycache__", "__MACOSX", ".ipynb_checkpoints"):
        os.makedirs(os.path.join(session_folder, junk), exist_ok=True)
    obj = load(session_folder)
    assert isinstance(obj, Session) and len(obj) > 0


def test_main_demo_opens_the_bundled_samples(run_main, capsys):
    # `mireasy --demo` must work after a plain `pip install mireasy` (issue #21):
    # the five synthetic songs ship inside the package.
    from mireasy.mireasy import Session
    rc, ns, events = run_main(["--demo"])
    assert rc == 0 and events == ["clear", "interact"]
    assert isinstance(ns["session"], Session) and len(ns["session"]) == 5
    assert ns["stimulus"].audio_file_name == "01_steady_drums_120bpm.mp3"


def test_main_clears_before_loading(participant_folder, sine_wav, run_main, capsys):
    # Regression: clear() used to run AFTER loading and wiped the warnings
    shutil.copy(sine_wav, os.path.join(participant_folder, "loose.wav"))
    rc, ns, events = run_main([participant_folder])
    out = capsys.readouterr().out
    assert rc == 0 and events == ["clear", "interact"]
    assert out.index("<<CLEAR>>") < out.index("Ignoring 1 audio file(s)")


def test_main_participant_namespace(participant_folder, run_main, capsys):
    from mireasy.mireasy import Participant, Session, Stimulus
    rc, ns, _ = run_main([participant_folder])
    assert isinstance(ns["participant"], Participant)
    assert isinstance(ns["session"], Session)
    assert isinstance(ns["stimulus"], Stimulus)


def test_main_session_namespace(session_folder, run_main, capsys):
    from mireasy.mireasy import Session
    rc, ns, _ = run_main([session_folder])
    assert isinstance(ns["session"], Session)
    assert ns["stimulus"].audio_file_name == "01_alpha.wav"
    assert "participant" not in ns


def test_main_single_file_namespace(sine_wav, run_main, capsys):
    # Regression: `session` used to be bound to the song itself, and the
    # banner advertised session(1), which raised TypeError
    rc, ns, _ = run_main([sine_wav])
    out = capsys.readouterr().out
    assert ns["stimulus"].audio_file_name == "sine_440.wav"
    assert "session" not in ns
    assert "session(1)" not in out and "stimulus.help()" in out


def test_shell_shows_the_path_of_a_saved_csv_once(participant_folder, tmp_path,
                                                  monkeypatch, capsys):
    # Regression: the participant's save commands return the path of the CSV,
    # and the shell showed it a second time under the "CSV saved" line.
    import io
    import mireasy.mireasy as core
    monkeypatch.setattr(core, "clear", lambda: None)
    typed = f'participant.save({str(tmp_path)!r})\n"x" * 3\n'
    monkeypatch.setattr(sys, "stdin", io.StringIO(typed))
    hook = sys.displayhook
    assert core.main([participant_folder]) == 0
    out = capsys.readouterr().out
    saved = [line for line in out.splitlines() if "CSV saved → " in line]
    assert len(saved) == 1
    path = saved[0].split("CSV saved → ")[1]
    assert os.path.isfile(path)
    assert out.count(path) == 1             # on the screen once
    assert "'xxx'" in out                   # any other value is still shown
    assert sys.displayhook is hook          # and the shell cleans up after itself


# ── `python -m mireasy` (the README's run command) ─────────

def test_python_dash_m_mireasy(sine_wav):
    # Regression: README's old `python mireasy.py` failed with ImportError.
    # stdin is empty, so the shell starts and exits immediately.
    r = subprocess.run([sys.executable, "-W", "ignore", "-m", "mireasy", sine_wav],
                       cwd=REPO, stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    assert 'Stimulus("sine_440.wav")' in r.stdout
    # The loading bar is for terminals only: captured output stays clean.
    assert "Starting MIReasy" not in r.stdout
