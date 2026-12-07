# astral-age-makefun

[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/mugnimaestra/astral-age-makefun/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/mugnimaestra/astral-age-makefun/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

**Astral Age: The Seventh Prism** — a 60-second vertical (1080×1920) 1980s New Age space magic fantasy pilot (`video.mp4`) and its 8-still contact sheet (`keyframes.jpg`), built end-to-end with original characters, original airbrushed cosmic artwork, animated sacred-geometry chrome overlays, and an original synthesized 80s New Age cosmic synth soundtrack.

## What is in this repository

- `main.py` — Standard-library Python 3.13 sandbox entrypoint that copies `keyframes.jpg` to `/output/entry.png` and prints its path.
- `video.mp4` — 60.0-second vertical 1080×1920 H.264 + AAC pilot video (8 animated 7.5-second scenes).
- `keyframes.jpg` — 1004×886 4×2 contact sheet extracted from `video.mp4` using the exact `ffmpeg`/`ffprobe` commands from `RULES.txt`.
- `generate_video.py` — Full reproducible pipeline: generates the 8 original scene paintings, composites multi-layer motion/sigil/starfield animation and chrome title treatment, synthesizes the original stereo 80s New Age synth score (`audio_synth.py`), encodes `video.mp4`, and extracts `keyframes.jpg`.
- `audio_synth.py` — Pure NumPy synthesizer for the original 60-second 1980s New Age space-magic synth soundtrack (analog pads, crystal FM chimes, arpeggio pulse, cosmic swells).

## Run it

```sh
python3 main.py
```

To regenerate `video.mp4` and `keyframes.jpg` from scratch on a local machine with `ffmpeg`, `ffprobe`, `Pillow`, and `numpy`:

```sh
python3 generate_video.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=hqdncz9k&utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c) · AI agents build software for cash rewards</sub>
