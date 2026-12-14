# MIReasy: Music Analysis Toolbox

[![tests](https://github.com/Atilik/mireasy/actions/workflows/tests.yml/badge.svg)](https://github.com/Atilik/mireasy/actions/workflows/tests.yml)
[![codecov](https://codecov.io/gh/Atilik/mireasy/branch/main/graph/badge.svg)](https://codecov.io/gh/Atilik/mireasy)
[![docs](https://img.shields.io/readthedocs/mireasy?label=docs)](https://mireasy.readthedocs.io/en/latest/)
[![license](https://img.shields.io/github/license/Atilik/mireasy)](https://github.com/Atilik/mireasy/blob/main/LICENSE.md)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/Atilik/mireasy/blob/main/CONTRIBUTING.md)


**Easy to use, accessible, and reproducible Music Information Retrieval (MIR) for researchers outside of MIR.**

MIReasy is built for researchers outside of MIR who need established audio descriptors for their stimuli.
MIReasy gives you tempo, loudness, syncopation, key, pitch, genre, mood, and more without
writing any code. Drag and drop an audio folder or file of an experiment and it extracts the information
using established MIR tools and produces a CSV with one row per stimulus through one interface.
Please see the **References** section at the end for more information on the incorporated methodologies.

**All analysis runs locally on your computer.** The internet is needed only to install the
software and download the analysis models once. Your audio files and your results never
leave your machine.

You can work in two ways: an interactive shell to load, analyze, and visualize audio
individually, by session (folder of songs), or by participant (folder of sessions); or from
your own Python scripts and notebooks.

## 📖 Documentation

Everything is on the documentation site, **<https://mireasy.readthedocs.io>**:

- [Installation](https://mireasy.readthedocs.io/en/latest/installation.html): step by step, no terminal experience needed
- [Using MIReasy](https://mireasy.readthedocs.io/en/latest/guide.html): the interactive shell, the player, exporting a CSV
- [Audio descriptors](https://mireasy.readthedocs.io/en/latest/audio_descriptors.html): what every column means, how it is computed, and the references
- [API reference](https://mireasy.readthedocs.io/en/latest/api/index.html): for your own scripts and notebooks

## 🛠️ Install

Needs Python 3.11 to 3.14 on an Apple Silicon Mac (macOS 15+) or Linux. Windows is not supported for now.

```bash
pip install https://github.com/Atilik/mireasy/archive/refs/heads/main.zip
```

Then download the analysis models once (about 45 MB) and try MIReasy on the five test songs that come with it:

```bash
mireasy-download-models
mireasy --demo
```

To analyze your own audio: `mireasy /path/to/your/audio/`. New to the terminal? The
[installation guide](https://mireasy.readthedocs.io/en/latest/installation.html) walks you through every step.

## 🆘 Getting help

Stuck, found a bug, or unsure what an audio descriptor means? **Open an issue** at
<https://github.com/Atilik/mireasy/issues>. It's a public message to us, no
programming involved, and **[CONTRIBUTING.md](https://github.com/Atilik/mireasy/blob/main/CONTRIBUTING.md) walks you
through it click by click**.
Feature requests and pull requests are covered there too.

## ✍️ Citing MIReasy

If you use MIReasy in your research, please cite it:

> Kucukoglu, M. A., Provias, V., Muñoz Vidal, E., Ripollés, P., & Fuentes, M. (2026).
> *MIReasy: A music information retrieval toolbox for researchers outside MIR*
> (Version 0.1.0.dev0) [Computer software]. https://github.com/Atilik/mireasy

## 📚 References

mireasy stands on established open-source MIR software. If you use mireasy in your
research, please also cite the tools that computed your descriptors: they are listed on the
[Audio descriptors](https://mireasy.readthedocs.io/en/latest/audio_descriptors.html#references) page.

## Funding

This work has been supported by the National Center for Complementary and Integrative Health of the National Institutes of Health (USA) under award number R34AT012943.

## License

**MIReasy is intended for non-commercial research.** Some of the pretrained models it uses have
non-commercial restrictions or unclear licensing terms. As such, the toolbox as a whole has not
been cleared for commercial use.

MIReasy's own code is under the GNU Affero General Public License, version 3
([LICENSE.md](https://github.com/Atilik/mireasy/blob/main/LICENSE.md)).
Copyright (C) 2026 Mehmet Atilay Kucukoglu.
Details on the tools and models it builds on are in
[DEPENDENCY_LICENSES.md](https://github.com/Atilik/mireasy/blob/main/DEPENDENCY_LICENSES.md).
