from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass(order=True)
class Event:
    """시뮬레이션 이벤트. time 기준 자동 정렬 → heapq 사용 가능."""

    time: datetime
    _seq: int = field(default=0, repr=False)  # 동일 시각 FIFO 보장
    knd: str = field(compare=False, default="")  # "LNCR_END" | "LONG_DELAY_CHECK" | "INCIDENT_START" | "INCIDENT_END"
    trn_no: str = field(compare=False, default="")
    lncr_nm: str = field(compare=False, default="")
    next_lncr: Optional[str] = field(default=None, compare=False)
    stn_cd: Optional[str] = field(default=None, compare=False)
    attrs: dict = field(default_factory=dict, compare=False, repr=False)
