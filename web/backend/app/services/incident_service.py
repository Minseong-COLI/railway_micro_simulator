"""Incident file management service.

Manages incident scenario files in data/incidents/ directory.
"""

from __future__ import annotations

import json
import os
from typing import Optional

from app.config import INCIDENTS_DIR


def list_files() -> list[str]:
    """List all .json files in incidents directory."""
    if not os.path.isdir(INCIDENTS_DIR):
        return []
    return sorted(
        f for f in os.listdir(INCIDENTS_DIR) if f.endswith(".json")
    )


def _safe_path(filename: str) -> str:
    """Sanitize filename to prevent path traversal."""
    safe = os.path.basename(filename)
    if not safe:
        raise ValueError("Invalid filename")
    return os.path.join(INCIDENTS_DIR, safe)


def load_file(filename: str) -> Optional[dict]:
    """Load an incident file. Returns None if not found."""
    path = _safe_path(filename)
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_file(filename: str, content: dict) -> str:
    """Save incident data to file. Returns saved filename."""
    if not filename.endswith(".json"):
        filename += ".json"
    os.makedirs(INCIDENTS_DIR, exist_ok=True)
    path = _safe_path(filename)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(content, f, ensure_ascii=False, indent=2)
    return os.path.basename(filename)


def delete_file(filename: str) -> bool:
    """Delete an incident file. Returns True if deleted."""
    path = _safe_path(filename)
    if os.path.isfile(path):
        os.remove(path)
        return True
    return False
