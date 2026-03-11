from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Optional


@dataclass
class TrackCircuit:
    """궤도회로"""

    lncr_nm: str
    length: float = 0.0  # 미터
    stn_cd: Optional[str] = None
    is_rt_trigger: bool = False
    is_rt_related: bool = False
    direction: Optional[str] = None  # "UP" / "DOWN"
    is_stop_tc: bool = False  # master_tc_stop 기반 정차 궤도
    # 런타임 상태
    state: Literal["RELEASE", "OCCUPIED"] = "RELEASE"
    occupied_by: Optional[str] = None
    locked_by: Optional[str] = None


@dataclass
class Station:
    """역"""

    stn_cd: str
    stn_nm: str
    track_circuits: list[str] = field(default_factory=list)
