"""What an exported CSV says besides the descriptors.

Two things are added to every export:

* How each file went: ``status`` (``ok``, ``partial`` or ``failed``), and two
  columns that name every cell without a value and give the reason.
  ``missing`` is for a value that does not exist for this audio (too short, no
  beats, no pitched sound, a silent file). ``errors`` is for a value that
  could not be computed because something went wrong (a model file is not
  installed, a step failed, the file cannot be read).
* How the numbers were made: MIReasy version, date of the analysis, models,
  software versions and settings.

One rule holds for every cell: it holds a real value or it is empty. NaN,
infinity, and a 0 that only means "nothing found" are never written. Every
empty cell of a descriptor that was asked for is named in ``missing`` or in
``errors``. A descriptor that was not asked for has no column.
"""
import inspect
import math
import platform
from datetime import datetime
from importlib import metadata

import numpy as np

from . import __version__
from .core import VOICED_CONFIDENCE, write_to_csv

SILENT_NOTE = "the file is silent (all samples are zero)"

# Every descriptor column, in the order of the CSV.
PITCH_COLUMNS = ("pitch_median_hz", "pitch_mean_hz", "pitch_std_hz",
                 "pitch_conf_mean", "pitch_conf_std")
SYNCOPATION_COLUMNS = ("syncopation_score", "syncopation_score_meter")
CLASSIFIER_COLUMNS = ("genre", "genre_confidence", "voice_instrumental",
                      "mood_happy", "mood_sad", "mood_aggressive", "mood_relaxed")
COLUMNS = (
    "duration", "sr", "n_channels",
    "key", "scale", "key_strength",
    *PITCH_COLUMNS,
    "bpm", "meter", "n_beats", "n_onsets",
    "beat_ioi_mean", "beat_ioi_std", "onset_ioi_mean", "onset_ioi_std",
    *SYNCOPATION_COLUMNS,
    "fluctuation", "spectral_irregularity",
    "spectral_centroid_mean", "spectral_centroid_std",
    "spectral_bandwidth_mean", "spectral_bandwidth_std",
    "spectral_rolloff_mean", "spectral_rolloff_std",
    "spectral_flatness_mean", "spectral_flatness_std",
    "zcr_mean", "zcr_std",
    "loudness_lufs", "loudness_rms_db", "rms", "crest_factor_db",
    *CLASSIFIER_COLUMNS,
)
_FILE_FACTS = ("session", "filename", "duration", "sr", "n_channels")
_LEAD = ("session", "filename", "status", "missing", "errors")


def _has_no_value(value):
    return isinstance(value, (float, np.floating)) and not math.isfinite(value)


def _no_value(row, found, kind, names, reason):
    """Empty the named cells and write down why, under ``missing`` or ``errors``.
    A named cell is always in the row, so its column is in the file."""
    for name in names:
        row[name] = ""
    found[kind].append(f"{', '.join(names)}: {reason}")


def _empty_what_does_not_exist(row, found):
    """Empty every cell that is not a real value for this audio."""
    n_beats, n_onsets = row.get("n_beats"), row.get("n_onsets")

    if n_beats is not None and n_beats < 2:
        _no_value(row, found, "missing", ("bpm", "meter", "beat_ioi_mean", "beat_ioi_std"),
                  "fewer than 2 beats found")

    if n_onsets is not None and n_onsets < 2:
        names = ("onset_ioi_mean", "onset_ioi_std")
        if n_onsets == 0 and any(name in row for name in SYNCOPATION_COLUMNS):
            names = SYNCOPATION_COLUMNS + names
        _no_value(row, found, "missing", names,
                  "no onsets found" if n_onsets == 0 else "only 1 onset found")

    undefined = tuple(name for name in SYNCOPATION_COLUMNS if _has_no_value(row.get(name)))
    if undefined:
        _no_value(row, found, "missing", undefined, "fewer than one full bar of beats")

    lufs = row.get("loudness_lufs")
    if _has_no_value(lufs):
        _no_value(row, found, "missing", ("loudness_lufs",),
                  "shorter than 0.4 s" if math.isnan(lufs)
                  else "quieter than -70 LUFS, the lower limit of the standard")

    if "pitch_conf_mean" in row and "pitch_median_hz" not in row:
        _no_value(row, found, "missing", PITCH_COLUMNS[:3], "no pitched sound found")

    rest = tuple(name for name, value in row.items() if _has_no_value(value))
    if rest:
        _no_value(row, found, "missing", rest, "no valid value")


def finish_row(row, problems=(), silent=False):
    """Turn the descriptors of one file into its CSV row.

    ``problems`` are the steps that gave no result, each as
    ``(kind, column names, reason)`` with kind ``"missing"`` or ``"errors"``.
    ``silent`` is True for a file whose samples are all zero: it is not
    analysed, so the row only holds the facts about the file.
    """
    row = dict(row)
    found = {"missing": [], "errors": []}
    if silent:
        row = {name: value for name, value in row.items() if name in _FILE_FACTS}
        found["missing"].append(f"all descriptors: {SILENT_NOTE}")
    else:
        for kind, names, reason in problems:
            _no_value(row, found, kind, names, reason)
        _empty_what_does_not_exist(row, found)
    lead = {name: row.pop(name) for name in ("session", "filename") if name in row}
    status = "partial" if found["missing"] or found["errors"] else "ok"
    return {**lead, "status": status, "missing": "; ".join(found["missing"]),
            "errors": "; ".join(found["errors"]), **row}


def failed_row(filename, reason, session=None):
    """The row of a file that could not be analysed at all."""
    row = {} if session is None else {"session": session}
    return {**row, "filename": filename, "status": "failed", "missing": "", "errors": reason}


def _version(package):
    try:
        return metadata.version(package)
    except metadata.PackageNotFoundError:
        return "unknown"


def _defaults(function, **names):
    """{new name: default value} for the named arguments of ``function``."""
    parameters = inspect.signature(function).parameters
    return {new: parameters[old].default for new, old in names.items()}


def provenance(rows):
    """The columns that say how the numbers in ``rows`` were made.

    A model or a setting is named only when the export holds a descriptor that
    comes from it.
    """
    from . import dsp, genre, rhythm, separate

    have = set()
    for row in rows:
        have.update(row)
    out = {"mireasy_version": __version__,
           "analysis_date": datetime.now().isoformat(timespec="seconds")}
    settings = {}

    if have & {"bpm", "n_beats", "meter", "beat_ioi_mean"}:
        out["beat_model"] = (f"BEAT THIS! {rhythm.BEAT_CHECKPOINT} "
                             f"(beat-this {_version('beat-this')})")
        settings["beat_dbn"] = rhythm.BEAT_DBN
    if have & {"n_onsets", *SYNCOPATION_COLUMNS}:
        if separate.ENGINE == "onnx":
            out["separation_model"] = (f"{separate.MODEL_NAME} ONNX {separate.ONNX_SHA256[:8]} "
                                       f"(onnxruntime {_version('onnxruntime')})")
        else:
            out["separation_model"] = f"{separate.MODEL_NAME} (demucs {_version('demucs')})"
        settings.update(demucs_shifts=separate.SHIFTS, demucs_overlap=separate.OVERLAP,
                        drum_lowpass_hz=rhythm.DRUM_LOWPASS_HZ, onset_delta=rhythm.ONSET_DELTA,
                        **_defaults(rhythm.onset_detection, onset_hop_length="hop_length"))
    if have & {"genre", "voice_instrumental", "mood_happy"}:
        files = [genre.EFFNET_FILE.removesuffix(".pb"), *genre._HEAD_FILES.values()]
        out["classifier_models"] = "; ".join(files)
    if "pitch_conf_mean" in have:
        out["pitch_model"] = genre._CREPE_FILE.removesuffix(".pb")
        settings["pitch_voiced_confidence"] = VOICED_CONFIDENCE
    if "key" in have:
        out["key_method"] = f"Essentia KeyExtractor (profile {genre.key_profile()})"
    if "fluctuation" in have:
        settings.update(_defaults(dsp.compute_fluctuation, fluctuation_bands="n_bands",
                                  fluctuation_frame_s="frame_sec",
                                  fluctuation_max_mod_hz="max_mod_freq",
                                  fluctuation_sequence_s="sequence_sec"))
    if have & {"spectral_centroid_mean", "spectral_irregularity"}:
        settings.update(_defaults(dsp.compute_spectral_features, spectral_n_fft="n_fft",
                                  spectral_hop_length="hop_length"))

    packages = ("numpy", "scipy", "librosa", "pyloudnorm", "torch", "beat-this", "demucs",
                "onnxruntime", "essentia-tensorflow")
    out["software_versions"] = "; ".join(
        [f"python {platform.python_version()}"] + [f"{p} {_version(p)}" for p in packages])
    out["parameters"] = "; ".join(f"{name}={value}" for name, value in settings.items())
    return out


def export_csv(rows, output_path=None):
    """Write the rows of one export to a CSV. Returns its path.

    The columns always come in the same order: session and filename,
    ``status``, ``missing`` and ``errors``, the descriptors in the order of
    ``COLUMNS``, then how the numbers were made. An empty row (the gap between
    two sessions) stays empty.
    """
    how = provenance(rows)
    lead = [name for name in _LEAD if any(name in row for row in rows)]
    seen = []
    for row in rows:
        seen += [name for name in row if name not in lead and name not in seen]
    descriptors = [name for name in COLUMNS if name in seen]
    descriptors += [name for name in seen if name not in COLUMNS]
    full = [{**row, **how} if row else row for row in rows]
    return write_to_csv(full, output_path=output_path, columns=lead + descriptors + list(how))
