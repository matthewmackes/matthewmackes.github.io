#!/usr/bin/env python3
"""Interactive calibration: capture anchor images + slider geometry for the Editor.

Run this once (re-run if the window moves/resizes or the theme changes). For each
control you'll: hover its on-screen label, then mark the two ends of its slider
track. The result is written to controls.yaml and img/*.png, which harness.py reads.

Usage:
    python3 calibrate.py --out controls.yaml
"""
import argparse
import os
import time

import yaml

try:
    import pyautogui
except Exception:
    pyautogui = None

# (recipe field, frequency control?) — order presented during calibration.
SLIDERS = [
    ("decay", False), ("pre_delay", False), ("diffusion", False),
    ("early_refl", False), ("mod_rate", False), ("mod_depth", False),
    ("hi_cut", True), ("lo_cut", True), ("mix", False),
]
BUTTONS = ["template_plate", "save", "beam"]

# Sensible default ranges per control (engineering units); edit in controls.yaml after.
RANGES = {
    "decay": (0.3, 6.0), "pre_delay": (0, 200), "diffusion": (0, 100),
    "early_refl": (0, 100), "mod_rate": (0, 100), "mod_depth": (0, 100),
    "hi_cut": (2000, 20000), "lo_cut": (20, 1000), "mix": (0, 100),
}
ANCHOR_W, ANCHOR_H = 90, 28  # pixel box captured around the cursor as a label template


def prompt(msg):
    input(f"  {msg} — then press Enter...")


def capture_anchor(name, img_dir):
    """Grab a small box around the current cursor position as a template PNG."""
    x, y = pyautogui.position()
    box = (x - ANCHOR_W // 2, y - ANCHOR_H // 2, ANCHOR_W, ANCHOR_H)
    shot = pyautogui.screenshot(region=box)
    path = os.path.join(img_dir, f"{name}.png")
    shot.save(path)
    return path, (x, y)


def calibrate_slider(name, is_freq, img_dir):
    prompt(f"[{name}] hover the control LABEL")
    anchor_path, (ax, ay) = capture_anchor(name, img_dir)

    prompt(f"[{name}] move to the LEFT end of its slider track")
    lx, ly = pyautogui.position()
    prompt(f"[{name}] move to the RIGHT end of its slider track")
    rx, ry = pyautogui.position()

    lo, hi = RANGES.get(name, (0, 100))
    return {
        "anchor": anchor_path,
        "track_dx": lx - ax,
        "track_dy": ly - ay,
        "len_px": int(round(((rx - lx) ** 2 + (ry - ly) ** 2) ** 0.5)),
        "axis": "x" if abs(rx - lx) >= abs(ry - ly) else "y",
        "min": lo, "max": hi,
        "scale": "log" if is_freq else "linear",
    }


def calibrate_button(name, img_dir):
    prompt(f"[{name}] hover the button/tile")
    path, _ = capture_anchor(name, img_dir)
    return {"anchor": path}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", default="controls.yaml")
    p.add_argument("--img-dir", default="img")
    args = p.parse_args()

    if pyautogui is None:
        raise SystemExit("pyautogui not installed — run `pip install -r requirements.txt`.")

    os.makedirs(args.img_dir, exist_ok=True)
    print("Calibration. Keep the TonePrint Editor visible and don't move the window.\n"
          "For each prompt, position the mouse as asked, then press Enter.\n")

    controls = {"reverb": {}, "buttons": {}, "knobs": {}}
    for name, is_freq in SLIDERS:
        controls["reverb"][name] = calibrate_slider(name, is_freq, args.img_dir)
    for name in BUTTONS:
        controls["buttons"][name] = calibrate_button(name, args.img_dir)

    # Knob dropdowns are left as stubs — fill items{} once you know the menu labels.
    for knob in ("decay_knob", "tone_knob", "fx_level"):
        prompt(f"[knob:{knob}] hover its assignment dropdown")
        path, _ = capture_anchor(f"knob_{knob}", args.img_dir)
        controls["knobs"][knob] = {"anchor": path, "items": {}}

    with open(args.out, "w") as fh:
        yaml.safe_dump(controls, fh, sort_keys=False, default_flow_style=False)
    print(f"\nWrote {args.out} and anchors to {args.img_dir}/.")
    print("Verify with:  python3 harness.py recipes/lexicon-style-plate.yaml "
          f"--controls {args.out} --dry-run")


if __name__ == "__main__":
    main()
