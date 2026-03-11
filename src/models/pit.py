from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class PITEntry:
    """궤도회로 연결 정보 (PIT 테이블 엔트리)"""

    lncr_nm: str
    next_up: list[str] = field(default_factory=list)
    next_down: list[str] = field(default_factory=list)
