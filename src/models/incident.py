from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class Incident:
    """이례상황 정의

    Types:
      - EMERGENCY_STOP: 열차 비상정차 (대상: target_train)
      - TC_FAULT: 궤도회로 장애 (대상: target_tc)
      - SPEED_RESTRICT: 서행 운전 (대상: target_tcs, speed_factor)
    """

    id: str
    type: str  # "EMERGENCY_STOP" | "TC_FAULT" | "SPEED_RESTRICT"
    trigger_time: datetime
    duration_seconds: float
    description: str = ""
    # EMERGENCY_STOP
    target_train: Optional[str] = None
    # TC_FAULT
    target_tc: Optional[str] = None
    # SPEED_RESTRICT
    target_tcs: list[str] = field(default_factory=list)
    speed_factor: float = 0.5  # 1.0=정상, 0.5=절반 속도(2배 시간)

    @property
    def end_time(self) -> datetime:
        from datetime import timedelta
        return self.trigger_time + timedelta(seconds=self.duration_seconds)
