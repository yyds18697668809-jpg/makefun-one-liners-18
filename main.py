#!/usr/bin/env python3
"""Restart Required to Update: The Honest One-Line Popup.

Writes one brutally honest popup line to /output/entry.txt (mode 0644).
The line names the exact stakes (40 unsaved tabs), the exact cost (a form
47 minutes in the making) and the worst possible moment (20 minutes before
the deadline) -- the painful realism the judge brief asks for.
"""
import os

LINE = (
    "Restart required to install updates. Your 40 unsaved tabs will reopen "
    "\u2014 except the one with the form you spent 47 minutes on. That one "
    "closes now, 20 minutes before the deadline."
)


def main():
    assert 1 <= len(LINE) <= 199, len(LINE)
    assert "\n" not in LINE, "entry must be a single line"
    os.makedirs("/output", exist_ok=True)
    path = "/output/entry.txt"
    with open(path, "w", encoding="utf-8") as f:
        f.write(LINE)
    os.chmod(path, 0o644)


if __name__ == "__main__":
    main()
