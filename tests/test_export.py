"""Tests for what the exported CSV says besides the descriptors (mireasy/export.py).

A reader of the CSV must be able to tell four things apart without the
terminal: a real zero, a missing value (it does not exist for this audio), a
feature that could not be computed (something went wrong), and a file that
could not be processed. The CSV must also say which MIReasy version, models
and settings made the numbers.
"""
import csv
import inspect
import math
import os
from datetime import datetime

import numpy as np
import pytest
import soundfile as sf

import mireasy
import mireasy.mireasy as rw
from mireasy import dsp, export, genre, rhythm, separate
from mireasy.core import VOICED_CONFIDENCE, write_to_csv
from mireasy.export import (CLASSIFIER_COLUMNS, COLUMNS, PITCH_COLUMNS, SILENT_NOTE,
                            SYNCOPATION_COLUMNS, export_csv, failed_row, finish_row, provenance)
from mireasy.mireasy import Participant, Session, Stimulus
from conftest import RUN_SLOW, SR, make_sine
from test_genre import CREPE_PRESENT, MODELS_PRESENT
from test_separate import _onnx_model_on_disk
from test_stimulus import fake_models  # noqa: F401  (fixture re-export)

HOW_COLUMNS = ["mireasy_version", "analysis_date", "software_versions", "parameters"]
ALL_SILENT = f"all descriptors: {SILENT_NOTE}"


def _read(path):
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        return reader.fieldnames, list(reader)


def _saved(folder):
    """(header, rows) of the one CSV that an export wrote below ``folder``."""
    analysis = [d for d in os.listdir(folder) if d.startswith("Analysis_")][0]
    name = [f for f in os.listdir(os.path.join(folder, analysis)) if f.endswith(".csv")][0]
    return _read(os.path.join(folder, analysis, name))


def _wav(path, y):
    sf.write(str(path), np.asarray(y, dtype=np.float32), SR)
    return str(path)


# ── one row: a real value or an empty cell ──────────────────

def test_row_without_problems_is_ok_and_keeps_its_values():
    row = finish_row({"filename": "a.wav", "duration": 3.0, "bpm": 120.0, "n_beats": 8})
    assert list(row) == ["filename", "status", "missing", "errors", "duration", "bpm", "n_beats"]
    assert (row["status"], row["missing"], row["errors"]) == ("ok", "", "")
    assert row["bpm"] == 120.0


def test_a_real_zero_stays_a_zero():
    row = finish_row({"filename": "a.wav", "syncopation_score": 0, "n_onsets": 12, "rms": 0.0})
    assert row["syncopation_score"] == 0 and row["rms"] == 0.0 and row["status"] == "ok"


def test_syncopation_without_any_onset_is_missing_and_names_its_cells():
    row = finish_row({"filename": "a.wav", "n_onsets": 0,
                      "syncopation_score": 0, "syncopation_score_meter": 0})
    assert row["status"] == "partial" and row["errors"] == ""
    assert row["missing"] == ("syncopation_score, syncopation_score_meter, onset_ioi_mean, "
                              "onset_ioi_std: no onsets found")
    for name in (*SYNCOPATION_COLUMNS, "onset_ioi_mean", "onset_ioi_std"):
        assert row[name] == "", name


def test_one_onset_keeps_the_score_and_says_why_the_intervals_are_missing():
    row = finish_row({"filename": "a.wav", "n_onsets": 1, "syncopation_score": 0})
    assert row["syncopation_score"] == 0
    assert row["missing"] == "onset_ioi_mean, onset_ioi_std: only 1 onset found"
    assert row["onset_ioi_mean"] == "" and row["onset_ioi_std"] == ""


def test_fewer_than_two_beats_empties_tempo_meter_and_beat_intervals():
    row = finish_row({"filename": "a.wav", "n_beats": 1, "bpm": 0, "meter": 4,
                      "syncopation_score": float("nan")})
    for name in ("bpm", "meter", "beat_ioi_mean", "beat_ioi_std", "syncopation_score"):
        assert row[name] == "", name
    assert row["n_beats"] == 1                          # the count itself is a real value
    assert row["missing"] == ("bpm, meter, beat_ioi_mean, beat_ioi_std: fewer than 2 beats found; "
                              "syncopation_score: fewer than one full bar of beats")


@pytest.mark.parametrize("value, reason", [
    (float("nan"), "loudness_lufs: shorter than 0.4 s"),
    (float("-inf"), "loudness_lufs: quieter than -70 LUFS, the lower limit of the standard"),
])
def test_loudness_without_a_value_is_missing_with_the_reason(value, reason):
    row = finish_row({"filename": "a.wav", "loudness_lufs": value})
    assert row["loudness_lufs"] == "" and row["missing"] == reason and row["errors"] == ""


def test_pitch_without_pitched_sound_is_missing():
    row = finish_row({"filename": "a.wav", "pitch_conf_mean": 0.1, "pitch_conf_std": 0.0})
    assert row["missing"] == "pitch_median_hz, pitch_mean_hz, pitch_std_hz: no pitched sound found"
    assert row["pitch_median_hz"] == "" and row["pitch_conf_mean"] == 0.1


def test_any_other_value_that_is_not_a_number_is_emptied_and_named():
    row = finish_row({"filename": "a.wav", "crest_factor_db": float("nan"),
                      "key_strength": np.float32("inf"), "rms": 0.2})
    assert row["crest_factor_db"] == "" and row["key_strength"] == "" and row["rms"] == 0.2
    assert row["missing"] == "crest_factor_db, key_strength: no valid value"


def test_missing_and_errors_are_kept_apart():
    row = finish_row({"filename": "a.wav", "loudness_lufs": float("nan")},
                     problems=[("errors", ("genre", "mood_happy"), "model files not installed"),
                               ("missing", ("pitch_median_hz",), "no pitched sound found")])
    assert row["errors"] == "genre, mood_happy: model files not installed"
    assert row["missing"] == ("pitch_median_hz: no pitched sound found; "
                              "loudness_lufs: shorter than 0.4 s")
    assert row["genre"] == "" and row["mood_happy"] == "" and row["status"] == "partial"


def test_every_cell_named_in_missing_or_errors_is_in_the_row():
    row = finish_row({"filename": "a.wav", "n_beats": 0, "n_onsets": 0, "bpm": 0,
                      "syncopation_score": 0, "loudness_lufs": float("-inf")},
                     problems=[("errors", PITCH_COLUMNS, "model file not installed")])
    for entry in (row["missing"] + "; " + row["errors"]).split("; "):
        for name in entry.split(": ")[0].split(", "):
            assert row[name] == "", f"{name} is named but its cell is not empty"


def test_silent_row_keeps_only_the_facts_about_the_file():
    row = finish_row({"session": "s1", "filename": "a.wav", "duration": 8.0, "sr": 44100,
                      "n_channels": 1, "bpm": 0, "genre": "Electronic---House"}, silent=True)
    assert row == {"session": "s1", "filename": "a.wav", "status": "partial",
                   "missing": ALL_SILENT, "errors": "",
                   "duration": 8.0, "sr": 44100, "n_channels": 1}


def test_failed_row():
    assert failed_row("x.wav", "file could not be read (boom)") == {
        "filename": "x.wav", "status": "failed", "missing": "",
        "errors": "file could not be read (boom)"}
    assert list(failed_row("x.wav", "why", session="s1")) == \
        ["session", "filename", "status", "missing", "errors"]


# ── a silent file ───────────────────────────────────────────

def test_silent_file_is_recognised_by_exact_zeros_only(tmp_path, sine_wav):
    silent = Stimulus(_wav(tmp_path / "silent.wav", np.zeros(SR)))
    faint = np.zeros(SR)
    faint[100] = 1e-4                                   # one tiny sample: not silent
    left_only = np.stack([make_sine(duration=1.0), np.zeros(SR)], axis=1)
    assert silent.is_silent
    assert not Stimulus(_wav(tmp_path / "faint.wav", faint)).is_silent
    assert not Stimulus(_wav(tmp_path / "left_only.wav", left_only)).is_silent
    assert not Stimulus(sine_wav).is_silent


def test_silent_file_gets_a_row_with_the_reason_and_no_descriptors(tmp_path):
    s = Stimulus(_wav(tmp_path / "silent.wav", np.zeros(2 * SR)))
    row = s._export_row()
    assert set(row) == {"filename", "status", "missing", "errors", "duration", "sr", "n_channels"}
    assert (row["status"], row["missing"], row["errors"]) == ("partial", ALL_SILENT, "")


@pytest.fixture
def no_model_may_run(monkeypatch):
    """Every model and the user prompt fail the test when they are touched."""
    def fail(*args, **kwargs):
        raise AssertionError("a model was run (or the user was asked) for a silent file")
    for name in ("detect_beats", "separate", "_classify_all", "_detect_pitch_crepe", "_detect_key"):
        monkeypatch.setattr(rw, name, fail)
    monkeypatch.setattr("builtins.input", fail)


def test_silent_file_is_not_classified_in_the_shell(tmp_path, no_model_may_run, capsys):
    # The models answer for silence too ("House", "voice", "A minor"). That
    # answer means nothing, so it is not computed.
    s = Stimulus(_wav(tmp_path / "silent.wav", np.zeros(2 * SR)))
    s.classify()
    said = capsys.readouterr().out
    assert "[Skipped] silent.wav: the file is silent, it is not analysed." in said
    assert "Classifying" not in said
    assert (s.genre, s.voice_instrumental, s.mood, s.key, s.scale, s.key_strength) == (None,) * 6


def test_full_run_of_one_silent_file_runs_no_model_and_saves_its_row(tmp_path, no_model_may_run, capsys):
    s = Stimulus(_wav(tmp_path / "silent.wav", np.zeros(2 * SR)))
    s.process_and_save(str(tmp_path / "out"))
    assert capsys.readouterr().out.count("[Skipped] silent.wav") == 1
    header, rows = _saved(tmp_path / "out")
    assert rows[0]["missing"] == ALL_SILENT and rows[0]["status"] == "partial"
    assert "bpm" not in header and "genre" not in header


def test_partial_run_of_one_silent_file_runs_no_model(tmp_path, no_model_may_run, capsys):
    s = Stimulus(_wav(tmp_path / "silent.wav", np.zeros(2 * SR)))
    s._partial_process(rhythm=True, syncopation=True, genre=True, pitch=True, key=True, spectral=True)
    assert capsys.readouterr().out.count("[Skipped] silent.wav") == 1
    assert s._beat_times is None and s.separated_drums is None and s._genre_predictions is None


@pytest.fixture
def folder_with_a_silent_file(tmp_path, sine_wav):
    folder = tmp_path / "songs"
    folder.mkdir()
    _wav(folder / "01_silent.wav", np.zeros(2 * SR))
    _wav(folder / "02_tone.wav", make_sine(duration=10.0))
    return str(folder)


def _only_the_tone_is_analysed(monkeypatch, inject_rhythm, stimuli):
    """Beats and drums are given for the tone, so no model is needed for it.
    For the silent file every model fails the test."""
    def fail(*args, **kwargs):
        raise AssertionError("the beat tracker or Demucs was run for the silent file")
    monkeypatch.setattr(rw, "detect_beats", fail)
    monkeypatch.setattr(rw, "separate", fail)
    monkeypatch.setattr("builtins.input", fail)         # the silent file needs no Demucs question
    for s in stimuli:
        if not s.is_silent:
            inject_rhythm(s)


def test_folder_run_skips_the_silent_file_before_any_model(
        folder_with_a_silent_file, inject_rhythm, fake_models, monkeypatch, tmp_path, capsys):
    sess = Session(folder_with_a_silent_file)
    _only_the_tone_is_analysed(monkeypatch, inject_rhythm, sess.items)
    sess.process_and_save(str(tmp_path / "out"))
    said = capsys.readouterr().out
    assert said.count("[Skipped] 01_silent.wav") == 1 and "Classifying 02_tone.wav" in said
    assert fake_models == ["classify_all", "crepe", "key"]             # once, for the tone only
    header, rows = _saved(tmp_path / "out")
    silent, tone = rows
    assert (silent["status"], silent["missing"], silent["bpm"], silent["genre"]) == \
        ("partial", ALL_SILENT, "", "")
    assert tone["status"] == "ok" and float(tone["bpm"]) == 120.0 and tone["genre"] != ""


def test_one_silent_stimulus_of_a_folder_runs_no_model(
        folder_with_a_silent_file, no_model_may_run, tmp_path, capsys):
    Session(folder_with_a_silent_file).process_and_save(str(tmp_path / "out"), index=1)
    assert capsys.readouterr().out.count("[Skipped] 01_silent.wav") == 1
    assert _saved(tmp_path / "out")[1][0]["missing"] == ALL_SILENT


def test_participant_run_skips_the_silent_file_before_any_model(
        folder_with_a_silent_file, inject_rhythm, fake_models, monkeypatch, tmp_path, capsys):
    root = tmp_path / "participant"
    os.makedirs(root)
    os.rename(folder_with_a_silent_file, root / "session_1")
    for index in (None, 1):                             # all sessions, then one session
        p = Participant(str(root))
        _only_the_tone_is_analysed(monkeypatch, inject_rhythm, p.sessions[0].items)
        out = tmp_path / f"out_{index}"
        p.process_and_save(str(out), index=index)
        assert capsys.readouterr().out.count("[Skipped] 01_silent.wav") == 1
        header, rows = _saved(out)
        assert [r["status"] for r in rows] == ["partial", "ok"]
        assert rows[0]["missing"] == ALL_SILENT and rows[0]["session"] == "session_1"


# ── a normal file with a gap ────────────────────────────────

@pytest.mark.parametrize("seconds", [0.2, 2.0])
def test_saved_csv_never_says_nan_or_inf(tmp_path, seconds):
    # 0.2 s is too short for LUFS, 2.0 s is a normal clip
    Stimulus(_wav(tmp_path / "clip.wav", make_sine(duration=seconds))).save(output_path=str(tmp_path))
    header, rows = _saved(tmp_path)
    assert not [(k, v) for k, v in rows[0].items() if v.lower() in ("nan", "inf", "-inf")]
    assert header[:4] == ["filename", "status", "missing", "errors"]
    if seconds == 0.2:
        assert rows[0]["loudness_lufs"] == ""
        assert "loudness_lufs: shorter than 0.4 s" in rows[0]["missing"]
    else:
        assert rows[0]["status"] == "ok" and float(rows[0]["loudness_lufs"]) < 0


def test_skipped_genre_step_goes_to_errors_or_missing_and_a_later_success_clears_it(
        sine_wav, monkeypatch):
    s = Stimulus(sine_wav)
    cells = ", ".join(CLASSIFIER_COLUMNS)

    def not_installed(path):
        raise FileNotFoundError("model file discogs-effnet-bs64-1.pb not installed.")
    monkeypatch.setattr(rw, "_classify_all", not_installed)
    s._classify_genre_voice_mood()
    row = s._export_row()
    assert row["errors"] == f"{cells}: model files not installed (run mireasy-download-models)"
    assert row["missing"] == "" and row["genre"] == "" and row["mood_relaxed"] == ""

    def too_short(path):
        raise ValueError(f"Audio too short for classification (needs ≥ ~2.1 s): {path}")
    monkeypatch.setattr(rw, "_classify_all", too_short)
    s._classify_genre_voice_mood()
    row = s._export_row()
    assert row["missing"] == f"{cells}: audio too short for classification (needs ≥ ~2.1 s)"
    assert row["errors"] == ""

    monkeypatch.setattr(rw, "_classify_all", lambda path: {
        "genre": [("Rock", 0.8)], "voice_instrumental": [("voice", 0.6)], "mood": {"happy": 0.5}})
    s._classify_genre_voice_mood()
    row = s._export_row()
    assert row["status"] == "ok" and row["genre"] == "Rock"


def test_skipped_pitch_step_goes_to_errors_and_a_later_success_clears_it(sine_wav, monkeypatch):
    s = Stimulus(sine_wav)

    def not_installed():
        raise FileNotFoundError("model file crepe-medium-1.pb not installed.")
    monkeypatch.setattr(s, "_pitch_if_needed", not_installed)
    s._pitch_or_note()
    row = s._export_row()
    assert row["errors"] == (f"{', '.join(PITCH_COLUMNS)}: model file not installed "
                             "(run mireasy-download-models)")
    assert row["pitch_median_hz"] == "" and row["pitch_conf_std"] == ""

    monkeypatch.setattr(s, "_pitch_if_needed", lambda: None)
    s._pitch_or_note()
    assert s._export_row()["status"] == "ok"


# ── a folder: every file gets a row ─────────────────────────

def test_file_that_cannot_be_read_gets_a_failed_row_in_file_order(session_folder, tmp_path, capsys):
    with open(os.path.join(session_folder, "01b_broken.wav"), "wb") as f:
        f.write(b"this is not audio")
    sess = Session(session_folder)
    assert "[Skipped] 01b_broken.wav" in capsys.readouterr().out      # still on the screen
    sess.save(output_path=str(tmp_path / "out"))
    header, rows = _saved(tmp_path / "out")
    assert [r["filename"] for r in rows] == ["01_alpha.wav", "01b_broken.wav", "02_beta.wav"]
    assert [r["status"] for r in rows] == ["ok", "failed", "ok"]
    assert rows[1]["errors"].startswith("file could not be read (") and rows[1]["missing"] == ""
    assert rows[1]["duration"] == "" and rows[1]["mireasy_version"] == mireasy.__version__


def test_failed_syncopation_in_a_batch_goes_to_errors(session_folder, inject_rhythm, monkeypatch):
    sess = Session(session_folder)
    for s in sess.items:
        inject_rhythm(s)

    def boom(*args, **kwargs):
        raise RuntimeError("corrupt drums")
    monkeypatch.setattr(sess.items[0], "syncopation_score", boom)
    sess._process_all_items()
    rows = sess._export_rows()
    assert rows[0]["status"] == "partial"
    assert rows[0]["errors"] == "syncopation_score, syncopation_score_meter: corrupt drums"
    assert rows[0]["syncopation_score"] == "" and rows[0]["missing"] == ""
    assert rows[1]["status"] == "ok" and rows[1]["syncopation_score"] >= 0


def test_participant_lists_audio_that_is_outside_the_session_folders(participant_folder, tmp_path):
    _wav(os.path.join(participant_folder, "loose.wav"), make_sine(duration=1.0))
    p = Participant(participant_folder)
    assert p.ignored_files == ["loose.wav"]
    header, rows = _read(p.save(output_path=str(tmp_path / "out")))
    assert header[:5] == ["session", "filename", "status", "missing", "errors"]
    last = rows[-1]
    assert (last["session"], last["filename"], last["status"]) == ("", "loose.wav", "failed")
    assert last["errors"] == "not analysed: the file is not inside a session folder"
    assert all(v == "" for v in rows[1].values())                      # the gap between sessions


def test_processing_one_session_of_a_participant_lists_only_that_session(participant_folder):
    _wav(os.path.join(participant_folder, "loose.wav"), make_sine(duration=1.0))
    p = Participant(participant_folder)
    rows = p._export_rows([p.sessions[0]])
    assert {r["session"] for r in rows} == {"sess_a"}


# ── how the numbers were made ───────────────────────────────

def test_every_export_names_version_date_software_and_settings():
    how = provenance([{"filename": "a.wav", "fluctuation": 1.0}])
    assert list(how) == HOW_COLUMNS
    assert how["mireasy_version"] == mireasy.__version__
    assert abs((datetime.now() - datetime.fromisoformat(how["analysis_date"])).total_seconds()) < 60
    assert how["software_versions"].startswith("python ")
    for package in ("numpy", "librosa", "torch", "demucs", "essentia-tensorflow"):
        assert f"{package} " in how["software_versions"]
    assert "unknown" not in how["software_versions"]
    defaults = inspect.signature(dsp.compute_fluctuation).parameters
    assert f"fluctuation_sequence_s={defaults['sequence_sec'].default}" in how["parameters"]
    assert f"fluctuation_bands={defaults['n_bands'].default}" in how["parameters"]


def test_a_model_is_named_only_when_one_of_its_descriptors_is_in_the_export(monkeypatch):
    basics = provenance([{"filename": "a.wav", "loudness_lufs": -20.0}])
    assert not {"beat_model", "separation_model", "classifier_models", "pitch_model",
                "key_method"} & set(basics)
    assert basics["parameters"] == ""

    everything = provenance([{"filename": "a.wav", "bpm": 120.0, "syncopation_score": 30,
                              "genre": "Rock", "pitch_conf_mean": 0.9, "key": "C",
                              "spectral_centroid_mean": 900.0}])
    assert everything["beat_model"].startswith(f"BEAT THIS! {rhythm.BEAT_CHECKPOINT} (beat-this ")
    assert everything["separation_model"].startswith(
        f"{separate.MODEL_NAME} ONNX {separate.ONNX_SHA256[:8]} (onnxruntime ")
    assert "unknown" not in everything["separation_model"]
    assert "onnxruntime " in everything["software_versions"]
    monkeypatch.setattr(separate, "ENGINE", "torch")       # the cell names the engine that ran
    with_torch = provenance([{"filename": "a.wav", "syncopation_score": 30}])
    assert with_torch["separation_model"].startswith(f"{separate.MODEL_NAME} (demucs ")
    models = everything["classifier_models"].split("; ")
    assert models == [genre.EFFNET_FILE[:-3], *genre._HEAD_FILES.values()] and len(models) == 7
    assert everything["pitch_model"] == "crepe-medium-1"
    assert everything["key_method"] == "Essentia KeyExtractor (profile bgate)"
    for setting in (f"beat_dbn={rhythm.BEAT_DBN}", f"demucs_shifts={separate.SHIFTS}",
                    f"demucs_overlap={separate.OVERLAP}",
                    f"drum_lowpass_hz={rhythm.DRUM_LOWPASS_HZ}",
                    f"onset_delta={rhythm.ONSET_DELTA}", "onset_hop_length=512",
                    f"pitch_voiced_confidence={VOICED_CONFIDENCE}", "spectral_n_fft=2048"):
        assert setting in everything["parameters"].split("; "), setting


def test_the_settings_in_the_csv_are_the_ones_the_code_uses(sine_wav, monkeypatch):
    # Demucs is called with the values that the CSV reports.
    import torch
    called = {}

    class Model:
        samplerate, audio_channels = 44100, 2
        sources = ["drums", "bass", "other", "vocals"]
        def eval(self): return self
        def to(self, device): return self

    def apply(model, mix, **kwargs):
        called.update(kwargs)
        return torch.zeros(1, 4, *mix.shape[1:])
    monkeypatch.setattr(separate, "ENGINE", "torch")
    monkeypatch.setattr(separate, "_MODEL", Model())
    monkeypatch.setattr(separate, "apply_model", apply)
    separate.separate(sine_wav, target_source="drums")
    assert (called["shifts"], called["overlap"]) == (separate.SHIFTS, separate.OVERLAP)
    # The ONNX engine never shifts, and tests/test_separate.py checks that it
    # cuts the song with the same overlap setting.
    assert separate.SHIFTS == 0


def test_a_package_that_is_not_installed_is_reported_as_unknown():
    assert export._version("mireasy-no-such-package") == "unknown"


# ── the file ────────────────────────────────────────────────

def test_the_fixed_column_order_is_the_order_of_a_full_analysis(sine_wav, inject_rhythm):
    # COLUMNS decides the order of the CSV. It must list every descriptor of a
    # full analysis, in the order in which the analysis collects them.
    s = Stimulus(sine_wav)
    inject_rhythm(s)
    s.onset_times = np.array([0.5, 1.0, 1.5])
    s.toussaint_syncopation_score, s.toussaint_syncopation_score_meter = 12, 15
    s._genre_predictions = [("Rock", 0.8)]
    s._voice_instrumental = [("voice", 0.6)]
    s._mood = {"happy": 0.5, "sad": 0.2, "aggressive": 0.1, "relaxed": 0.2}
    s._pitch_freq, s._pitch_conf = np.array([200.0, 300.0]), np.array([0.9, 0.8])
    s._key, s._scale, s._key_strength = "C", "major", 0.85
    s._compute_spectral_if_needed()
    assert list(s._collect_attrs()) == ["filename", *COLUMNS]
    assert set(CLASSIFIER_COLUMNS + PITCH_COLUMNS + SYNCOPATION_COLUMNS) <= set(COLUMNS)


def test_columns_come_in_the_same_order_whatever_the_first_row_holds(tmp_path):
    rows = [failed_row("a_broken.wav", "file could not be read (boom)", session="s1"),
            {},
            finish_row({"session": "s2", "filename": "b.wav", "n_beats": 1, "bpm": 0, "duration": 2.0}),
            finish_row({"session": "s2", "filename": "c.wav", "duration": 2.0, "key": "C",
                        "bpm": 100.0, "n_beats": 4, "my_own_column": 1})]
    header, written = _read(export_csv(rows, output_path=str(tmp_path)))
    assert header == ["session", "filename", "status", "missing", "errors",
                      "duration", "key", "bpm", "meter", "n_beats", "beat_ioi_mean", "beat_ioi_std",
                      "my_own_column",
                      "mireasy_version", "analysis_date", "beat_model", "key_method",
                      "software_versions", "parameters"]
    assert all(v == "" for v in written[1].values())                    # the gap stays empty
    assert written[0]["mireasy_version"] == written[3]["mireasy_version"] == mireasy.__version__
    assert written[2]["bpm"] == "" and written[3]["bpm"] == "100.0"


def test_write_to_csv_takes_a_column_order(tmp_path):
    path = write_to_csv([{"b": 1, "a": 2}, {"c": 3}], output_path=str(tmp_path), columns=["a", "b"])
    header, rows = _read(path)
    assert header == ["a", "b", "c"] and rows[0] == {"a": "2", "b": "1", "c": ""}


# ── the real models (slow tier) ─────────────────────────────

@pytest.mark.skipif(not (RUN_SLOW and MODELS_PRESENT and CREPE_PRESENT and _onnx_model_on_disk()),
                    reason="set MIREASY_RUN_SLOW=1 (and have all models on disk)")
def test_hard_files_end_to_end_with_the_real_models(tmp_path, monkeypatch, capsys):
    folder = tmp_path / "in"
    folder.mkdir()
    t = np.arange(8 * SR) / SR
    _wav(folder / "a_silence.wav", np.zeros(8 * SR))
    _wav(folder / "b_tone.wav", 0.3 * np.sin(2 * np.pi * 220 * t))
    _wav(folder / "c_short.wav", 0.3 * np.sin(2 * np.pi * 220 * t[: int(0.2 * SR)]))
    (folder / "d_broken.wav").write_bytes(b"this is not audio")
    asked = []
    monkeypatch.setattr("builtins.input", lambda text="": asked.append(text) or "y")

    Session(str(folder)).process_and_save(str(tmp_path / "out"))
    said = capsys.readouterr().out
    assert "[Skipped] a_silence.wav: the file is silent, it is not analysed." in said
    assert "Classifying a_silence.wav" not in said and "Classifying b_tone.wav" in said
    assert len(asked) == 1 and "2 song(s) need Demucs" in asked[0]     # not the silent one
    header, rows = _saved(tmp_path / "out")

    assert [r["status"] for r in rows] == ["partial", "partial", "partial", "failed"]
    assert not [(r["filename"], k, v) for r in rows for k, v in r.items()
                if v.lower() in ("nan", "inf", "-inf")]
    silence, tone, short, broken = rows
    assert silence["missing"] == ALL_SILENT and silence["genre"] == "" and silence["bpm"] == ""
    assert tone["genre"] != "" and math.isfinite(float(tone["loudness_lufs"]))
    assert tone["errors"] == "" and "only 1 onset found" in tone["missing"]
    assert "audio too short for classification" in short["missing"]
    assert "loudness_lufs: shorter than 0.4 s" in short["missing"] and short["loudness_lufs"] == ""
    assert short["errors"] == ""
    assert broken["errors"].startswith("file could not be read (") and broken["missing"] == ""
    for column in ("beat_model", "separation_model", "classifier_models", "pitch_model",
                   "key_method"):
        assert tone[column] != "", column
    descriptors = [name for name in header if name in COLUMNS]
    assert descriptors == [name for name in COLUMNS if name in header]     # the fixed order


@pytest.mark.skipif(not (RUN_SLOW and MODELS_PRESENT and CREPE_PRESENT and _onnx_model_on_disk()),
                    reason="set MIREASY_RUN_SLOW=1 (and have all models on disk)")
def test_home_page_table_is_what_a_real_run_gives(tmp_path, monkeypatch):
    # The home page (docs/index.md) shows ten columns of the five test songs.
    # They must be what the tool gives today, so a changed model or setting
    # cannot leave old numbers on the page. Text must be the same. Numbers may
    # differ by 1 %, because audio decoding is not the same on every system.
    import re
    from mireasy.paths import SAMPLE_STIMULI_DIR
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(repo, "docs", "index.md"), encoding="utf-8") as f:
        home = f.read().splitlines()
    table = [line for line in home if line.startswith("| filename | status |")
             or re.match(r"\| \d\d_\w+\.mp3 \|", line)]
    shown = [cell.strip() for cell in table[0].strip("|").split("|")][:-1]
    assert len(table) == 6 and len(shown) == 10

    monkeypatch.setattr("builtins.input", lambda text="": "y")
    Session(SAMPLE_STIMULI_DIR).process_and_save(str(tmp_path))
    _, rows = _saved(tmp_path)
    assert len(rows) == 5

    def number(text):
        try:
            return float(text)
        except ValueError:
            return None

    for line, row in zip(table[1:], rows):
        cells = [cell.strip() for cell in line.strip("|").split("|")][:-1]
        for name, on_page in zip(shown, cells):
            real = row[name]
            where = f"{row['filename']}, {name}: page {on_page!r}, tool {real!r}"
            if number(on_page) is None or number(real) is None:
                assert on_page == real, where
            else:
                assert number(on_page) == pytest.approx(number(real), rel=0.01, abs=0.01), where
