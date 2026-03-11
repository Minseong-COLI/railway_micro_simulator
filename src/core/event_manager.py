from __future__ import annotations

import heapq
from datetime import datetime
from typing import Optional

from src.models.event import Event


class EventManager:
    """이벤트 큐 관리 및 이벤트 생성 팩토리"""

    def __init__(self):
        self._queue: list[Event] = []
        self._seq: int = 0  # 동일 시각 FIFO 보장용 시퀀스

    def push(self, event: Event) -> None:
        heapq.heappush(self._queue, event)

    def pop(self) -> Optional[Event]:
        return heapq.heappop(self._queue) if self._queue else None

    def is_empty(self) -> bool:
        return len(self._queue) == 0

    @property
    def size(self) -> int:
        return len(self._queue)

    def _next_seq(self) -> int:
        self._seq += 1
        return self._seq

    def create_lncr_end(
        self,
        time: datetime,
        trn_no: str,
        lncr_nm: str,
        next_lncr: Optional[str] = None,
        stn_cd: Optional[str] = None,
    ) -> Event:
        """궤도회로종단도달 이벤트 생성 및 큐 등록"""
        event = Event(
            time=time,
            _seq=self._next_seq(),
            knd="LNCR_END",
            trn_no=trn_no,
            lncr_nm=lncr_nm,
            next_lncr=next_lncr,
            stn_cd=stn_cd,
        )
        self.push(event)
        return event

    def create_long_delay_check(
        self,
        time: datetime,
        trn_no: str,
        lncr_nm: str,
    ) -> Event:
        """장시간지연검사 이벤트 생성 및 큐 등록"""
        event = Event(
            time=time,
            _seq=self._next_seq(),
            knd="LONG_DELAY_CHECK",
            trn_no=trn_no,
            lncr_nm=lncr_nm,
        )
        self.push(event)
        return event

    def create_incident_start(
        self,
        time: datetime,
        incident_id: str,
    ) -> Event:
        """이례상황 시작 이벤트 생성 및 큐 등록"""
        event = Event(
            time=time,
            _seq=self._next_seq(),
            knd="INCIDENT_START",
            attrs={"incident_id": incident_id},
        )
        self.push(event)
        return event

    def create_incident_end(
        self,
        time: datetime,
        incident_id: str,
    ) -> Event:
        """이례상황 종료 이벤트 생성 및 큐 등록"""
        event = Event(
            time=time,
            _seq=self._next_seq(),
            knd="INCIDENT_END",
            attrs={"incident_id": incident_id},
        )
        self.push(event)
        return event
