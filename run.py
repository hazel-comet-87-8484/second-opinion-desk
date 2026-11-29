#!/usr/bin/env python3
"""Second Opinion Desk — entry point.

Usage:
    python3 run.py "your research question"
    python3 run.py --demo                # built-in sample question
    python3 run.py --stop runs/<run-id>  # kill switch for a live run
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sod.cli import main

if __name__ == "__main__":
    sys.exit(main())
