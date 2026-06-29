# TonePrint Harness

A vision-based UI-automation harness for driving TC Electronic's **TonePrint Editor**
from a declarative recipe file. The motivating example is recreating a
**Lexicon-style plate reverb** on a Hall of Fame 2.

> **Why this exists / honest scope.** TC Electronic ships no public API, SDK, or
> documented file format for TonePrints, and the modern storage format is encrypted.
> The *only* sanctioned way to author a custom TonePrint is the TonePrint Editor GUI.
> Its sliders are custom-drawn widgets, so OS accessibility / AppleScript can't see
> them — the only general-purpose automation path is **vision-based** (screenshot →
> locate control by image template → click/drag). That makes the driver brittle by
> nature. The durable asset here is the **recipe**: a precise, version-controllable
> spec of a sound. The driver just replays it.

## Layout

```
recipes/lexicon-style-plate.yaml   what the sound is (declarative, the part worth keeping)
controls.example.yaml              calibration: maps each control to a screen gesture + value range
harness.py                         the driver: recipe + controls -> drags/clicks
calibrate.py                       helper to capture anchor images and record slider geometry
requirements.txt                   pyautogui, opencv, pyyaml, pillow
```

## Quick start

```bash
cd toneprint-harness
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 1. Open the TonePrint Editor with a Hall of Fame 2 connected (or in offline mode).
# 2. Calibrate once (captures img/*.png anchors and records slider geometry):
python3 calibrate.py --out controls.yaml

# 3. Dry-run to see the planned gestures without touching the mouse:
python3 harness.py recipes/lexicon-style-plate.yaml --controls controls.yaml --dry-run

# 4. For real (give yourself a few seconds to focus the Editor window):
python3 harness.py recipes/lexicon-style-plate.yaml --controls controls.yaml
```

The harness ends at the Editor's **Save** / **Beam** step. Transfer to the pedal
(USB is most reliable; "Beam" via audio also works) stays a manual click.

## The Lexicon-plate recipe, in one table

| Lexicon trait                         | HOF2 control            | Setting        |
|---------------------------------------|-------------------------|----------------|
| Dense, smooth, non-grainy tail        | Diffusion               | high (~88%)    |
| Plate, not hall                       | Early reflections       | very low       |
| Bright but not harsh                  | Hi-cut                  | ~9 kHz         |
| Tight lows                            | Lo-cut                  | ~180 Hz        |
| "Mode enhancement" chorused tail      | Mod rate + depth        | slow + subtle  |
| Plate length                          | Decay                   | ~2.1 s         |

## Caveats

- **Brittleness is the whole story.** Anchor images and slider geometry are
  calibrated against one window size / theme / OS. Re-run `calibrate.py` if the UI
  changes or the window moves.
- **The recipe is the durable artifact.** Even if the driver rots, the YAML is a
  shareable, exact description of the sound.
- **Tuning loop:** dial a sound in by ear once, read the slider values back, freeze
  them into a new recipe, then let the harness reproduce and vary it.

## Legal

This automates *your own* clicks in the official, free Editor. It does **not**
reverse-engineer, decrypt, or generate the TonePrint binary/format — that's both
encrypted and prohibited by TC Electronic's terms. Keep it to GUI automation.
