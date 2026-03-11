from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class SimulationConfig:
    """시뮬레이션 설정"""

    static_data_path: str  # data/static/ 디렉토리
    schedule_path: str  # data/schedule/train_schedule.json
    snapshot_path: Optional[str] = None
    end_time: Optional[datetime] = None
    max_events: Optional[int] = None
    long_delay_threshold: int = 300  # 초 (기본 5분)
