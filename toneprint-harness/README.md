# TonePrint Harness

A vision-based UI-automation harness for driving TC Electronic's **TonePrint Editor**
from declarative recipe files — plus a Tkinter GUI, a one-shot installer, and a
library of signature sounds (Lexicon, Rocktron Intellifex, Van Halen, 80s rock).

> **Honest scope.** TC Electronic ships no public API, SDK, or documented file format
> for TonePrints, and the modern storage format is encrypted. The *only* sanctioned way
> to author a custom TonePrint is the TonePrint Editor GUI. Its sliders are custom-drawn
> widgets, so OS accessibility / AppleScript can't see them — the only general-purpose
> automation path is **vision-based** (screenshot → locate control by image template →
> click/drag). That makes the driver brittle by nature. The durable asset is the
> **recipe**: a precise, version-controllable spec of a sound. Everything here stays
> strictly GUI automation — no reverse-engineering or decryption of the format.

## Layout

```
install.py            download + install all required parts (pip deps, Tkinter check, editor)
gui.py                Tkinter front end: browse recipes, Dry Run, Apply, Setup
harness.py            the driver: recipe + controls -> drags/clicks (CLI + importable API)
calibrate.py          interactive capture of anchor images + slider geometry, per effect
controls.example.yaml calibration template for every effect type (illustrative defaults)
requirements.txt      pyautogui, opencv, pyyaml, pillow
recipes/
  lexicon/            Top 5 Lexicon reverbs (224 hall, 480L, Rich Plate, PCM70 room, gold plate)
  rocktron-intellifex/Top 5 Intellifex sounds (stereo chorus, ricochet delay, hyperverb, ...)
  van-halen/          Top 5 Van Halen FX (Phase 90, MXR flanger, Echoplex, Cathedral, micro-pitch)
  80s-rock/           Top 5 80s FX (gated reverb, stereo chorus, dotted-8th, jet flange, auto-pan)
```

## Quick start

```bash
cd toneprint-harness

# 1. Install all required parts (Python packages + fetch the official editor):
python3 install.py --all          # or: python3 install.py --check  to see what's present

# 2. Launch the GUI (needs Tkinter — ships with most desktop Python):
python3 gui.py

# ...or stay on the CLI. Dry-run shows the planned gestures without touching the mouse:
python3 harness.py recipes/van-halen/01-eruption-phase90.yaml \
    --controls controls.example.yaml --dry-run
```

To drive the Editor for real you must **calibrate** first (maps each on-screen control
to a gesture). Calibrate one effect/pedal at a time:

```bash
python3 calibrate.py --list                 # show effects + their params
python3 calibrate.py --effect reverb        # hover labels, mark slider ends -> controls.yaml
python3 harness.py recipes/lexicon/03-rich-plate.yaml   # uses controls.yaml by default
```

## How a recipe works (effect-agnostic schema)

Every recipe declares an `effect` and a flat `params` map in engineering units. The
harness converts each value to a slider position using that effect's calibrated range
(linear, or `log` for wide frequency/time sweeps).

```yaml
name: "Lexicon Rich Plate"
pedal: "Hall of Fame 2"
effect: reverb                 # reverb | delay | chorus | flanger | phaser | pitch | tremolo
base_template: "Plate"         # algorithm tile to click first (optional)
params:
  decay: 2.1                   # s
  diffusion: 88                # %
  hi_cut: 9000                 # Hz  (log-mapped)
  ...
knob_map:                      # reassign physical pedal knobs (the Editor-only trick)
  knob_1: { param: decay, min: 1.2, max: 4.0 }
```

Supported effects map to the obvious TonePrint pedals: reverb→Hall of Fame, delay→
Flashback, chorus→Corona, flanger→Vortex, phaser→Helix, pitch→Brainwaves/Quintessence,
tremolo→Pipeline. Calibrate whichever ones you own.

## The installer (`install.py`)

"Download and install all required parts," in three pieces:

1. **Python packages** — `pip install -r requirements.txt`.
2. **Tkinter** — checked, not installed (it ships with Python; if missing, use your OS
   package: `brew install python-tk`, `apt install python3-tk`).
3. **TonePrint Editor** — TC Electronic's official, free editor (Windows/macOS only).
   Opens the official download page, or downloads directly if you set
   `TONEPRINT_EDITOR_URL`, then hands the installer to the OS. We never bundle or
   redistribute it.

```bash
python3 install.py --all       # everything
python3 install.py --deps      # packages only
python3 install.py --editor    # fetch/launch the editor installer only
python3 install.py --check     # report-only, installs nothing
```

## Getting a sound onto the pedal

The harness ends at the Editor's **Save** / **Beam** step. Transfer is a manual click:
USB (most reliable) or "Beam" via your computer's audio output to the pedal's pickup.

## Caveats

- **Brittleness is the whole story.** Anchor images + slider geometry are calibrated
  against one window size / theme / OS. Re-run `calibrate.py` if the UI moves or changes.
- **The recipes are the durable artifact.** Even if the driver rots, the YAML is an
  exact, shareable description of each sound — tweak and add your own.
- **Recipe values are musically-reasoned starting points**, not sample-accurate clones
  of the original hardware. Dial by ear, then freeze the values back into a recipe.
- **Linux:** the harness/GUI run, but the TonePrint Editor itself is Windows/macOS only.

## Legal

This automates *your own* clicks in the official, free Editor. It does not
reverse-engineer, decrypt, or generate the TonePrint binary/format — that's both
encrypted and prohibited by TC Electronic's terms. Keep it to GUI automation.
