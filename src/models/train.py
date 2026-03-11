from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class ScheduleStop:
    """열차 스케줄의 정차 정보"""

    stn_cd: str
    arrival: Optional[datetime] = None
    departure: Optional[datetime] = None
    dwell_time: float = 0.0  # 초


@dataclass
class TrainSchedule:
    """열차 운행 스케줄"""

    trn_no: str
    start_lncr: str = ""
    end_stn_cd: str = ""
    direction: str = "DOWN"  # "UP" | "DOWN"
    stops: list[ScheduleStop] = field(default_factory=list)
    route_track_list: list[str] = field(default_factory=list)  # 사전계산 경로

    def get_stop(self, stn_cd: str) -> Optional[ScheduleStop]:
        """역코드로 정차 정보 조회"""
        for stop in self.stops:
            if stop.stn_cd == stn_cd:
                return stop
        return None

    def is_stop_station(self, stn_cd: str) -> bool:
        """해당 역에서 정차하는지 (dwell_time > 0)"""
        stop = self.get_stop(stn_cd)
        return stop is not None and stop.dwell_time > 0


@dataclass
class Train:
    """열차 엔티티"""

    trn_no: str
    state: str = "READY"  # READY / RUNNING / STAY / STOP / END
    lncr_nm: Optional[str] = None  # 현재 점유 궤도 (선두)
    occupied_lncrs: list[str] = field(default_factory=list)
    next_lncr_queue: deque = field(default_factory=deque)
    last_event_time: Optional[datetime] = None
    stay_since: Optional[datetime] = None
    schedule: Optional[TrainSchedule] = None
    train_length: float = 200.0  # 미터
    stopped_stations: set = field(default_factory=set)  # 이미 정차한 역
    incident_until: Optional[datetime] = None  # 비상정차 해제 시각
