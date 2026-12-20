# MIReasy: Music Analysis Toolbox

**Easy to use, accessible, and reproducible Music Information Retrieval (MIR) for researchers outside of MIR.**

MIReasy is built for researchers outside of MIR who need established audio descriptors for their stimuli.
MIReasy gives you tempo, loudness, syncopation, key, pitch, genre, mood, and more without 
writing any code. Drag and drop an audio folder or file of an experiment and it extracts the information 
using established MIR tools and produces a CSV with one row per stimulus through one interface. 
Please see the [Audio descriptors](audio_descriptors.md) page for more information on the incorporated methodologies. 

**All analysis runs locally on your computer.** The internet is needed only to install the
software and download the analysis models once. Your audio files and your results never
leave your machine.

You can work in two ways:

1. **An interactive shell** to load, analyze, and visualize audio individually, by session
   (folder of songs), or by participant (folder of sessions).

   ```bash
   mireasy --demo
   ```

   ```python
   >>> stimulus.bpm
   120.0
   >>> session.process_and_save("results")
   ```

2. **Your own Python scripts and notebooks.**

   ```python
   from mireasy import Session

   session = Session("/path/to/my_stimuli")
   session.process_and_save("results")
   ```

Both examples write a CSV with one row per song. [Using MIReasy](guide.md) has full examples for both ways.

---

## 🏁 Quick example: what do I actually get?

> *"I have 40 music stimuli for an experiment. I want the tempo, loudness, and
> spectral brightness of each one. What do I do?"*

Here is the whole way, in five steps. The example uses the five test songs that come with
MIReasy in place of the 40 stimuli, so you can repeat every step and compare your numbers.
They are in [`mireasy/sample_stimuli/`](https://github.com/Atilik/mireasy/tree/main/mireasy/sample_stimuli):
five fully synthetic test "songs" (no copyrighted audio; tempo and key are in
the filenames so you can check the tool).

### 1. Organize your data

Put all stimuli of the experiment in one folder:

```text
my_stimuli/
├── 01_steady_drums_120bpm.mp3
├── 02_syncopated_drums_95bpm.mp3
├── 03_melody_a_minor_140bpm.mp3
├── 04_chords_c_major_80bpm.mp3
└── 05_quiet_ambient_no_drums.mp3
```

- One audio file per stimulus. MIReasy reads WAV, MP3, FLAC, AIFF and OGG files, and M4A files when ffmpeg is installed.
- The file name is the name of the stimulus in the results, so give every file a clear name.
- Other files in the folder are ignored.
- Do your stimuli belong to several sessions or participants? Then use one folder per session, as in [Example 3](guide.md#example-3-a-participant).

### 2. Run MIReasy

After the [installation](installation.md), open the Terminal and launch MIReasy with your folder. You can drag the folder into the Terminal instead of typing its path.

```bash
mireasy my_stimuli
```

MIReasy opens its shell. One command computes every audio descriptor of every stimulus and writes the CSV:

```pycon
>>> session.process_and_save("results")
Processing 5 items...
⚠️  5 song(s) need Demucs drum separation for syncopation scoring.
    On a CPU this takes roughly as long as each song itself.
    Proceed? [Y/n] y
[... one progress bar per song, then a short summary of each song ...]
Processing complete.
CSV saved → results/Analysis_20-12-2026/mireasy_21-18-19.csv
```

Type `y` at the question. The last line says where the CSV is. Leave the shell with `exit()`.

`mireasy --demo` opens the same five songs without a folder of your own. [Using MIReasy](guide.md) shows everything else the shell can do.

### 3. Look at the CSV

You get a CSV with one row per stimulus and 57 columns:

| Columns | What they hold |
|---|---|
| `filename` | The stimulus. |
| `status`, `missing`, `errors` | Whether every value is there. If not: which one, and why. |
| 44 audio descriptors | Tempo, loudness, key, pitch, genre, mood, and more, grouped by topic. |
| 9 columns, from `mireasy_version` to `parameters` | How the numbers were made: the MIReasy version, the date, the models and the settings. |

Here are ten of the 57 columns for the five test songs, in the order of the file:

| filename | status | missing | errors | key | scale | bpm | syncopation_score | spectral_centroid_mean | loudness_lufs | … |
|---|---|---|---|---|---|---|---|---|---|---|
| 01_steady_drums_120bpm.mp3 | ok | | | F# | minor | 120.0 | 52 | 5247.88 | -20.21 | … |
| 02_syncopated_drums_95bpm.mp3 | ok | | | F# | major | 187.5 | 57 | 5464.39 | -17.27 | … |
| 03_melody_a_minor_140bpm.mp3 | ok | | | A | minor | 142.86 | 44 | 997.04 | -17.29 | … |
| 04_chords_c_major_80bpm.mp3 | ok | | | C | major | 81.08 | 31 | 861.42 | -16.67 | … |
| 05_quiet_ambient_no_drums.mp3 | partial | onset_ioi_mean, onset_ioi_std: only 1 onset found | | A | major | 81.08 | 0 | 250.93 | -31.24 | … |

This page cuts the numbers to two decimals. The file has all digits.

### 4. Read the values

`bpm` is your tempo, `loudness_lufs` your loudness, and `spectral_centroid_mean` your spectral
brightness.

| Column | How to read it | In the example |
|---|---|---|
| `bpm` | Tempo in beats per minute. | Song 01 has 120.0, as its name says. |
| `loudness_lufs` | Loudness of the whole file, in LUFS. Closer to 0 is louder. | The quiet song 05 has -31.24. The other four are between -20.21 and -16.67. |
| `spectral_centroid_mean` | Brightness, in Hz. Higher is brighter. | The two drum songs are above 5000. The ambient song 05 has 250.93. |
| `status` | `ok`: every descriptor has a value. `partial`: at least one descriptor has no value. `failed`: the file could not be analysed at all. | Four songs are `ok`. Song 05 is `partial`. |
| `missing` | The values that do not exist for this audio, with the reason. | Song 05: only one onset was found, so there is no time between onsets. |
| `errors` | The values that could not be computed because something went wrong, with the reason. | Empty for all five songs: nothing went wrong. |

An empty cell is not a zero. Song 05 has a `syncopation_score` of 0: the score was computed and the result is 0. Its `onset_ioi_mean` is empty: there is no value.

The [Audio descriptors](audio_descriptors.md) page explains every column: what it means, its range, how it is computed, and where the method reaches its limits.

### 5. Check the values before statistics

Every number in the CSV is an estimate, and an estimate can be wrong. The sample set is
deliberately imperfect, because real results are too. Before the numbers go into a
statistical analysis, check them:

1. **Read `status`, `missing` and `errors` first.** Every row that is not `ok` needs a look.
   Song 05 is `partial`: it has no `onset_ioi_mean`, because only one onset was found.
2. **Compare with what you already know.** If you know the tempo or the key of some stimuli,
   compare them with the CSV. Here the file names tell: songs 01, 03 and 04 come out close to
   their names (120.0, 142.86 and 81.08 bpm). File 02 shows a *double-time octave error*
   (187.5 ≈ 2 × 95): a known behavior of beat trackers on off-beat-heavy material.
3. **Listen.** Go to the stimulus and open the player: `session(2)`, then `stimulus.play()`.
   Click **Beats**. The player draws a line at every detected beat and plays a click on it,
   over the music.
4. **Ask if the descriptor fits the stimulus.** MIReasy also gives a number when the question
   makes little sense for the sound. Song 05 has no beat and still gets a tempo of 81.08.
   Beat-based descriptors are not meaningful for non-rhythmic audio like file 05, and the key
   of drums-only files (01, 02) is likewise noise. Knowing which descriptors apply to which
   stimuli is part of using MIR responsibly.
5. **Look at the confidence columns.** `key_strength`, `genre_confidence` and
   `pitch_conf_mean` go from 0 to 1 and say how sure the method was. Lower means less sure.
   The two drum songs have a `key_strength` of 0.64 and 0.66. The C major chords of song 04
   have 0.97.
6. **Look at all stimuli together.** `session.boxplot()` draws boxplots of BPM, LUFS, and
   syncopation across the session. A stimulus far from the others deserves a listen.
7. **Read the limits of the methods you use.** The table
   [How every descriptor is computed](audio_descriptors.md#how-every-descriptor-is-computed)
   has a column "Assumptions and limits" for every method.
8. **Keep the last nine columns.** They say how the numbers were made: the MIReasy version,
   the date, the models and the settings. Report them in your methods section, and
   [cite](#citing-mireasy) the tools.

---

## Features

- **Rhythm & Syncopation**: Beat and downbeat tracking using BEAT THIS!, tempo estimation (BPM), and a syncopation score inspired by Toussaint.
- **Stem Separation**: Drum separation using Demucs.
- **Timbre & Dynamics**: LUFS loudness, RMS energy, spectral irregularity, and fluctuation strength.
- **Harmony & Pitch**: Key and scale extraction (Essentia), and frame-level pitch tracking (CREPE).
- **Genre & Mood**: Pre-trained deep learning classifiers for genre, mood, and voice/instrumental detection (Essentia).
- **Interactive Player**: A built-in GUI player (`play()`) to view waveforms, spectrograms (linear/log/mel), and pitch contours, while sonifying detected beats and onsets over the audio.
- **Batch Processing**: Automatic process and save everything as CSV (`process_and_save()`).

## Citing MIReasy

If you use MIReasy in your research, please cite it:

> Kucukoglu, M. A., Provias, V., Muñoz Vidal, E., Ripollés, P., & Fuentes, M. (2026).
> *MIReasy: A music information retrieval toolbox for researchers outside MIR*
> (Version 0.1.0.dev0) [Computer software]. https://github.com/Atilik/mireasy

Please also cite the tools that computed your descriptors. They are listed on the
[Audio descriptors](audio_descriptors.md#references) page.

## Funding

This work has been supported by the National Center for Complementary and Integrative Health of the National Institutes of Health (USA) under award number R34AT012943.

## License and intended use

**MIReasy is intended for non-commercial research.** Some of the pretrained models it uses have
non-commercial restrictions or unclear licensing terms. As such, the toolbox as a whole has not
been cleared for commercial use.

MIReasy's own code is under the GNU Affero General Public License, version 3
([LICENSE.md](https://github.com/Atilik/mireasy/blob/main/LICENSE.md)).
[Dependency licenses](DEPENDENCY_LICENSES.md) lists the license of every tool and model it builds on.

```{toctree}
:hidden:
:maxdepth: 2

Installation <installation>
Using MIReasy <guide>
Audio descriptors <audio_descriptors>
API reference <api/index>
Contributing <CONTRIBUTING>
Dependency licenses <DEPENDENCY_LICENSES>
AI usage disclosure <ai_usage>
```
