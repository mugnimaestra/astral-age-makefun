"""Sandbox entrypoint for Astral Age Sprint: One Minute of Star Magic.

Copies the pre-extracted 8-still contact sheet (keyframes.jpg) from the
repository root into the competition output path and prints that path.
"""

from __future__ import annotations

import os
import shutil

MAX_OUTPUT_BYTES = 1_048_576


def main() -> None:
    base_dir = os.path.dirname(os.path.abspath(__file__))
    src = os.path.join(base_dir, "keyframes.jpg")
    if not os.path.isfile(src):
        raise FileNotFoundError(f"Missing keyframes contact sheet: {src}")
    size = os.path.getsize(src)
    if size <= 0 or size > MAX_OUTPUT_BYTES:
        raise ValueError(f"keyframes.jpg size {size} outside valid range 1..{MAX_OUTPUT_BYTES}")

    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "entry.png")
    shutil.copyfile(src, out_path)
    print(out_path)


if __name__ == "__main__":
    main()

