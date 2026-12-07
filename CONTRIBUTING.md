# Getting help & contributing

Questions, bug reports, and ideas are all welcome, including (especially!)
from people who have never used GitHub before. This page explains how to reach
us for each situation.

## I have a question or something went wrong: what do I do?

The best way to reach us is to **open an issue** on GitHub. An "issue" is just
a public message to the developers, no programming involved:

1. Go to **<https://github.com/Atilik/mireasy/issues>**.
2. If you don't have a (free) GitHub account yet, click **Sign up** and create
   one. It takes two minutes.
3. Click the green **New issue** button.
4. Give it a short title ("Installer stops at step 3", "What does
   syncopation_score mean?") and describe what happened in the message box.
   Plain language is fine.
5. Click **Create**. We get notified and will answer in the same thread, and
   you'll get an email when we do.

Because issues are public, other researchers with the same question will find
the answer too. That's why we prefer them over private email.

## Reporting a bug

Everything above, plus these three things let us fix problems fast:

- **What you did and what you expected** (e.g. "ran `python -m mireasy
  my_folder/`, expected the shell to open, got the error below").
- **The full error message from the Terminal.** Select it, copy (⌘-C) and
  paste it into the issue's message box. Please also mention your macOS
  version and chip (** → About This Mac**).
- **Your audio format** if the problem concerns a specific file (.wav, .mp3,
  .m4a, …), but please don't upload copyrighted music itself.

## Requesting a feature

Open an issue and describe the **research use case** rather than the
implementation: "I need descriptor X per stimulus because my study does Y" helps
us more than "add function X". We maintain this tool for researchers outside
MIR, so knowing *why* shapes *what* we build.

## Contributing code (pull requests)

Developers are welcome. The workflow is standard:

1. **Fork** the repository and create a branch off `main`.
2. Set up as in the [installation guide](https://mireasy.readthedocs.io/en/latest/installation.html): a virtual environment,
   `pip install -e ".[test]"`, then `python download_models.py` (or the conda
   route with `environment.yml`, which pins the exact tested versions).
3. Make your change. Please match the surrounding code style and keep the
   test suite's design rules:
   - `python run_tests.py` must pass. The default suite is **offline and
     fast** (synthetic audio, no model downloads), and new tests should be too.
   - Anything needing networks or heavy models goes behind the
     `MIREASY_RUN_SLOW=1` gate.
   - New user-facing attributes/audio descriptors need a row in `docs/audio_descriptors.md`. The
     doc-drift tests will remind you.
4. Open a **pull request** against `main` describing what and why. For larger
   changes, open an issue first so we can discuss the approach before you
   invest time.

## Code of conduct

Be kind and constructive; assume good faith. This project serves researchers
from many disciplines. No question is too basic.
