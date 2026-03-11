from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Route:
    """진로 (분기점~합류점 구간 경로)"""

    route_id: str
    entry_lncr: str = ""
    exit_lncr: str = ""
    direction: str = ""  # "UP" / "DOWN"
    track_circuits: list[str] = field(default_factory=list)


@dataclass
class RouteResult:
    """진로 판단 결과"""

    permitted: bool = False
    route: Optional[Route] = None
    track_list: list[str] = field(default_factory=list)
    reason: str = ""
