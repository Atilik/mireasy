"""
Doc-drift guard: every attribute that the user guide (docs/guide.md), the
Audio descriptors page (docs/audio_descriptors.md) and the help() texts tell users to type must
actually exist. Catches renames like `stimuli` -> `session` or
`.toussaint_sync_score` before users do.
"""
import os
import re

import pytest

from mireasy.mireasy import Stimulus, Session, Participant
from mireasy.core import stimulus_help, session_help, participant_help

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# `stimulus.bpm`, `session.help()`, `s.save_timeseries()`, ...
PREFIXED = re.compile(r"\b(stimulus|session|participant|s)\.([A-Za-z_]\w*)")
# `.duration`, `.pitch_mean/std`, `.pitch_time/freq/conf`, a dot that is not
# preceded by a name, number or bracket (so "BS.1770" or "0.5" don't match)
BARE = re.compile(r"(?<![\w)\]])\.([A-Za-z_][\w/]*)")


def _expand(token):
    """'zcr_mean/std' -> ['zcr_mean', 'zcr_std'];
    'pitch_time/freq/conf' -> ['pitch_time', 'pitch_freq', 'pitch_conf']."""
    first, *alts = token.split("/")
    stem = first.rsplit("_", 1)[0]
    return [first] + [f"{stem}_{alt}" for alt in alts if alt]


def _read(name):
    with open(os.path.join(REPO, name), encoding="utf-8") as f:
        return f.read()


@pytest.fixture
def objects(sine_wav, session_folder, participant_folder):
    s = Stimulus(sine_wav)
    return {"stimulus": s, "s": s,
            "session": Session(session_folder),
            "participant": Participant(participant_folder)}


def _missing(pairs, objects):
    # dir() lists attributes and properties without evaluating them
    return sorted({f"{who}.{name}" for who, name in pairs
                   if name not in dir(objects[who])})


def test_guide_uses_shell_variable_names():
    # Regression: the guide said `stimuli(3)` / `stimuli.help()`, but the shell
    # defines `session`. Checks `name(3)`, `name("x")` and `name.method(`, in
    # the text and in what the examples type at the `>>> ` prompt.
    calls = re.findall(r"(?:`|>>> )([a-z_]\w*)(?:\((?:\d+|\"[^\"]*\")\)|\.\w+\()",
                       _read("docs/guide.md"))
    assert len(calls) > 10
    assert set(calls) <= {"stimulus", "session", "participant"}


def test_guide_names_exist(objects):
    pairs = PREFIXED.findall(_read("docs/guide.md"))
    assert len(pairs) > 20                       # sanity: the parser found them
    assert _missing(pairs, objects) == []


def test_descriptors_page_names_exist(objects):
    text = _read("docs/audio_descriptors.md")
    pairs = PREFIXED.findall(text)
    # The feature tables list Stimulus attributes as `.name`
    for line in text.splitlines():
        if line.startswith("|"):
            pairs += [("stimulus", n) for token in BARE.findall(line)
                      for n in _expand(token)]
    assert len(pairs) > 40
    assert _missing(pairs, objects) == []


def test_every_csv_descriptor_is_explained_in_the_methods_table():
    # The table "How every descriptor is computed" must name every column of
    # the CSV. A new descriptor without a row there fails this test.
    from mireasy.export import COLUMNS
    text = _read("docs/audio_descriptors.md")
    section = text[text.index("## How every descriptor is computed"):text.index("## References")]
    rows = [line for line in section.splitlines() if line.startswith("| ")][1:]
    assert len(rows) >= 11
    named = set()
    for row in rows:
        cells = [cell.strip() for cell in row.strip("|").split("|")]
        assert len(cells) == 6 and all(cells), f"a cell is empty in the row of {cells[0]}"
        for token in re.findall(r"`([a-z0-9_/]+)`", cells[3]):
            named.update(_expand(token))
    assert [name for name in COLUMNS if name not in named] == []


@pytest.mark.parametrize("who, helper", [
    ("stimulus", stimulus_help),
    ("session", session_help),
    ("participant", participant_help),
])
def test_help_names_exist(objects, capsys, who, helper):
    helper(objects[who])
    pairs = []
    for line in capsys.readouterr().out.splitlines():
        # Only the name column: ".save_timeseries(path)  : Save ... as .npz"
        name_column = re.split(r"\s[-:]\s|-\s", line, maxsplit=1)[0]
        pairs += [(who, n) for token in BARE.findall(name_column)
                  for n in _expand(token)]
    assert len(pairs) > 5
    assert _missing(pairs, objects) == []


def test_examples_import_names_that_exist():
    # Regression: the home page said `from mireasy import mireasy`. That gives
    # the module of that name, not a function, so the example stopped with
    # "'module' object is not callable".
    import mireasy
    docs = os.path.join(REPO, "docs")
    pages = ["README.md"] + [os.path.join("docs", name) for name in sorted(os.listdir(docs))
                             if name.endswith(".md")]
    found = []
    for page in pages:
        for names in re.findall(r"from mireasy import ([\w, ]+)", _read(page)):
            found += [(page, name.strip()) for name in names.split(",")]
    assert len(found) >= 3
    assert [pair for pair in found if pair[1] not in mireasy.__all__] == []


@pytest.mark.parametrize("who, helper", [
    ("stimulus", stimulus_help),
    ("session", session_help),
    ("participant", participant_help),
])
def test_help_says_audio_descriptors(objects, capsys, who, helper):
    # One word for the values the tool computes: "audio descriptors".
    helper(objects[who])
    text = capsys.readouterr().out.lower()
    assert "metric" not in text and "measure" not in text


def test_home_page_walkthrough_matches_the_export():
    # The walkthrough on the home page counts the columns of the CSV and shows
    # some of them. Regression: it said "45 columns" long after that was true.
    from mireasy.export import COLUMNS, _LEAD, provenance
    from mireasy.paths import SAMPLE_STIMULI_DIR
    home = _read("docs/index.md")
    lead = [name for name in _LEAD if name != "session"]       # one folder: no session column
    how = provenance([dict.fromkeys(COLUMNS, 1)])               # a row with every descriptor
    total = len(lead) + len(COLUMNS) + len(how)
    assert f"one row per stimulus and {total} columns" in home
    assert f"| {len(COLUMNS)} audio descriptors |" in home
    assert f"| {len(how)} columns, from `{list(how)[0]}` to `{list(how)[-1]}` |" in home

    table = [line for line in home.splitlines() if line.startswith("| filename | status |")
             or re.match(r"\| \d\d_\w+\.mp3 \|", line)]
    shown = [cell.strip() for cell in table[0].strip("|").split("|")][:-1]
    order = lead + list(COLUMNS)
    assert f"ten of the {total} columns" in home and len(shown) == 10
    assert shown == sorted(shown, key=order.index)             # in the order of the file
    songs = sorted(name for name in os.listdir(SAMPLE_STIMULI_DIR) if name.endswith(".mp3"))
    assert [row.split("|")[1].strip() for row in table[1:]] == songs
