#!/usr/bin/env python3
"""Tkinter front end for the TonePrint Harness.

Browse the recipe library grouped by collection, inspect a recipe's parameters,
then Dry Run (plan the gestures) or Apply to Editor (drive it for real). A Setup
button downloads/installs the required parts via install.py.

    python3 gui.py

Tkinter ships with most Python builds. If it's missing, install it via your OS
(`brew install python-tk`, `apt install python3-tk`) — the CLI works without it.
"""
import os
import queue
import threading

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext

import harness
import install

HERE = os.path.dirname(os.path.abspath(__file__))


def resolve_controls():
    """Prefer the calibrated controls.yaml; fall back to the example for dry runs."""
    real = os.path.join(HERE, "controls.yaml")
    if os.path.exists(real):
        return real, False
    return os.path.join(HERE, "controls.example.yaml"), True


class App:
    def __init__(self, root):
        self.root = root
        root.title("TonePrint Harness")
        root.geometry("960x640")
        self.msgq = queue.Queue()
        self.recipe_paths = {}  # tree item id -> recipe path
        self.current = None

        self._build_topbar()
        self._build_body()
        self._populate_recipes()
        self._refresh_controls_status()
        self.root.after(100, self._drain_log)

    # ---- layout -------------------------------------------------------------
    def _build_topbar(self):
        bar = ttk.Frame(self.root, padding=8)
        bar.pack(side=tk.TOP, fill=tk.X)
        ttk.Label(bar, text="TonePrint Harness", font=("", 14, "bold")).pack(side=tk.LEFT)
        ttk.Button(bar, text="Setup / Install parts", command=self.on_setup).pack(side=tk.RIGHT)
        ttk.Button(bar, text="Check env", command=self.on_check).pack(side=tk.RIGHT, padx=6)
        self.controls_lbl = ttk.Label(bar, text="")
        self.controls_lbl.pack(side=tk.RIGHT, padx=12)

    def _build_body(self):
        pane = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        pane.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=8)

        # left: recipe tree
        left = ttk.Frame(pane)
        self.tree = ttk.Treeview(left, show="tree", selectmode="browse")
        self.tree.pack(fill=tk.BOTH, expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        pane.add(left, weight=1)

        # right: details + actions
        right = ttk.Frame(pane)
        self.header = ttk.Label(right, text="Select a recipe", font=("", 12, "bold"))
        self.header.pack(anchor=tk.W, pady=(0, 4))
        self.subhdr = ttk.Label(right, text="")
        self.subhdr.pack(anchor=tk.W)

        self.params = ttk.Treeview(right, columns=("value",), show="tree headings", height=10)
        self.params.heading("#0", text="Parameter")
        self.params.heading("value", text="Value")
        self.params.column("#0", width=180)
        self.params.column("value", width=120, anchor=tk.E)
        self.params.pack(fill=tk.X, pady=6)

        btns = ttk.Frame(right)
        btns.pack(anchor=tk.W, pady=4)
        self.dry_btn = ttk.Button(btns, text="Dry Run", command=self.on_dry, state=tk.DISABLED)
        self.dry_btn.pack(side=tk.LEFT)
        self.apply_btn = ttk.Button(btns, text="Apply to Editor",
                                    command=self.on_apply, state=tk.DISABLED)
        self.apply_btn.pack(side=tk.LEFT, padx=6)
        pane.add(right, weight=2)

        # bottom: console
        self.console = scrolledtext.ScrolledText(self.root, height=12, state=tk.DISABLED,
                                                 font=("Menlo", 10))
        self.console.pack(side=tk.BOTTOM, fill=tk.BOTH, expand=False, padx=8, pady=8)

    # ---- data ---------------------------------------------------------------
    def _populate_recipes(self):
        for collection, paths in harness.list_recipes().items():
            parent = self.tree.insert("", tk.END, text=collection, open=True)
            for path in paths:
                try:
                    name = harness.load_yaml(path).get("name", os.path.basename(path))
                except Exception:
                    name = os.path.basename(path)
                item = self.tree.insert(parent, tk.END, text=name)
                self.recipe_paths[item] = path

    def _refresh_controls_status(self):
        path, is_example = resolve_controls()
        if is_example:
            self.controls_lbl.config(text="controls: EXAMPLE (dry-run only — run calibrate.py)",
                                     foreground="#b06000")
        else:
            self.controls_lbl.config(text="controls: calibrated", foreground="#1a7f37")

    # ---- logging (thread-safe via queue) ------------------------------------
    def log(self, msg):
        self.msgq.put(msg)

    def _drain_log(self):
        while True:
            try:
                msg = self.msgq.get_nowait()
            except queue.Empty:
                break
            self.console.config(state=tk.NORMAL)
            self.console.insert(tk.END, msg + "\n")
            self.console.see(tk.END)
            self.console.config(state=tk.DISABLED)
        self.root.after(100, self._drain_log)

    def _run_bg(self, fn):
        threading.Thread(target=fn, daemon=True).start()

    # ---- events -------------------------------------------------------------
    def on_select(self, _evt):
        sel = self.tree.selection()
        path = self.recipe_paths.get(sel[0]) if sel else None
        self.current = path
        for row in self.params.get_children():
            self.params.delete(row)
        if not path:
            self.dry_btn.config(state=tk.DISABLED)
            self.apply_btn.config(state=tk.DISABLED)
            return
        r = harness.load_yaml(path)
        self.header.config(text=r.get("name", os.path.basename(path)))
        self.subhdr.config(text=f"pedal: {r.get('pedal','?')}    effect: {r.get('effect','?')}"
                                f"    template: {r.get('base_template','-')}")
        for k, v in (r.get("params") or {}).items():
            self.params.insert("", tk.END, text=k, values=(v,))
        self.dry_btn.config(state=tk.NORMAL)
        self.apply_btn.config(state=tk.NORMAL)

    def on_dry(self):
        if not self.current:
            return
        controls, is_example = resolve_controls()
        self.log(f"\n=== DRY RUN: {os.path.basename(self.current)} "
                 f"(controls: {os.path.basename(controls)}) ===")
        self._run_bg(lambda: harness.run(self.current, controls, dry_run=True, sink=self.log))

    def on_apply(self):
        if not self.current:
            return
        controls, is_example = resolve_controls()
        if is_example:
            messagebox.showwarning(
                "Not calibrated",
                "No controls.yaml found — only the example map is available, so the "
                "coordinates are placeholders. Run calibrate.py before applying for real.")
            return
        if not messagebox.askyesno(
                "Apply to Editor",
                "This will move your mouse and drag the TonePrint Editor's sliders.\n\n"
                "Bring the Editor to the front now. A 4-second countdown starts when you "
                "click Yes. Move the mouse to a corner to abort (pyautogui failsafe)."):
            return
        self.log(f"\n=== APPLY: {os.path.basename(self.current)} ===")
        self._run_bg(lambda: harness.run(self.current, controls, dry_run=False,
                                         countdown=4, sink=self.log))

    def on_setup(self):
        if not messagebox.askyesno(
                "Setup / Install parts",
                "Install Python packages and fetch the official TonePrint Editor "
                "installer? pip runs against this interpreter; the editor download "
                "opens TC Electronic's official page if no direct URL is set."):
            return
        self.log("\n=== SETUP ===")
        self._run_bg(lambda: install.install_all(sink=self.log, include_editor=True))

    def on_check(self):
        self.log("\n=== ENV CHECK ===")
        self._run_bg(lambda: install.check(sink=self.log))


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
