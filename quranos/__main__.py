"""Entry point for `python quranos`, `python -m quranos`, and `python quranos.py`.

`python quranos` runs this file via runpy on the package directory, which
gives no package context — so bootstrap ``sys.path`` here and import the
CLI absolutely rather than relatively.
"""
import sys
from pathlib import Path

_PKG_ROOT = Path(__file__).resolve().parent
if str(_PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(_PKG_ROOT))

from quranos.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
