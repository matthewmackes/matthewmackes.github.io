#!/usr/bin/env python3
"""Interactive calibration: capture anchor images + slider geometry for one effect.

Each TonePrint pedal has its own editor, so calibrate one effect at a time. The
result is MERGED into controls.yaml (existing effects are preserved) along with
img/*.png anchors, which harness.py / gui.py read.

Usage:
    python3 calibrate.py --effect reverb --out controls.yaml
    python3 calibrate.py --effect delay
    python3 calibrate.py --list            # show calibratable effects + params
"""
import argparse
import os

import yaml

try:
    import pyautogui
except Exception:
    pyautogui = None

# field -> is-frequency/wide-range (log scale) + (min, max) default range, per effect.
EFFECTS = {
    "reverb":  {"decay": (False, 0.3, 6.0), "pre_delay": (False, 0, 200),
                "diffusion": (False, 0, 100), "early_refl": (False, 0, 100),
                "mod_rate": (False, 0, 100), "mod_depth": (False, 0, 100),
                "hi_cut": (True, 2000, 20000), "lo_cut": (True, 20, 1000),
                "mix": (False, 0, 100)},
    "delay":   {"time_ms": (True, 20, 1500), "feedback": (False, 0, 100),
                "mod_rate": (False, 0, 100), "mod_depth": (False, 0, 100),
                "hi_cut": (True, 2000, 20000), "lo_cut": (True, 20, 1000),
                "mix": (False, 0, 100)},
    "chorus":  {"speed": (False, 0, 100), "depth": (False, 0, 100),
                "delay_ms": (False, 1, 40), "hi_cut": (True, 2000, 20000),
                "lo_cut": (True, 20, 1000), "mix": (False, 0, 100)},
    "flanger": {"speed": (False, 0, 100), "depth": (False, 0, 100),
                "feedback": (False, 0, 100), "manual": (False, 0, 100),
                "hi_cut": (True, 2000, 20000), "mix": (False, 0, 100)},
    "phaser":  {"speed": (False, 0, 100), "depth": (False, 0, 100),
                "feedback": (False, 0, 100), "stages": (False, 2, 12),
                "mix": (False, 0, 100)},
    "pitch":   {"detune_cents": (False, -50, 50), "voice_mix": (False, 0, 100),
                "delay_ms": (False, 0, 50), "hi_cut": (True, 2000, 20000),
                "mix": (False, 0, 100)},
    "tremolo": {"speed": (False, 0, 100), "depth": (False, 0, 100),
                "shape": (False, 0, 100), "mix": (False, 0, 100)},
}
ANCHOR_W, ANCHOR_H = 90, 28  # box captured around the cursor as a label template


def prompt(msg):
    input(f"  {msg} — then press Enter...")


def capture_anchor(name, img_dir):
    x, y = pyautogui.position()
    box = (x - ANCHOR_W // 2, y - ANCHOR_H // 2, ANCHOR_W, ANCHOR_H)
    pyautogui.screenshot(region=box).save(os.path.join(img_dir, f"{name}.png"))
    return os.path.join("img", f"{name}.png"), (x, y)


def calibrate_slider(effect, field, is_log, lo, hi, img_dir):
    tag = f"{effect}_{field}"
    prompt(f"[{tag}] hover the control LABEL")
    anchor, (ax, ay) = capture_anchor(tag, img_dir)
    prompt(f"[{tag}] move to the LEFT end of its slider track")
    lx, ly = pyautogui.position()
    prompt(f"[{tag}] move to the RIGHT end of its slider track")
    rx, ry = pyautogui.position()
    return {
        "anchor": anchor,
        "track_dx": lx - ax, "track_dy": ly - ay,
        "len_px": int(round(((rx - lx) ** 2 + (ry - ly) ** 2) ** 0.5)),
        "axis": "x" if abs(rx - lx) >= abs(ry - ly) else "y",
        "min": lo, "max": hi, "scale": "log" if is_log else "linear",
    }


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--effect", choices=sorted(EFFECTS))
    p.add_argument("--out", default="controls.yaml")
    p.add_argument("--img-dir", default="img")
    p.add_argument("--list", action="store_true", help="list effects and their params")
    args = p.parse_args()

    if args.list or not args.effect:
        for name, fields in EFFECTS.items():
            print(f"{name:8} : {', '.join(fields)}")
        return
    if pyautogui is None:
        raise SystemExit("pyautogui not installed — run `pip install -r requirements.txt`.")

    os.makedirs(args.img_dir, exist_ok=True)
    controls = yaml.safe_load(open(args.out)) if os.path.exists(args.out) else {}
    controls.setdefault("effects", {})
    controls.setdefault("buttons", {})
    controls.setdefault("knobs", {})

    print(f"Calibrating '{args.effect}'. Keep its TonePrint Editor visible; don't move "
          f"the window. Position the mouse as asked, then press Enter.\n")
    effect_map = {}
    for field, (is_log, lo, hi) in EFFECTS[args.effect].items():
        effect_map[field] = calibrate_slider(args.effect, field, is_log, lo, hi, args.img_dir)
    controls["effects"][args.effect] = effect_map

    with open(args.out, "w") as fh:
        yaml.safe_dump(controls, fh, sort_keys=False, default_flow_style=False)
    print(f"\nMerged '{args.effect}' into {args.out} (anchors in {args.img_dir}/).")
    print("Tip: also calibrate the template tiles + Save/Beam buttons under controls.yaml:buttons.")


if __name__ == "__main__":
    main()
