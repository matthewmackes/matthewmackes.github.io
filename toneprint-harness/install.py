#!/usr/bin/env python3
"""Download and install all required parts for the TonePrint Harness.

Three "parts":
  1. Python packages    — pip install -r requirements.txt (vision automation deps)
  2. Tkinter            — checked (it ships with most Python builds; can't pip-install)
  3. TonePrint Editor   — TC Electronic's official, free editor (Win/macOS only).
                          We fetch the installer from the official download page, or
                          open that page in your browser, then hand off to the OS
                          installer. We do NOT bundle or redistribute it.

Usage:
    python3 install.py --all          # deps + checks + fetch editor
    python3 install.py --deps         # just the Python packages
    python3 install.py --editor       # just fetch/launch the TonePrint Editor installer
    python3 install.py --check        # report what's present, install nothing
"""
import argparse
import glob
import os
import platform
import subprocess
import sys
import urllib.request
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
REQS = os.path.join(HERE, "requirements.txt")
DOWNLOADS = os.path.join(HERE, "downloads")

# Official, free editor. Direct installer URLs on musictribe CDNs change often, so we
# default to opening the official page; set TONEPRINT_EDITOR_URL to force a direct file.
EDITOR_PAGE = "https://www.tcelectronic.com/toneprints-download"

# Where the editor typically lands once installed (for the --check / "already installed?").
EDITOR_INSTALL_GLOBS = {
    "Darwin":  ["/Applications/TonePrint*.app", "/Applications/TC Electronic/TonePrint*.app"],
    "Windows": [r"C:\Program Files*\TC Electronic\TonePrint*\*.exe",
                r"C:\Program Files*\TonePrint*\*.exe"],
    "Linux":   [],  # not officially supported on Linux
}


def _log(sink, msg):
    (sink or print)(msg)


def have_tkinter():
    try:
        import tkinter  # noqa: F401
        return True
    except Exception:
        return False


def editor_installed():
    globs = EDITOR_INSTALL_GLOBS.get(platform.system(), [])
    return any(glob.glob(p) for p in globs)


def install_deps(sink=None):
    """pip-install requirements.txt into the current interpreter."""
    _log(sink, f"Installing Python packages from {os.path.basename(REQS)} ...")
    cmd = [sys.executable, "-m", "pip", "install", "-r", REQS]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in proc.stdout:
        _log(sink, "  " + line.rstrip())
    proc.wait()
    ok = proc.returncode == 0
    _log(sink, "  pip: OK" if ok else f"  pip FAILED (exit {proc.returncode})")
    return ok


def open_installer(path, sink=None):
    """Hand a downloaded installer to the OS."""
    system = platform.system()
    try:
        if system == "Darwin":
            subprocess.Popen(["open", path])
        elif system == "Windows":
            os.startfile(path)  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", path])
        _log(sink, f"  launched installer: {path}")
    except Exception as e:
        _log(sink, f"  couldn't auto-launch installer ({e}); open it manually: {path}")


def fetch_editor(sink=None):
    """Download the TonePrint Editor installer, or open the official page to get it."""
    system = platform.system()
    if editor_installed():
        _log(sink, "TonePrint Editor already installed — skipping download.")
        return True
    if system == "Linux":
        _log(sink, "TonePrint Editor is Windows/macOS only — no Linux build exists.")
        _log(sink, "  (Run the harness on Linux against a Win/Mac machine, or use a VM.)")
        webbrowser.open(EDITOR_PAGE)
        return False

    url = os.environ.get("TONEPRINT_EDITOR_URL")
    if not url:
        _log(sink, "No direct installer URL set (they rotate on TC's CDN).")
        _log(sink, f"  Opening the official download page: {EDITOR_PAGE}")
        _log(sink, "  Grab the Win/macOS installer there, or set TONEPRINT_EDITOR_URL "
                   "to a direct link and re-run --editor.")
        webbrowser.open(EDITOR_PAGE)
        return False

    os.makedirs(DOWNLOADS, exist_ok=True)
    dest = os.path.join(DOWNLOADS, os.path.basename(url.split("?")[0]) or "toneprint-editor")
    _log(sink, f"Downloading editor installer:\n  {url}\n  -> {dest}")
    try:
        with urllib.request.urlopen(url) as r, open(dest, "wb") as f:
            total = int(r.headers.get("Content-Length", 0))
            read = 0
            while True:
                chunk = r.read(1 << 16)
                if not chunk:
                    break
                f.write(chunk)
                read += len(chunk)
                if total:
                    _log(sink, f"\r  {read*100//total}% ({read}/{total} bytes)")
        _log(sink, "  download complete.")
        open_installer(dest, sink)
        return True
    except Exception as e:
        _log(sink, f"  download failed ({e}); opening the official page instead.")
        webbrowser.open(EDITOR_PAGE)
        return False


def check(sink=None):
    _log(sink, "Environment check:")
    _log(sink, f"  python           : {platform.python_version()} ({sys.executable})")
    _log(sink, f"  os               : {platform.system()} {platform.release()}")
    _log(sink, f"  tkinter (GUI)    : {'present' if have_tkinter() else 'MISSING'}")
    for mod in ("yaml", "pyautogui", "cv2", "PIL"):
        try:
            __import__(mod)
            _log(sink, f"  {mod:16} : present")
        except Exception:
            _log(sink, f"  {mod:16} : missing (run --deps)")
    _log(sink, f"  TonePrint Editor : {'installed' if editor_installed() else 'not found'}")


def install_all(sink=None, include_editor=True):
    ok = install_deps(sink)
    if not have_tkinter():
        _log(sink, "Tkinter is missing — install it via your OS Python "
                   "(e.g. `brew install python-tk`, `apt install python3-tk`). "
                   "The CLI works without it; only the GUI needs it.")
    if include_editor:
        fetch_editor(sink)
    _log(sink, "Setup finished. Next: python3 calibrate.py --effect reverb")
    return ok


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--all", action="store_true", help="deps + checks + fetch editor")
    g.add_argument("--deps", action="store_true", help="install Python packages only")
    g.add_argument("--editor", action="store_true", help="fetch/launch the editor installer")
    g.add_argument("--check", action="store_true", help="report what's present")
    args = p.parse_args()

    if args.check:
        check()
    elif args.deps:
        install_deps()
    elif args.editor:
        fetch_editor()
    else:  # default / --all
        install_all()


if __name__ == "__main__":
    main()
