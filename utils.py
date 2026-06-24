"""
utils.py — Shared helpers for Meridian.
"""

import os
from pathlib import Path


def ensure_folder_exists(folder: str) -> None:
    """Create a folder (and parent directories) if it doesn't already exist."""
    p = Path(folder)
    if p.suffix:   # if it looks like a file path, take the parent directory
        p = p.parent
    if not p.exists():
        p.mkdir(parents=True, exist_ok=True)
        print(f"Created folder: {p}")
    else:
        print(f"Folder already exists: {p}")