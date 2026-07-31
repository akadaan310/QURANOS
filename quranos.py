#!/usr/bin/env python3
"""QuranOS CLI launcher.

Run from the project root:

    python quranos.py --help
    python -m quranos --help
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from quranos.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
