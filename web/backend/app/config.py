"""Web service configuration."""

import os
from pathlib import Path

# 시뮬레이터 루트 (web/backend/ 기준 2단계 상위)
SIMULATOR_ROOT = Path(__file__).resolve().parent.parent.parent.parent
print(f"DEBUG: SIMULATOR_ROOT resolved to {SIMULATOR_ROOT}", flush=True)
print(f"DEBUG: Checking /app/output contents: {os.listdir('/app/output') if os.path.exists('/app/output') else 'NOT FOUND'}", flush=True)

STATIC_DATA_PATH = str(SIMULATOR_ROOT / "data" / "static")
SCHEDULE_DIR = SIMULATOR_ROOT / "data" / "schedule"
SCHEDULE_PATH = str(SCHEDULE_DIR / "train_schedule.json")  # legacy fallback
INCIDENTS_DIR = str(SIMULATOR_ROOT / "data" / "incidents")
RAWDATA_DIR = str(SIMULATOR_ROOT / "rawdata")


def get_schedule_path(date_str: str) -> str:
    """Resolve schedule file path for a given date.

    Tries exact match first, then falls back to the closest preceding date.
    Final fallback: legacy train_schedule.json.
    """
    # Exact match
    exact = SCHEDULE_DIR / f"{date_str}.json"
    if exact.exists():
        return str(exact)

    # Find closest preceding date
    available = sorted(
        p.stem for p in SCHEDULE_DIR.glob("????-??-??.json")
    )
    if available:
        candidates = [d for d in available if d <= date_str]
        best = candidates[-1] if candidates else available[0]
        return str(SCHEDULE_DIR / f"{best}.json")

    # Legacy fallback
    return SCHEDULE_PATH


def list_schedule_dates() -> list[str]:
    """List available schedule dates."""
    dates = sorted(p.stem for p in SCHEDULE_DIR.glob("????-??-??.json"))
    return dates

# sys.path에 시뮬레이터 루트 추가 (src/ import용)
import sys
if str(SIMULATOR_ROOT) not in sys.path:
    sys.path.insert(0, str(SIMULATOR_ROOT))

PORT = int(os.environ.get("PORT", 8000))

# LSTM 디바이스: 환경변수 DEVICE로 설정 (auto/cpu/cuda, 기본: auto)
DEVICE = os.environ.get("DEVICE", "auto")
