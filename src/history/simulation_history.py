from __future__ import annotations

import json
import os
from datetime import datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.models.event import Event
    from src.models.train import Train


class SimulationHistory:
    """시뮬레이션 이력 기록"""

    def __init__(self):
        self.event_log: list[dict] = []
        self.lncr_occupancy_log: list[dict] = []
        self.stop_records: list[dict] = []
        self.train_end_records: list[dict] = []
        self.delay_alarms: list[dict] = []
        self.incident_log: list[dict] = []
        self.predicted_paths: list[dict] = []

    def record_lncr_pass(self, event: Event) -> None:
        self.event_log.append({
            "time": event.time.isoformat(),
            "type": "LNCR_PASS",
            "trn_no": event.trn_no,
            "lncr_nm": event.lncr_nm,
        })

    def record_predicted_path(self, trn_no: str, points: list[dict]) -> None:
        """물리 기반 예측 경로 기록 (10초 간격으로 샘플링하여 데이터 크기 최적화)"""
        for i, pt in enumerate(points):
            if i % 10 != 0 and i != len(points) - 1:
                continue

            # datetime 객체인 경우 isoformat 처리
            t = pt["time"]
            if isinstance(t, datetime):
                t = t.isoformat()

            self.predicted_paths.append({
                "trn_no": trn_no,
                "time": t,
                "lncr_nm": pt["lncr_nm"],
                "rel_dist": pt["rel_dist"],
                "speed": pt["speed"],
                "mode": pt["mode"]
            })
        print(f"DEBUG: SimulationHistory recorded {len(points)} points for {trn_no}, stored {len(self.predicted_paths)} total predicted path points", flush=True)

    def record_stay(self, trn_no: str, lncr_nm: str, time: datetime, phase: str) -> None:
        """STAY 시작/종료 기록. phase='START' or 'END'."""
        self.event_log.append({
            "time": time.isoformat(),
            "type": f"STAY_{phase}",
            "trn_no": trn_no,
            "lncr_nm": lncr_nm,
        })

    def record_stop_event(self, trn_no: str, lncr_nm: str, time: datetime, phase: str) -> None:
        """STOP 시작/종료 기록 (TG 수평선용). phase='START' or 'END'."""
        self.event_log.append({
            "time": time.isoformat(),
            "type": f"STOP_{phase}",
            "trn_no": trn_no,
            "lncr_nm": lncr_nm,
        })

    def record_lncr_occupy(self, time: datetime, lncr_nm: str, trn_no: str) -> None:
        self.lncr_occupancy_log.append({
            "time": time.isoformat(),
            "lncr_nm": lncr_nm,
            "status": "OCCUPIED",
            "by": trn_no,
        })

    def record_lncr_release(self, time: datetime, lncr_nm: str) -> None:
        self.lncr_occupancy_log.append({
            "time": time.isoformat(),
            "lncr_nm": lncr_nm,
            "status": "RELEASE",
            "by": None,
        })

    def record_stop(self, train: Train, stn_cd: str, time: datetime) -> None:
        self.stop_records.append({
            "trn_no": train.trn_no,
            "stn_cd": stn_cd,
            "arrival_time": time.isoformat(),
            "departure_time": None,
        })

    def record_departure(self, trn_no: str, stn_cd: str, time: datetime) -> None:
        for rec in reversed(self.stop_records):
            if rec["trn_no"] == trn_no and rec["stn_cd"] == stn_cd and rec["departure_time"] is None:
                rec["departure_time"] = time.isoformat()
                break

    def record_train_end(self, train: Train, time: datetime) -> None:
        self.train_end_records.append({
            "trn_no": train.trn_no,
            "end_time": time.isoformat(),
        })

    def record_long_delay_alarm(self, event: Event, train: Train) -> None:
        self.delay_alarms.append({
            "time": event.time.isoformat(),
            "trn_no": train.trn_no,
            "lncr_nm": event.lncr_nm,
            "state": train.state,
            "stay_since": train.stay_since.isoformat() if train.stay_since else None,
        })

    def record_incident(self, time: datetime, incident_id: str, incident_type: str,
                        phase: str, description: str = "", details: dict = None) -> None:
        self.incident_log.append({
            "time": time.isoformat(),
            "incident_id": incident_id,
            "type": incident_type,
            "phase": phase,  # "START" | "END"
            "description": description,
            **(details or {}),
        })

    def summary(self) -> dict:
        result = {
            "total_events": len(self.event_log),
            "total_trains_completed": len(self.train_end_records),
            "total_stops": len(self.stop_records),
            "total_delay_alarms": len(self.delay_alarms),
            "total_lncr_changes": len(self.lncr_occupancy_log),
            "total_predicted_points": len(self.predicted_paths),
        }
        if self.incident_log:
            result["total_incidents"] = len(self.incident_log) // 2  # START+END pairs
        return result

    def save(self, output_dir: str) -> None:
        os.makedirs(output_dir, exist_ok=True)
        files = {
            "event_log.json": self.event_log,
            "lncr_occupancy_log.json": self.lncr_occupancy_log,
            "stop_records.json": self.stop_records,
            "train_end_records.json": self.train_end_records,
            "delay_alarms.json": self.delay_alarms,
            "predicted_path.json": self.predicted_paths,
            "summary.json": self.summary(),
        }
        if self.incident_log:
            files["incident_log.json"] = self.incident_log
        for filename, data in files.items():
            with open(os.path.join(output_dir, filename), "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
