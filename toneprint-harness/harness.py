#!/usr/bin/env python3
"""Drive the TC Electronic TonePrint Editor from a declarative recipe.

This is a *vision-based* harness: the Editor exposes no API and its sliders are
custom-drawn (no OS-accessible handles), so we locate each control by matching a
PNG template of its label, then drag/click at known offsets. Brittle by nature —
the recipe (recipes/*.yaml) is the durable artifact; this driver just replays it.

Usage:
    python3 harness.py recipes/lexicon-style-plate.yaml --controls controls.yaml
    python3 harness.py recipes/lexicon-style-plate.yaml --dry-run   # plan only, no mouse
"""
import argparse
import math
import sys
import time

import yaml

try:
    import pyautogui
except Exception:  # pragma: no cover - allowed to be absent in dry-run/CI
    pyautogui = None


class CalibrationError(RuntimeError):
    """Raised when a control can't be located on screen."""


def load_yaml(path):
    with open(path) as fh:
        return yaml.safe_load(fh)


def value_to_percent(value, spec):
    """Map an engineering-unit value to 0..100 along a control's travel."""
    lo, hi = spec.get("min", 0), spec.get("max", 100)
    if hi == lo:
        return 0.0
    if spec.get("scale") == "log":
        lo = max(lo, 1e-6)
        value = max(value, 1e-6)
        frac = (math.log(value) - math.log(lo)) / (math.log(hi) - math.log(lo))
    else:
        frac = (value - lo) / (hi - lo)
    return max(0.0, min(100.0, frac * 100.0))


class Driver:
    """Thin wrapper over pyautogui so --dry-run can stub out every gesture."""

    def __init__(self, dry_run=False, confidence=0.85, settle=0.15):
        self.dry_run = dry_run
        self.confidence = confidence
        self.settle = settle
        if not dry_run and pyautogui is None:
            sys.exit("pyautogui not installed — run `pip install -r requirements.txt` "
                     "or pass --dry-run.")

    def locate(self, anchor):
        if self.dry_run:
            return (0, 0)  # deterministic stand-in
        loc = pyautogui.locateCenterOnScreen(anchor, confidence=self.confidence)
        if loc is None:
            raise CalibrationError(
                f"Couldn't find '{anchor}' on screen. Is the Editor focused and "
                f"at the calibrated size/theme? Re-run calibrate.py if the UI moved.")
        return (loc.x, loc.y)

    def set_slider(self, name, spec, percent):
        ax, ay = self.locate(spec["anchor"])
        x0 = ax + spec.get("track_dx", 0)
        y0 = ay + spec.get("track_dy", 0)
        if spec.get("axis", "x") == "x":
            target = (x0 + int(spec["len_px"] * percent / 100), y0)
        else:
            # vertical sliders: 100% is at the TOP, so travel upward
            target = (x0, y0 - int(spec["len_px"] * percent / 100))
        print(f"  slider {name:<10} -> {percent:5.1f}%  drag ({x0},{y0}) -> {target}")
        if not self.dry_run:
            pyautogui.moveTo(x0, y0)
            pyautogui.dragTo(*target, duration=0.4)
            time.sleep(self.settle)

    def click(self, name, spec):
        x, y = self.locate(spec["anchor"])
        print(f"  click  {name:<10} at ({x},{y})")
        if not self.dry_run:
            pyautogui.click(x, y)
            time.sleep(self.settle)


def apply(recipe, controls, driver):
    print(f"Applying recipe: {recipe['name']}")

    # 1. Select the base template tile.
    tmpl_key = "template_" + recipe.get("base_template", "").strip().lower()
    btn = controls.get("buttons", {}).get(tmpl_key)
    if btn:
        print(f"Select template: {recipe['base_template']}")
        driver.click(tmpl_key, btn)
    else:
        print(f"  (no button mapped for template '{recipe.get('base_template')}', skipping)")

    # 2. Push every reverb parameter.
    print("Set reverb parameters:")
    rev_controls = controls.get("reverb", {})
    for field, value in recipe.get("reverb", {}).items():
        spec = rev_controls.get(field)
        if not spec:
            print(f"  ! no control mapped for '{field}', skipping")
            continue
        driver.set_slider(field, spec, value_to_percent(value, spec))

    # 3. Knob reassignments (dropdown -> menu item). Stubbed until calibrated.
    knob_specs = controls.get("knobs", {})
    if recipe.get("knob_map"):
        print("Reassign knobs:")
        for knob, mapping in recipe["knob_map"].items():
            spec = knob_specs.get(knob, {})
            item = spec.get("items", {}).get(mapping["param"])
            if not item:
                print(f"  ! knob '{knob}' -> '{mapping['param']}' has no calibrated "
                      f"menu item, skipping (fill controls.yaml:knobs)")
                continue
            driver.click(f"{knob}:open", {"anchor": spec["anchor"]})
            driver.click(f"{knob}:{mapping['param']}", {"anchor": item})

    print("Done. Click Save/Beam in the Editor to deliver to the pedal.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("recipe")
    p.add_argument("--controls", default="controls.yaml")
    p.add_argument("--dry-run", action="store_true",
                   help="print the planned gestures without moving the mouse")
    p.add_argument("--confidence", type=float, default=0.85)
    p.add_argument("--countdown", type=int, default=4,
                   help="seconds to focus the Editor window before driving (live runs)")
    args = p.parse_args()

    recipe = load_yaml(args.recipe)
    controls = load_yaml(args.controls)

    if not args.dry_run and args.countdown:
        print(f"Focus the TonePrint Editor — starting in {args.countdown}s...")
        for i in range(args.countdown, 0, -1):
            print(f"  {i}...")
            time.sleep(1)

    driver = Driver(dry_run=args.dry_run, confidence=args.confidence)
    try:
        apply(recipe, controls, driver)
    except CalibrationError as e:
        sys.exit(f"\nCalibration error: {e}")


if __name__ == "__main__":
    main()
