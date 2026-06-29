#!/usr/bin/env python3
"""Drive the TC Electronic TonePrint Editor from a declarative recipe.

This is a *vision-based* harness: the Editor exposes no API and its sliders are
custom-drawn (no OS-accessible handles), so we locate each control by matching a
PNG template of its label, then drag/click at known offsets. Brittle by nature —
the recipe (recipes/**/*.yaml) is the durable artifact; this driver just replays it.

Recipes are effect-agnostic. Each one declares an `effect` (reverb, delay, chorus,
flanger, phaser, pitch, tremolo, ...) and a flat `params` map in engineering units.
controls.yaml maps, per effect, each param to a screen gesture + value range.

Usage:
    python3 harness.py recipes/lexicon/01-224-concert-hall.yaml --controls controls.yaml
    python3 harness.py recipes/van-halen/01-eruption-phase90.yaml --dry-run
"""
import argparse
import glob
import math
import os
import sys
import time

import yaml

try:
    import pyautogui
except Exception:  # pragma: no cover - allowed to be absent in dry-run/CI
    pyautogui = None

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONTROLS = os.path.join(HERE, "controls.yaml")


class CalibrationError(RuntimeError):
    """Raised when a control can't be located on screen."""


def load_yaml(path):
    with open(path) as fh:
        return yaml.safe_load(fh)


def list_recipes(root=None):
    """Return recipe paths grouped by their collection (parent folder)."""
    root = root or os.path.join(HERE, "recipes")
    out = {}
    for path in sorted(glob.glob(os.path.join(root, "**", "*.yaml"), recursive=True)):
        collection = os.path.basename(os.path.dirname(path))
        out.setdefault(collection, []).append(path)
    return out


def value_to_percent(value, spec):
    """Map an engineering-unit value to 0..100 along a control's travel."""
    lo, hi = spec.get("min", 0), spec.get("max", 100)
    if hi == lo:
        return 0.0
    if spec.get("scale") == "log":
        lo, value = max(lo, 1e-6), max(value, 1e-6)
        frac = (math.log(value) - math.log(lo)) / (math.log(hi) - math.log(lo))
    else:
        frac = (value - lo) / (hi - lo)
    return max(0.0, min(100.0, frac * 100.0))


class Driver:
    """Wrapper over pyautogui. Collects a log so the GUI can show planned gestures.

    With dry_run=True no mouse moves and pyautogui need not be installed.
    """

    def __init__(self, dry_run=False, confidence=0.85, settle=0.15, sink=None):
        self.dry_run = dry_run
        self.confidence = confidence
        self.settle = settle
        self.log = []
        self._sink = sink  # optional callable(str) for live streaming to a GUI
        if not dry_run and pyautogui is None:
            raise SystemExit("pyautogui not installed — `pip install -r requirements.txt` "
                             "or use --dry-run / the GUI's Dry Run.")

    def emit(self, msg):
        self.log.append(msg)
        if self._sink:
            self._sink(msg)
        else:
            print(msg)

    def locate(self, anchor):
        if self.dry_run:
            return (0, 0)  # deterministic stand-in
        path = anchor if os.path.isabs(anchor) else os.path.join(HERE, anchor)
        loc = pyautogui.locateCenterOnScreen(path, confidence=self.confidence)
        if loc is None:
            raise CalibrationError(
                f"Couldn't find '{anchor}' on screen. Is the Editor focused and at the "
                f"calibrated size/theme? Re-run calibrate.py if the UI moved.")
        return (loc.x, loc.y)

    def set_slider(self, name, spec, percent):
        ax, ay = self.locate(spec["anchor"])
        x0, y0 = ax + spec.get("track_dx", 0), ay + spec.get("track_dy", 0)
        if spec.get("axis", "x") == "x":
            target = (x0 + int(spec["len_px"] * percent / 100), y0)
        else:  # vertical: 100% is at the top
            target = (x0, y0 - int(spec["len_px"] * percent / 100))
        self.emit(f"  slider {name:<12} -> {percent:5.1f}%  drag ({x0},{y0}) -> {target}")
        if not self.dry_run:
            pyautogui.moveTo(x0, y0)
            pyautogui.dragTo(*target, duration=0.4)
            time.sleep(self.settle)

    def click(self, name, spec):
        x, y = self.locate(spec["anchor"])
        self.emit(f"  click  {name:<12} at ({x},{y})")
        if not self.dry_run:
            pyautogui.click(x, y)
            time.sleep(self.settle)


def apply(recipe, controls, driver):
    effect = recipe.get("effect", "reverb")
    driver.emit(f"Recipe: {recipe.get('name','(unnamed)')}  "
                f"[pedal: {recipe.get('pedal','?')}, effect: {effect}]")

    # 1. Select the base template/algorithm tile, if one is mapped.
    tmpl = recipe.get("base_template")
    if tmpl:
        key = "template_" + str(tmpl).strip().lower().replace(" ", "_")
        btn = controls.get("buttons", {}).get(key)
        if btn:
            driver.emit(f"Select template: {tmpl}")
            driver.click(key, btn)
        else:
            driver.emit(f"  (no button mapped for template '{tmpl}', skipping)")

    # 2. Push every parameter for this effect.
    specs = controls.get("effects", {}).get(effect, {})
    if not specs:
        driver.emit(f"  ! no controls calibrated for effect '{effect}' "
                    f"(add it to controls.yaml:effects.{effect})")
    driver.emit(f"Set {effect} parameters:")
    for field, value in (recipe.get("params") or {}).items():
        spec = specs.get(field)
        if not spec:
            driver.emit(f"  ! no control mapped for '{field}', skipping")
            continue
        driver.set_slider(field, spec, value_to_percent(value, spec))

    # 3. Knob reassignments (dropdown -> menu item). Stubbed until calibrated.
    knob_specs = controls.get("knobs", {})
    if recipe.get("knob_map"):
        driver.emit("Reassign knobs:")
        for knob, mapping in recipe["knob_map"].items():
            spec = knob_specs.get(knob, {})
            item = spec.get("items", {}).get(mapping["param"])
            if not item:
                driver.emit(f"  ! knob '{knob}' -> '{mapping['param']}' has no calibrated "
                            f"menu item, skipping (fill controls.yaml:knobs)")
                continue
            driver.click(f"{knob}:open", {"anchor": spec["anchor"]})
            driver.click(f"{knob}:{mapping['param']}", {"anchor": item})

    driver.emit("Done. Click Save/Beam in the Editor to deliver to the pedal.")
    return driver.log


def run(recipe_path, controls_path=DEFAULT_CONTROLS, dry_run=False,
        confidence=0.85, countdown=0, sink=None):
    """Programmatic entry point (used by both CLI and the GUI)."""
    recipe = load_yaml(recipe_path)
    controls = load_yaml(controls_path)
    if not dry_run and countdown:
        for i in range(countdown, 0, -1):
            (sink or print)(f"Focus the TonePrint Editor — {i}...")
            time.sleep(1)
    driver = Driver(dry_run=dry_run, confidence=confidence, sink=sink)
    return apply(recipe, controls, driver)


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("recipe")
    p.add_argument("--controls", default=DEFAULT_CONTROLS)
    p.add_argument("--dry-run", action="store_true",
                   help="print the planned gestures without moving the mouse")
    p.add_argument("--confidence", type=float, default=0.85)
    p.add_argument("--countdown", type=int, default=4,
                   help="seconds to focus the Editor before driving (live runs)")
    args = p.parse_args()

    if not os.path.exists(args.controls):
        sys.exit(f"No controls file at {args.controls}. Run calibrate.py first, or pass "
                 f"--controls controls.example.yaml for a dry-run demo.")
    try:
        run(args.recipe, args.controls, dry_run=args.dry_run,
            confidence=args.confidence, countdown=0 if args.dry_run else args.countdown)
    except CalibrationError as e:
        sys.exit(f"\nCalibration error: {e}")


if __name__ == "__main__":
    main()
