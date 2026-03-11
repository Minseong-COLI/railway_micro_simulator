from __future__ import annotations

import json
from datetime import datetime
from typing import Optional

from src.models.train import Train, TrainSchedule, ScheduleStop


class TrainManager:
    """열차 목록 관리 및 열차 생성/조회"""

    def __init__(self):
        self._trains: dict[str, Train] = {}

    def load_schedules(self, filepath: str) -> list[TrainSchedule]:
        """스케줄 파일 로드 후 TrainSchedule 리스트 반환"""
        with open(filepath, encoding="utf-8") as f:
            data = json.load(f)
        schedules = []
        for item in data:
            stops = []
            for s in item.get("stops", []):
                stops.append(ScheduleStop(
                    stn_cd=s["stn_cd"],
                    arrival=datetime.fromisoformat(s["arrival"]) if s.get("arrival") else None,
                    departure=datetime.fromisoformat(s["departure"]) if s.get("departure") else None,
                    dwell_time=s.get("dwell_time", 0.0),
                ))
            sched = TrainSchedule(
                trn_no=item["trn_no"],
                start_lncr=item.get("start_lncr", ""),
                end_stn_cd=item.get("end_stn_cd", ""),
                direction=item.get("direction", "DOWN"),
                stops=stops,
                route_track_list=item.get("route_track_list", []),
            )
            schedules.append(sched)
        return schedules

    def create_train(self, schedule: TrainSchedule, initial_state: str = "READY") -> Train:
        """스케줄 기반 열차 생성"""
        train = Train(
            trn_no=schedule.trn_no,
            state=initial_state,
            schedule=schedule,
        )
        self._trains[train.trn_no] = train
        return train

    def get_train(self, trn_no: str) -> Optional[Train]:
        return self._trains.get(trn_no)

    def get_all_trains(self) -> list[Train]:
        return list(self._trains.values())

    def get_trains_on_track(self, lncr_nm: str) -> list[Train]:
        """특정 궤도에 있는 열차 목록"""
        return [t for t in self._trains.values() if lncr_nm in t.occupied_lncrs]

    @property
    def train_count(self) -> int:
        return len(self._trains)
