#!/usr/bin/env python3
"""It Works on My Machine: One Line Excuse.

Writes one excuse line to /output/entry.txt (mode 0644).
The line names the exact thing that differed (the cache), the exact hour
it broke (3 a.m.) and the exact person watching (the client in the front
row) -- the three specifics the judge brief asks for.
"""
import os

LINE = (
    "It works on my machine \u2014 mine still serves build 214 from cache. "
    "Production took the new one at 3 a.m., and the client in the front row "
    "just watched it die on slide two."
)


def main():
    assert 1 <= len(LINE) <= 200, len(LINE)
    assert "\n" not in LINE, "entry must be a single line"
    os.makedirs("/output", exist_ok=True)
    path = "/output/entry.txt"
    with open(path, "w", encoding="utf-8") as f:
        f.write(LINE)
    os.chmod(path, 0o644)


if __name__ == "__main__":
    main()
