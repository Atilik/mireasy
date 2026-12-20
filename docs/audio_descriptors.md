# Audio descriptors

**mireasy** is a Music Information Retrieval (MIR) toolbox for analyzing audio. It extracts musical features from audio files and exports them as CSV for downstream analysis.

---

## Feature Reference

The audio descriptors are organized into four topics commonly used in cognitive
neuroscience / psychology MIR research (cf. Salakka et al., 2021):
**pitch & tonality**, **temporal**, **timbre**, and **loudness & other**.
The CSV export follows the same order.

---

## 1. Pitch & Tonality

Aspects representing the musical scales, dominant notes, and melodic content.

### Key & Scale

| Attribute | Range | Description |
|-----------|-------|-------------|
| `.key` | C, C#, D, … B | Detected musical key (Essentia). |
| `.scale` | major / minor | Detected scale. |
| `.key_strength` | 0–1 | Confidence in the key detection. Higher = more tonal clarity. |

Key detection uses Essentia's `KeyExtractor` with its default key profiles (`bgate`). These profiles were built from electronic dance music (Faraldo et al., 2017).

### Pitch (CREPE)

Pitch detection uses **CREPE** (Kim et al., 2018), a deep learning model for monophonic pitch estimation.

| Attribute | Range | Unit | Description |
|-----------|-------|------|-------------|
| `.pitch` | ~50–2000 | Hz | **Median pitch** across voiced frames (confidence > 0.5). |
| `.pitch_mean` | ~50–2000 | Hz | **Mean pitch** across voiced frames. |
| `.pitch_std` | Hz | Hz | **Std deviation of pitch.** Describes pitch range, low = monotone, high = wide melodic range. |
| `.pitch_conf_mean` | 0–1 | n/a | **Mean CREPE confidence.** How confident the model is that each frame is pitched. High = clear pitched content, low = noisy/unpitched. |
| `.pitch_conf_std` | 0–1 | n/a | **Std deviation of pitch confidence.** High = mixture of pitched and unpitched sections. |

> **What do the numbers mean?**
> - Pitch of **440 Hz** = A4 (concert pitch)
> - Pitch of **130 Hz** = C3 (male vocal range)
> - Pitch of **1000 Hz** = B5 (high soprano range)
> - `pitch_std` of **50 Hz** = narrow range; **200+ Hz** = wide melodic movement

---

## 2. Temporal (Rhythm & Tempo)

Time-related aspects of the songs: beat, tempo, meter, rhythmic emphasis.

### Beat & Tempo

| Attribute | Range | Unit | Description |
|-----------|-------|------|-------------|
| `.bpm` | ~30–300 | BPM | **Beats per minute** from BEAT THIS! beat tracking (median inter-beat interval). |
| `.meter` | 2, 3, 4 | beats/bar | Detected time signature numerator (e.g., 4 for 4/4). |
| `.beat_times` | n/a | seconds | Numpy array of detected beat timestamps. |
| `.onset_times` | n/a | seconds | Numpy array of detected onset (note attack) timestamps. Requires `.detect_onsets()`. |
| `.beat_ioi_mean` | seconds | s | **Mean inter-beat interval.** The average time between consecutive beats. Related to BPM: `IOI ≈ 60/BPM`. |
| `.beat_ioi_std` | seconds | s | **Std deviation of inter-beat intervals.** Describes **tempo stability**: low = steady tempo, high = tempo fluctuations or rubato. |
| `.onset_ioi_mean` | seconds | s | **Mean inter-onset interval.** Average time between note attacks. |
| `.onset_ioi_std` | seconds | s | **Std deviation of inter-onset intervals.** Describes **rhythmic regularity**: low = metronomic, high = varied rhythmic patterns. |

> **What do the numbers mean?**
> - `beat_ioi_mean` of **0.5s** = 120 BPM
> - `beat_ioi_std` of **0.01s** = very stable tempo
> - `beat_ioi_std` of **0.1s** = significant tempo variation

### Syncopation

| Attribute | Range | Unit | Description |
|-----------|-------|------|-------------|
| `.toussaint_syncopation_score` | 0–100 | score | **A syncopation score inspired by Toussaint (2002)** using standard beat grid (4/4 assumed). Describes how far the drum hits fall from the strong positions of the bar. 0 = every hit is on the downbeat, 100 = every hit is on the weakest sixteenth positions. |
| `.toussaint_syncopation_score_meter` | 0–100 | score | **Meter-aware syncopation score.** Same algorithm but uses detected downbeats and meter for accurate bar alignment. |

**How it works:**
1. Separate the drums (Demucs) and detect the drum hits
2. Place each hit on a grid of sixteenth notes between the detected beats
3. Give each position a weight: downbeat 5, beat three 4, beats two and four 3, eighth notes 2, sixteenth notes 1. These are the metrical weights of Lerdahl & Jackendoff (1983), as used by Toussaint (2002)
4. Score = average of (5 minus weight) over all hits, scaled to 0–100

Toussaint (2002) adds up the same weights to get a "metric complexity". Our score is the average per hit, so it is not the same number.

> **What do the numbers mean?** (computed with this formula)
> - **0**: only the downbeat
> - **31**: quarter notes on every beat
> - **53**: straight eighth notes
> - **60**: son clave
> - **77**: straight sixteenth notes
> - **100**: only the off sixteenth positions
>
> A steady pattern with many fast notes also scores high. Compare stimuli with a similar note density.

> **CSV mapping:** `.toussaint_syncopation_score` is saved as column `syncopation_score`,
> and `.toussaint_syncopation_score_meter` as column `syncopation_score_meter`.
> Both columns are exported at every level (stimulus, session, participant).

### Fluctuation

| Attribute | Range | Description |
|-----------|-------|-------------|
| `.fluctuation` | 0 to ∞ | **Fluctuation strength.** Describes how much the level in the frequency bands changes over time, with most weight on changes around 4 times per second. |

**How it works:**
1. Compute a mel spectrogram (40 bands, 23ms frames) in decibels
2. Cut it into 6-second sequences, as in Pampalk et al. (2002)
3. For each sequence, take the FFT of each band to get the modulation spectrum up to 10 Hz
4. Weight by the Fastl psychoacoustic model: `w(f) = 1/(f/4 + 4/f)` (peak at 4 Hz)
5. Take the median over all sequences, then sum across bands

This is a simplified version of the method of Pampalk et al. (2002). It uses 40 mel bands and decibels instead of their 20 Bark bands and full loudness model, and it skips their filtering steps. Their paper describes a pattern. The single number is our own summary of that pattern.

Because of the 6-second sequences, the value does not depend on the length of the file. A file shorter than 6 seconds is analysed as one shorter sequence. Its value comes out higher, so compare such files only with files of the same length.

> **What do the numbers mean?** (values from test files)
> - **0**: silence, a steady tone
> - **~2.5**: white noise
> - **3 to 5**: three orchestral recordings
> - **15 to 25**: the two drum loops and the melody of the demo songs

Session/participant aggregate: `session.average_fluctuation`, `participant.average_fluctuation`.

---

## 3. Timbre

The "quality" or "texture" of the sound, shape and distribution of spectral energy. All per-frame features are summarized as mean ± std.

### Spectral Features (librosa)

| Attribute | Range | Unit | Description |
|-----------|-------|------|-------------|
| `.spectral_centroid_mean/std` | 0 to sr/2 | Hz | **"Brightness"**: the weighted mean of frequencies. Higher = brighter/tinnier sound, lower = darker/warmer. |
| `.spectral_bandwidth_mean/std` | 0 to sr/2 | Hz | **Frequency spread** around the centroid. Narrow = pure/tonal, wide = noisy/rich timbre. |
| `.spectral_rolloff_mean/std` | 0 to sr/2 | Hz | **Energy concentration**: frequency below which 85% of spectral energy sits. High = treble-heavy, low = bass-heavy. |
| `.spectral_flatness_mean/std` | 0 to 1 | n/a | **Tonality descriptor.** 0 = pure tone (all energy in one frequency), 1 = white noise (energy spread equally). |
| `.zcr_mean/std` | 0 to 1 | n/a | **Zero-crossing rate**: how often the signal crosses zero amplitude per frame. High = noisy/percussive, low = smooth/tonal. |

> **What do the numbers mean?**
> - Centroid of **1000 Hz** = warm/dark sound; **4000+ Hz** = bright/harsh
> - Flatness of **0.01** = very tonal (e.g., flute); **0.3+** = noisy (e.g., hi-hat)
> - ZCR of **0.02** = low-frequency tonal; **0.2+** = percussive/noisy

### Spectral Irregularity

| Attribute | Range | Description |
|-----------|-------|-------------|
| `.irregularity` | 0 to ~1 | **Spectral irregularity**: describes how much the level differs between neighboring frequency bins. |

**How it works:**

For each frame, compute: `irregularity = Σ(aₖ − aₖ₊₁)² / Σ(aₖ²)`

where `aₖ` is the amplitude of the k-th frequency bin. The result is the average over all frames.

This is the formula of Jensen (1999), applied to all frequency bins. Jensen applies it to the harmonics of a note, so the numbers are not comparable with the ones in that work.

> **What do the numbers mean?** (values from test files)
> - **0**: flat spectrum (a click)
> - **~0.25**: white noise
> - **~0.3–0.5**: music (orchestral recordings and the demo songs)
> - **~0.64**: pure sine tone

> **CSV mapping:** `.irregularity` is saved as column `spectral_irregularity`.

Session/participant aggregate: `session.average_irregularity`, `participant.average_irregularity`.

---

## 4. Loudness & Other

Basic descriptors that don't fit the three categories above but are always useful: file properties, loudness/energy, and semantic classification.

### Audio Properties

| Attribute | Type | Range | Description |
|-----------|------|-------|-------------|
| `.duration` | float | seconds | Duration of the audio file |
| `.sr` | int | Hz | Sample rate |
| `.n_channels` | int | 1 or 2 | Number of audio channels (mono/stereo) |

### Loudness

| Attribute | Range | Unit | Description |
|-----------|-------|------|-------------|
| `.loudness_lufs` | −70 to 0 | LUFS | **Integrated loudness** per ITU-R BS.1770-4. Describes perceived loudness over the entire file. −14 LUFS is a common streaming target. More negative = quieter. NaN for clips shorter than the 400 ms gating block. |
| `.loudness_rms_db` | −∞ to 0 | dBFS | **RMS level in decibels** relative to full scale. 0 dBFS = maximum digital level. Typical music sits around −10 to −20 dBFS. |
| `.rms` | 0 to 1 | linear | **Mean RMS energy** (librosa). Linear amplitude descriptor. Higher = louder. |
| `.crest_factor_db` | 0 to ~30 | dB | **Crest factor**: peak level divided by RMS level, in dB: a dynamic-range descriptor. Sustained or heavily compressed material (a pad, limited pop) sits around 3–8 dB; sparse, transient material (solo drums, plucked notes with silence between) reaches 15–25 dB. A pure sine is 3.01 dB. NaN for silence. |

> **What do the numbers mean?**
> - LUFS of **−14** ≈ Spotify loudness normalization target
> - LUFS of **−23** ≈ broadcast standard (EBU R128)
> - LUFS of **−6** ≈ very loud, heavily compressed master

### Genre, Voice, & Mood (Essentia)

Classification uses **Essentia** neural network models with Discogs-EffNet embeddings.

| Attribute | Range | Description |
|-----------|-------|-------------|
| `.genre` | string | Top predicted genre from Discogs taxonomy (~400 genres). Equal to `genre_top5[0]`'s label. |
| `.genre_top5` | list | Top 5 genre predictions as `(label, confidence)` pairs, confidence in [0–1]. |
| `.voice_instrumental` | "voice" / "instrumental" | Whether the track contains vocals. |
| `.mood` | dict, values 0–1 | Mood probabilities: `happy`, `sad`, `aggressive`, `relaxed`. Each value comes from its own classifier, so the four do not add up to 1. |

> **CSV mapping:** the CSV keeps only the **top-1** prediction of `genre_top5`:
> column `genre` = `genre_top5[0]` label, column `genre_confidence` =
> `genre_top5[0]` confidence. The full top-5 list is available on the
> `Stimulus` object (`stimulus.genre_top5`) but is not exported to CSV.

> **What do the numbers mean?**
> - Genre confidence of **0.8** = high confidence (80%)
> - Genre confidence of **0.3** = ambiguous genre
> - Mood `happy: 0.7, relaxed: 0.2` = predominantly happy

---

## Status, missing values, errors and how the file was made

Every exported CSV also says how each file went and how the numbers were made.

| Column | Meaning |
|--------|---------|
| `status` | `ok`: every descriptor that was asked for has a value. `partial`: the file was read, but at least one descriptor has no value. `failed`: the file could not be analysed at all. |
| `missing` | The cells whose value does not exist for this audio, by column name, with the reason. Example: `bpm, meter, beat_ioi_mean, beat_ioi_std: fewer than 2 beats found`. |
| `errors` | The cells that could not be computed because something went wrong, by column name, with the reason. Example: a model file is not installed. For a file with status `failed`, the reason is here. |
| `mireasy_version` | The MIReasy version that wrote the file. |
| `analysis_date` | Date and time of the export. |
| `beat_model`, `separation_model`, `classifier_models`, `pitch_model`, `key_method` | The model or method behind the descriptors. Each of these columns is only there when the file holds descriptors that come from it. |
| `software_versions` | The versions of Python and of the analysis packages. |
| `parameters` | The settings that were used, as `name=value` pairs. |

How to read a cell:

- **A number, also 0:** a real value.
- **An empty cell that is named in `missing`:** the value does not exist for this audio, for example a tempo when fewer than 2 beats were found.
- **An empty cell that is named in `errors`:** the value could not be computed. Fix the reason and run it again.
- **No column:** the descriptor was not asked for.
- **Status `failed`:** the file could not be read. It still has a row, so no file goes missing from the CSV.

A file counts as silent only when every one of its samples is exactly zero. A silent file is not analysed. Its row holds the facts about the file, and `missing` says "all descriptors: the file is silent (all samples are zero)".

The columns always come in the same order.

---

## Time Series Export

All time-series data can be saved as a NumPy `.npz` archive:

```python
s.save_timeseries()
# or
s.process_and_save(timeseries=True)
```

**Loading saved time series:**
```python
import numpy as np
data = np.load("song_timeseries.npz")

# List all arrays
print(data.files)

pitch = data["pitch_freq"]
centroid = data["spectral_centroid"]
```

**Arrays saved:**
| Key | Description |
|-----|-------------|
| `pitch_time` | CREPE time axis (seconds) |
| `pitch_freq` | CREPE pitch estimates (Hz) |
| `pitch_conf` | CREPE confidence [0–1] |
| `beat_times` | Beat timestamps (seconds) |
| `onset_times` | Onset timestamps (seconds) |
| `spectral_centroid` | Per-frame spectral centroid (Hz) |
| `spectral_bandwidth` | Per-frame spectral bandwidth (Hz) |
| `spectral_rolloff` | Per-frame spectral rolloff (Hz) |
| `spectral_flatness` | Per-frame spectral flatness [0–1] |
| `zcr` | Per-frame zero-crossing rate [0–1] |

---

## CSV Output

Running `.process_and_save()` generates a CSV with one row per audio file. All numeric values are stored at **full precision** (no rounding). Columns appear grouped by topic, in this order:

**File identity:**
`filename`, `duration`, `sr`, `n_channels`

**1. Pitch & tonality:**
`key`, `scale`, `key_strength`, `pitch_median_hz`, `pitch_mean_hz`, `pitch_std_hz`, `pitch_conf_mean`, `pitch_conf_std`

**2. Temporal:**
`bpm`, `meter`, `n_beats`, `n_onsets`, `beat_ioi_mean`, `beat_ioi_std`, `onset_ioi_mean`, `onset_ioi_std`, `syncopation_score`, `syncopation_score_meter`, `fluctuation`

**3. Timbre:**
`spectral_irregularity`, `spectral_centroid_mean`, `spectral_centroid_std`, `spectral_bandwidth_mean`, `spectral_bandwidth_std`, `spectral_rolloff_mean`, `spectral_rolloff_std`, `spectral_flatness_mean`, `spectral_flatness_std`, `zcr_mean`, `zcr_std`

**4. Loudness & other:**
`loudness_lufs`, `loudness_rms_db`, `rms`, `crest_factor_db`, `genre`, `genre_confidence`, `voice_instrumental`, `mood_happy`, `mood_sad`, `mood_aggressive`, `mood_relaxed`

**Attribute to CSV column mapping** (where names differ):

| Stimulus attribute | CSV column |
|--------------------|------------|
| `.toussaint_syncopation_score` | `syncopation_score` |
| `.toussaint_syncopation_score_meter` | `syncopation_score_meter` |
| `.pitch` (median, voiced frames) | `pitch_median_hz` |
| `.pitch_mean` / `.pitch_std` | `pitch_mean_hz` / `pitch_std_hz` |
| `.genre_top5[0]` label | `genre` |
| `.genre_top5[0]` confidence | `genre_confidence` |
| `.irregularity` | `spectral_irregularity` |
| `.mood` dict | `mood_happy`, `mood_sad`, `mood_aggressive`, `mood_relaxed` |

---

## How every descriptor is computed

One row per method. Every column of the CSV is named in the column "How MIReasy uses it".

| Method | What it does | Type of algorithm or model | How MIReasy uses it | Assumptions and limits | Reference |
|--------|--------------|----------------------------|---------------------|------------------------|-----------|
| [BEAT THIS!](https://github.com/CPJKU/beat_this) | Finds the beats and the downbeats in the audio. | Neural network (convolutions and transformers), trained on many datasets that include solo instruments, pieces with changing time signatures and classical music. It runs without the usual DBN step that forces a tempo and a meter. | Checkpoint `final0`. `n_beats` is the number of beats. `bpm` is 60 divided by the median time between beats. `meter` is the most common number of beats between two downbeats (2, 3 or 4). `beat_ioi_mean` and `beat_ioi_std` are the mean and the spread of the time between beats. The beats are also the grid for the syncopation score. | Made for music with a beat. Nothing forces a tempo range, so it can report double or half the tempo. Its authors write that it can still fail, mostly for difficult and less common genres. `bpm` is one number, so tempo changes are not shown. `meter` is set to 4 when fewer than 2 downbeats are found, or when the count is not 2, 3 or 4. | Foscarin et al. (2024) |
| [Demucs](https://github.com/adefossez/demucs), model `htdemucs` | Separates a song into drums, bass, vocals and the rest. | Neural network (Hybrid Transformer Demucs: one branch works on the waveform and one on the spectrogram, joined by a transformer), trained on MUSDB HQ and 800 more songs. | Only the drum track is used. The onsets are detected on it, for `n_onsets`, the onset intervals and the two syncopation scores. Random shifts are turned off, so the same file always gives the same drum track. MIReasy runs the model with ONNX Runtime. It cuts the song into pieces and joins them exactly as Demucs does, so the drum track matches the one from Demucs on PyTorch (the samples differ by about 0.0001). | Made for songs with drums, bass and vocals, like its training songs. When a song has no drums, the drum track holds leftovers of other instruments, and onsets found there are not drum hits. On a CPU it takes about as long as the song. | Rouard et al. (2023), Défossez (2021) |
| [Essentia](https://essentia.upf.edu) KeyExtractor | Estimates the key and the scale (major or minor) of the file. | Signal processing, no trained model. It adds up the energy of each of the 12 pitch classes and compares the result with key profiles. | Default settings, with the key profile `bgate`. Gives `key`, `scale` and `key_strength` (how well the best profile fits, from 0 to 1). | One key for the whole file, so key changes are not seen. Only major or minor. The `bgate` profiles were built from electronic dance music, so other styles may be estimated less well. Assumes the 12 notes of Western tuning, with A at 440 Hz. For audio without clear notes (drums, noise) the key means nothing: check `key_strength`. | Bogdanov et al. (2013), Faraldo et al. (2017) |
| CREPE, through Essentia, model `crepe-medium-1` | Estimates the pitch (fundamental frequency) over time. | Neural network (convolutional) that works on the waveform at 16 kHz. It gives one pitch value and one confidence value every 10 ms. | A frame counts as pitched when its confidence is above 0.5. `pitch_median_hz`, `pitch_mean_hz` and `pitch_std_hz` are computed over the pitched frames. `pitch_conf_mean` and `pitch_conf_std` are computed over all frames. | Made for monophonic sound, which is one note at a time. For music with several notes at once, the value follows the strongest line or means nothing. The numbers depend on the 0.5 threshold. When no frame passes it, no pitch is reported. | Kim et al. (2018) |
| [Essentia models](https://essentia.upf.edu/models.html) on Discogs-EffNet | Predict a genre, four moods, and voice or instrumental. | Neural networks. One network (EfficientNet, trained on Discogs data) turns the audio into an embedding. Small classifiers read it: one for 400 Discogs styles, four yes or no mood models (happy, sad, aggressive, relaxed) and one for voice or instrumental. | `genre` is the most likely style and `genre_confidence` its probability. `voice_instrumental` is the more likely of the two labels. `mood_happy`, `mood_sad`, `mood_aggressive` and `mood_relaxed` are the probabilities of four separate models, so they do not add up to 1. | Needs at least about 2.1 s of audio. The genre labels are the Discogs styles, learned from released music, so unusual or synthetic sounds still get a label. The model files report ROC-AUC 0.95 and PR-AUC 0.21 for the 400 styles. Each mood model was trained on 230 to 446 tracks, and the voice model on 1000 excerpts. A probability is the output of a model, not a rating by listeners. | Alonso-Jiménez et al. (2020, 2022) |
| [pyloudnorm](https://github.com/csteinmetz1/pyloudnorm) | Gives the integrated loudness of the file. | Signal processing after the broadcast standard ITU-R BS.1770-4: a K-weighting filter, the energy of 400 ms blocks, and gating that leaves out quiet blocks. | `loudness_lufs`, one value for the whole file, in LUFS. | Needs at least 0.4 s of audio. Audio below the gate of the standard (−70 LUFS) has no value. It tells how loud a file is next to other files, not how loud it was for a listener. That depends on the playback volume. | Steinmetz & Reiss (2021), ITU-R BS.1770-4 (2015) |
| [librosa](https://librosa.org) | Loads the audio, computes the spectral descriptors and detects onsets. | Signal processing on the short-time Fourier transform (window of 2048 samples, step of 512). | Every file is resampled to 44.1 kHz, so `sr` is 44100. `duration` and `n_channels` come from the loaded file. `spectral_centroid_mean/std`, `spectral_bandwidth_mean/std`, `spectral_rolloff_mean/std` (85 %), `spectral_flatness_mean/std` and `zcr_mean/std` are the mean and the spread over all frames of the mono mix. Onsets are detected on the drum track from Demucs, after a low-pass filter at 1500 Hz and with a fixed threshold. They give `n_onsets`, `onset_ioi_mean` and `onset_ioi_std`. | The mean and the spread cover the whole file, so quiet passages and fades are part of the numbers. The values change with the audio format: MP3 removes high frequencies. Compare files of the same format. The fixed onset threshold can miss soft hits and can count noise. | McFee et al. (2015) |
| Syncopation score (MIReasy) | Says how far the drum hits fall from the strong positions of the bar, as one number from 0 to 100. | A rule with fixed weights, no trained model. The weights are those of Lerdahl & Jackendoff, as used by Toussaint. | The drum onsets are placed on a grid of sixteenth notes between the beats. Each grid position has a weight, from 5 for the downbeat to 1 for a sixteenth note. For each bar, the mean of (5 minus weight) over the hits is taken. The score is 25 times the mean over the bars. `syncopation_score` assumes 4/4 and counts the bars from the first beat. `syncopation_score_meter` uses the detected downbeats and meter. | Needs drums and a steady beat. It stands on three other steps (beats, drum separation, onsets), so their errors carry over: a double tempo changes the grid. Bars without hits count as 0. Triplets and swing are forced onto the sixteenth grid. It is not the number that Toussaint calls "metric complexity". For hi-hat patterns the score comes out too high ([open issue](https://github.com/Atilik/mireasy/issues/20)). | Toussaint (2002), Lerdahl & Jackendoff (1983) |
| Fluctuation (MIReasy) | Says how strongly the level in the frequency bands goes up and down over time. | Signal processing. A simplified version of the method of Pampalk et al. | A mel spectrogram in decibels (40 bands) is cut into sequences of 6 seconds. For each band, the strength of the level changes between 0 and 10 Hz is taken, with most weight around 4 Hz. The median over the sequences is then reduced to one number, `fluctuation`. | It is simplified: 40 mel bands in decibels where the original uses 20 Bark bands and a loudness model, and without its filtering steps. The original result is a pattern, ours is one number. So the values cannot be compared with other tools. A file shorter than 6 s is analysed as one shorter sequence and gives a higher value. There is no upper limit. | Pampalk et al. (2002) |
| Spectral irregularity (MIReasy) | Says how much the level differs between neighbouring frequencies. | A formula on the spectrum, from Jensen. | For each frame of the spectrum (window of 2048 samples), the squared differences between neighbouring frequency bins are added up and divided by the sum of squares. `spectral_irregularity` is the mean over the frames. | Jensen applies the formula to the harmonics of one note. Here it runs on all frequency bins of the whole mix, so the values cannot be compared with that work. The value depends on the window size. | Jensen (1999) |
| Level statistics (MIReasy) | Give the RMS level and the crest factor of the file. | Plain formulas, no model. | `rms` is the mean RMS over the frames of the mono mix. `loudness_rms_db` is the RMS level of the whole signal in dBFS. `crest_factor_db` is the peak level divided by the RMS level, in dB. | These are levels of the samples in the file, not loudness as a listener hears it. A single click raises the crest factor a lot. | standard definitions |

Tools that compute no descriptor: [mir_eval](https://github.com/craffel/mir_eval) (Raffel et al., 2014) makes the click sounds in the player. [NumPy](https://numpy.org) (Harris et al., 2020, *Nature*), [SciPy](https://scipy.org) (Virtanen et al., 2020, *Nature Methods*), [PyTorch](https://pytorch.org) (Paszke et al., 2019, *NeurIPS*), [ONNX Runtime](https://onnxruntime.ai), [Matplotlib](https://matplotlib.org) (Hunter, 2007) and [python-sounddevice](https://python-sounddevice.readthedocs.io) are the general tools underneath.

---

## References

If you use MIReasy in your research, please also cite the tools that computed your
descriptors. The table above says which paper belongs to which descriptor.

- Alonso-Jiménez, P., Bogdanov, D., Pons, J., & Serra, X. (2020). TensorFlow audio models in Essentia. *Proceedings of ICASSP 2020*.
- Alonso-Jiménez, P., Serra, X., & Bogdanov, D. (2022). Music representation learning based on editorial metadata from Discogs. *Proceedings of the 23rd International Society for Music Information Retrieval Conference (ISMIR)*.
- Bogdanov, D., Wack, N., Gómez, E., Gulati, S., Herrera, P., Mayor, O., Roma, G., Salamon, J., Zapata, J. R., & Serra, X. (2013). Essentia: An audio analysis library for music information retrieval. *Proceedings of the 14th International Society for Music Information Retrieval Conference (ISMIR)*, 493–498.
- Défossez, A. (2021). Hybrid spectrogram and waveform source separation. *Proceedings of the ISMIR 2021 Workshop on Music Source Separation (MDX)*.
- Faraldo, Á., Jordà, S., & Herrera, P. (2017). A multi-profile method for key estimation in EDM. *Proceedings of the 2017 AES International Conference on Semantic Audio*.
- Foscarin, F., Schlüter, J., & Widmer, G. (2024). Beat This! Accurate beat tracking without DBN postprocessing. *Proceedings of the 25th International Society for Music Information Retrieval Conference (ISMIR)*.
- ITU-R BS.1770-4 (2015). Algorithms to measure audio programme loudness and true-peak audio level.
- Jensen, K. (1999). *Timbre Models of Musical Sounds* (Rapport 99/7). University of Copenhagen.
- Kim, J. W., Salamon, J., Li, P., & Bello, J. P. (2018). CREPE: A convolutional representation for pitch estimation. *Proceedings of ICASSP 2018*.
- Lerdahl, F., & Jackendoff, R. (1983). *A Generative Theory of Tonal Music*. MIT Press.
- McFee, B., Raffel, C., Liang, D., Ellis, D. P. W., McVicar, M., Battenberg, E., & Nieto, O. (2015). librosa: Audio and music signal analysis in Python. *Proceedings of the 14th Python in Science Conference (SciPy)*, 18–25.
- Pampalk, E., Rauber, A., & Merkl, D. (2002). Content-based organization and visualization of music archives. *Proceedings of ACM Multimedia 2002*, 570–579.
- Raffel, C., McFee, B., Humphrey, E. J., Salamon, J., Nieto, O., Liang, D., & Ellis, D. P. W. (2014). mir_eval: A transparent implementation of common MIR metrics. *Proceedings of the 15th International Society for Music Information Retrieval Conference (ISMIR)*.
- Rouard, S., Massa, F., & Défossez, A. (2023). Hybrid Transformers for music source separation. *Proceedings of ICASSP 2023*.
- Salakka, I., Pitkäniemi, A., Pentikäinen, E., Mikkonen, K., Saari, P., Toiviainen, P., & Särkämö, T. (2021). What makes music memorable? Relationships between acoustic musical features and music-evoked emotions and memories in older adults. *PLoS ONE, 16*(5), e0251692.
- Steinmetz, C. J., & Reiss, J. D. (2021). pyloudnorm: A simple yet flexible loudness meter in Python. *150th Convention of the Audio Engineering Society*.
- Toussaint, G. T. (2002). A mathematical analysis of African, Brazilian, and Cuban clave rhythms. *Proceedings of BRIDGES: Mathematical Connections in Art, Music and Science*, 157–168.
- Toussaint, G. T. (2013). *The Geometry of Musical Rhythm: What Makes a "Good" Rhythm Good?* CRC Press.
