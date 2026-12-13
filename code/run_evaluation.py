#!/usr/bin/env python
"""Compatibility wrapper: run the independent evaluator.

Kept so older instructions (``python code/run_evaluation.py``) keep working.
It forwards every argument to ``evaluate.py``:

    python code/run_evaluation.py
    python code/run_evaluation.py --output output.csv --report evaluation/evaluation.md
"""

from __future__ import annotations

import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

import evaluate  # noqa: E402

if __name__ == "__main__":
    sys.exit(evaluate.main(sys.argv[1:]))
