"""Animus CS tutor backend.

The API and grader formats live in the shared `contracts` package at the repo
root (single source of truth, owned by the team). Importing `app` puts the repo
root on sys.path so `from contracts.models import ...` resolves without a second
copy of the models.
"""
from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

__all__ = ["_REPO_ROOT"]
