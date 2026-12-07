# Using MIReasy

You can work in two ways:

1. **[The interactive shell](#-using-the-interactive-shell).** You type short commands and see the result right away. There are three examples: one song, a folder of songs, and a participant.
2. **[Your own Python scripts and notebooks](#from-your-own-python-scripts).**

---

## 💻 Using the Interactive Shell

Open a terminal and launch the tool with the path to an audio file, a session folder, or a participant folder:

| You load | Command | Example |
|---|---|---|
| one song | `mireasy /path/to/song.wav` | [Example 1](#example-1-one-song) |
| a session: a folder of songs | `mireasy /path/to/session_folder/` | [Example 2](#example-2-a-folder-of-songs) |
| a participant: a folder of session folders | `mireasy /path/to/participant_folder/` | [Example 3](#example-3-a-participant) |

You can drag the file or the folder into the Terminal instead of typing its path. This drops you into an interactive Python shell pre-loaded with your data. Leave it with `exit()` or Ctrl-D.

The three examples use the five test songs that come with MIReasy ([`mireasy/sample_stimuli/`](https://github.com/Atilik/mireasy/tree/main/mireasy/sample_stimuli)), so you can type the same lines and compare what you see.

### Example 1: one song

Launch MIReasy with one audio file. Here it is one of the test songs:

```bash
mireasy 04_chords_c_major_80bpm.mp3
```

MIReasy loads the song and shows what it knows so far:

```text
Stimulus("04_chords_c_major_80bpm.mp3")
  BPM      : (...)
  Loudness : -16.67 LUFS  (-17.18 dBFS RMS)
  RMS      : 0.120913
  Duration : 9.00s
  SR       : 44100 Hz
  Channels : mono
  Beats    : (...)

mireasy is an interactive tool built for music analysis.
Please type stimulus.help() to get started.

  stimulus         -> the loaded song
  stimulus.play()  -> open the interactive player
```

Your song is now called `stimulus`. `(...)` means "not computed yet": MIReasy computes a value the first time you ask for it. Ask for the tempo:

```pycon
>>> stimulus.bpm
81.08
```

To see and hear the song, open the interactive player:

```pycon
>>> stimulus.play()
```

You can switch between Waveform, Mel, Log, Linear, and Pitch views. Click **Beats** or **Onsets** to visualize and sonify rhythm markers directly over the audio playback. The pitch view mode in `stimulus.play()` runs CREPE pitch detection. Its result is in `stimulus.pitch_time` (seconds) and `stimulus.pitch_freq` (Hz), two long lists of numbers.

Syncopation requires isolating the drums with Demucs. The first time you ask for a syncopation score, `mireasy` asks for confirmation (`Proceed? [Y/n]`): on a CPU, separation takes roughly as long as the song itself.

```pycon
>>> stimulus.syncopation_score()
!!! This requires Demucs drum separation. On a CPU it takes roughly
    as long as the song itself.
Proceed? [Y/n] y
100%|████████████████████| 11.7/11.7 [00:05<00:00,  2.26seconds/s]
31
```

The progress bar is Demucs at work. The score goes from 0 to 100.

To compute every audio descriptor of the song and save them to a CSV file:

```pycon
>>> stimulus.process_and_save("results")
Processing 04_chords_c_major_80bpm.mp3...
Classifying 04_chords_c_major_80bpm.mp3...

WARNING: All log messages before absl::InitializeLog() is called are written to STDERR
I0000 00:00:1796677237.903500 22429717 mlir_graph_optimization_pass.cc:425] MLIR V1 optimization pass is not enabled
  Running CREPE pitch detection...
  Detecting key/scale...

  Attribute            Result
  ──────────────────── ───────────────────────────────────
  Genre                Electronic---Experimental  (26.5%)
  Vocal                instrumental
  Key                  C major  (97%)
  Mood                 relaxed (77%)
  Pitch                262.3 Hz

Processing complete.
CSV saved → results/Analysis_08-12-2026/mireasy_00-00-40.csv
```

The CSV has one row for the song. It is in the folder `results`, inside a folder named after the date. The [Audio descriptors](audio_descriptors.md) page explains every column.

The two lines that start with `WARNING` and `I0000` come from TensorFlow, one of the tools inside MIReasy. Nothing is wrong.

### Example 2: a folder of songs

A folder of audio files is a session. The five test songs are such a folder, and `--demo` opens it:

```bash
mireasy --demo
```

With your own folder, the command is `mireasy /path/to/session_folder/`.

```text
Session(path='sample_stimuli', count=5)

mireasy is an interactive tool built for music analysis.
Please type session.help() or stimulus.help() to get started.

  session          -> the full collection
  stimulus         -> currently focused item
  session(1)       -> focus on a specific item by index
  session("name")  -> focus by partial filename match
```

`session` is the whole folder. `stimulus` is one song of it, at the start the first one. List the songs:

```pycon
>>> session.print()

=== Session Summary ===
  Path   : .../mireasy/sample_stimuli
  Songs  : 5


  Songs:
    [1] 01_steady_drums_120bpm.mp3
    [2] 02_syncopated_drums_95bpm.mp3
    [3] 03_melody_a_minor_140bpm.mp3
    [4] 04_chords_c_major_80bpm.mp3
    [5] 05_quiet_ambient_no_drums.mp3
==============================
```

Ask for the tempo of the first song, go to the third song, and ask again:

```pycon
>>> stimulus.bpm
120.0
>>> session(3)

=== Stimulus Summary ===
  File     : 03_melody_a_minor_140bpm.mp3
  Duration : 8.00s
  SR       : 44100 Hz  (1ch)
  Int.LUFS : -17.29  [−70 to 0] (ITU-R BS.1770-4)
  RMS (dB) : -16.57 dBFS  [−∞ to 0]
  RMS      : 0.133451  [0–1]
  Crest    : 15.65 dB  [0–∞] (peak/RMS, dynamic range)
  BPM      : (...)
  Fluct.   : 16.01  [0–∞]
  Irreg.   : 0.4190  [0–1]
==============================

>>> stimulus.bpm
142.86
```

After `session(3)`, `stimulus` is the third song. `session("melody")` goes to the same song by a part of its file name. Everything from Example 1 works on the song you are on, for example `stimulus.play()`.

To compute every audio descriptor of every song and save one CSV file:

```pycon
>>> session.process_and_save("results")
Processing 5 items...
⚠️  5 song(s) need Demucs drum separation for syncopation scoring.
    On a CPU this takes roughly as long as each song itself.
    Proceed? [Y/n] y
100%|████████████████████| 11.7/11.7 [00:05<00:00,  2.28seconds/s]
100%|████████████████████| 11.7/11.7 [00:04<00:00,  2.40seconds/s]
100%|████████████████████| 11.7/11.7 [00:04<00:00,  2.39seconds/s]
100%|████████████████████| 11.7/11.7 [00:04<00:00,  2.40seconds/s]
100%|████████████████████| 11.7/11.7 [00:05<00:00,  2.29seconds/s]
Classifying 01_steady_drums_120bpm.mp3...

WARNING: All log messages before absl::InitializeLog() is called are written to STDERR
I0000 00:00:1796674121.594703 22362848 mlir_graph_optimization_pass.cc:425] MLIR V1 optimization pass is not enabled
  Running CREPE pitch detection...
  Detecting key/scale...

  Attribute            Result
  ──────────────────── ───────────────────────────────────
  Genre                Electronic---Minimal  (22.4%)
  Vocal                instrumental
  Key                  F# minor  (64%)
  Mood                 relaxed (50%)
  Pitch                50.4 Hz

[... the same block for each of the other four songs ...]

Processing complete.
CSV saved → results/Analysis_07-12-2026/mireasy_23-08-55.csv
```

MIReasy asks before it starts the drum separation, because that is the slow part. Type `y` or press Enter to go on. With `n` it skips the separation, and the CSV has no syncopation scores.

The CSV has one row per song. The [Audio descriptors](audio_descriptors.md) page explains every column.

### Example 3: a participant

A participant is a folder with one folder per session. This example uses the five test songs, put into two session folders:

```text
participant_01/
├── session_1/
│   ├── 01_steady_drums_120bpm.mp3
│   ├── 02_syncopated_drums_95bpm.mp3
│   └── 03_melody_a_minor_140bpm.mp3
└── session_2/
    ├── 04_chords_c_major_80bpm.mp3
    └── 05_quiet_ambient_no_drums.mp3
```

```bash
mireasy participant_01
```

```text
Loading participant from: participant_01...
Loaded 2 sessions.
Participant(path='participant_01', sessions=2)

mireasy is an interactive tool built for music analysis.
Please type participant.help(), session.help(), or stimulus.help() to get started.

  participant          -> all sessions for this participant
  session              -> currently focused session
  stimulus             -> currently focused item
  participant(1)       -> focus on a specific session
  participant("name")  -> focus session by folder name
  session(1)           -> focus on a specific item
  session("name")      -> focus by partial filename match
```

`participant` is everything. `session` is one session folder, at the start the first one. `stimulus` is one song of that session. List the sessions, go to the second one, and ask for the tempo of its first song:

```pycon
>>> participant.print()

=== Participant Summary ===
  Path     : participant_01
  Sessions : 2

  Sessions:
    [1] session_1  (3 songs)
    [2] session_2  (2 songs)
==============================

>>> participant(2)

=== Session Summary ===
  Path   : participant_01/session_2
  Songs  : 2


  Songs:
    [1] 04_chords_c_major_80bpm.mp3
    [2] 05_quiet_ambient_no_drums.mp3
==============================

>>> stimulus.bpm
81.08
```

After `participant(2)`, `session` is the second session and `stimulus` is its first song. `participant("session_1")` goes back to the first session by its folder name. Inside a session, everything from Example 2 works.

To compute every audio descriptor for all sessions and save one CSV file:

```pycon
>>> participant.process_and_save("results")
Processing 2 sessions...

⚠️  5 song(s) across all sessions need Demucs drum separation for syncopation scoring.
    On a CPU this takes roughly as long as each song itself.
    Proceed? [Y/n] y

── Session 1/2: session_1 ──
Processing 3 items...
[... three progress bars, then one block per song as in Example 2 ...]

── Session 2/2: session_2 ──
Processing 2 items...
[... two progress bars, then one block per song ...]

Processing complete.
CSV saved → results/Analysis_07-12-2026/mireasy_23-09-39.csv
'results/Analysis_07-12-2026/mireasy_23-09-39.csv'
```

You get one CSV for the whole participant. Its first column, `session`, holds the session folder of each song, and an empty row separates the sessions:

| session | filename | status | … |
|---|---|---|---|
| session_1 | 01_steady_drums_120bpm.mp3 | ok | … |
| session_1 | 02_syncopated_drums_95bpm.mp3 | ok | … |
| session_1 | 03_melody_a_minor_140bpm.mp3 | ok | … |
| | | | |
| session_2 | 04_chords_c_major_80bpm.mp3 | ok | … |
| session_2 | 05_quiet_ambient_no_drums.mp3 | partial | … |

What `status` says is explained on the [Audio descriptors](audio_descriptors.md#status-missing-values-errors-and-how-the-file-was-made) page.

### Every command

The examples show the main commands. To see every command, type `stimulus.help()`, `session.help()` or `participant.help()` in the shell.

---

## From your own Python scripts

The same three cases work from a Python script or a notebook, without the shell. You load the audio yourself, and then use the same commands as in the shell:

| You load | Line | Example |
|---|---|---|
| one song | `stimulus = Stimulus("song.wav")` | [Python example 1](#python-example-1-one-song) |
| a session: a folder of songs | `session = Session("session_folder")` | [Python example 2](#python-example-2-a-folder-of-songs) |
| a participant: a folder of session folders | `participant = Participant("participant_folder")` | [Python example 3](#python-example-3-a-participant) |

The examples use the same five test songs as the shell examples above.

### Python example 1: one song

```python
from mireasy import Stimulus

stimulus = Stimulus("04_chords_c_major_80bpm.mp3")
print(stimulus.bpm)

stimulus.process_and_save("results")
print(stimulus.key, stimulus.scale)
```

This prints:

```text
81.08
Processing 04_chords_c_major_80bpm.mp3...
100%|████████████████████| 11.7/11.7 [00:05<00:00,  2.18seconds/s]
Classifying 04_chords_c_major_80bpm.mp3...

WARNING: All log messages before absl::InitializeLog() is called are written to STDERR
I0000 00:00:1796676433.976685 22408338 mlir_graph_optimization_pass.cc:425] MLIR V1 optimization pass is not enabled
  Running CREPE pitch detection...
  Detecting key/scale...

  Attribute            Result
  ──────────────────── ───────────────────────────────────
  Genre                Electronic---Experimental  (26.5%)
  Vocal                instrumental
  Key                  C major  (97%)
  Mood                 relaxed (77%)
  Pitch                262.3 Hz

Processing complete.
CSV saved → results/Analysis_07-12-2026/mireasy_23-47-16.csv
C major
```

`stimulus.bpm` gives the tempo as a number, so you can use it in your own code. `process_and_save` computes every audio descriptor and writes the CSV, as in the shell. After that every value is ready. The last line prints the key and the scale.

### Python example 2: a folder of songs

Here `my_songs` is a folder with the five test songs:

```python
from mireasy import Session

session = Session("my_songs")

for stimulus in session.items:
    print(stimulus.audio_file_name, stimulus.bpm)

session.process_and_save("results")
```

`session.items` is the list of the songs in the folder. This prints:

```text
01_steady_drums_120bpm.mp3 120.0
02_syncopated_drums_95bpm.mp3 187.5
03_melody_a_minor_140bpm.mp3 142.86
04_chords_c_major_80bpm.mp3 81.08
05_quiet_ambient_no_drums.mp3 81.08
Processing 5 items...
⚠️  5 song(s) need Demucs drum separation for syncopation scoring.
    On a CPU this takes roughly as long as each song itself.
    Proceed? [Y/n] y
[... five progress bars, then one block per song as in Example 2 ...]
Processing complete.
CSV saved → results/Analysis_07-12-2026/mireasy_23-48-03.csv
```

The script stops at the question and waits for your answer, as the shell does. In a notebook, the question comes with a box to type the answer in.

A script that runs with nobody at the keyboard, for example a job on a cluster, cannot answer. For such a script, use `partial_process_save` and name the groups you want. It never asks. With all six groups it computes the same as `process_and_save`:

```python
session.partial_process_save("results", rhythm=True, syncopation=True, genre=True,
                             pitch=True, key=True, spectral=True)
```

### Python example 3: a participant

Here `participant_01` is the folder from [Example 3](#example-3-a-participant):

```python
from mireasy import Participant

participant = Participant("participant_01")

for session in participant.sessions:
    for stimulus in session.items:
        print(session.folder_path, stimulus.audio_file_name, stimulus.bpm)

participant.process_and_save("results")
```

`participant.sessions` is the list of the sessions. This prints:

```text
Loading participant from: participant_01...
Loaded 2 sessions.
participant_01/session_1 01_steady_drums_120bpm.mp3 120.0
participant_01/session_1 02_syncopated_drums_95bpm.mp3 187.5
participant_01/session_1 03_melody_a_minor_140bpm.mp3 142.86
participant_01/session_2 04_chords_c_major_80bpm.mp3 81.08
participant_01/session_2 05_quiet_ambient_no_drums.mp3 81.08
Processing 2 sessions...

⚠️  5 song(s) across all sessions need Demucs drum separation for syncopation scoring.
    On a CPU this takes roughly as long as each song itself.
    Proceed? [Y/n] y

── Session 1/2: session_1 ──
Processing 3 items...
[... three progress bars, then one block per song ...]

── Session 2/2: session_2 ──
Processing 2 items...
[... two progress bars, then one block per song ...]

Processing complete.
CSV saved → results/Analysis_07-12-2026/mireasy_23-48-53.csv
```

The CSV is the same as in Example 3: one file for the whole participant, with the `session` column.

### More commands

```python
# Also save the time series as an .npz file
stimulus.process_and_save(timeseries=True)

# Compute only the selected groups and save a CSV.
# Groups: rhythm (beats and BPM, fast), syncopation (Demucs, slow),
# genre, pitch, key, spectral
stimulus.partial_process_save(rhythm=True, pitch=True)

# Selected groups work at every level
session.partial_process_save(rhythm=True)

# Mean fluctuation and mean spectral irregularity across the songs
session.average_fluctuation
session.average_irregularity
```

The shell and a script use the same objects, so the commands are the same. One difference: in a script, pick a song with `stimulus = session[3]` or `stimulus = session["melody"]`. `session(3)` only prints the summary of the song there.

The [API reference](api/index.md) lists every command, and the meaning of every column is on the [Audio descriptors](audio_descriptors.md) page.
