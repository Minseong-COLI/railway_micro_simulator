from __future__ import annotations

import csv
import json
import os
from typing import Optional

from src.models.infra import TrackCircuit, Station


class InfraManager:
    """궤도회로, 역 등 인프라 엔티티 통합 관리"""

    def __init__(self):
        self._track_circuits: dict[str, TrackCircuit] = {}
        self._stations: dict[str, Station] = {}
        self._lncr_to_stn: dict[str, str] = {}  # lncr_nm → stn_cd 역참조
        self.has_stop_tc_data: bool = False  # master_tc_stop 로드 여부
        self._faulted_tcs: set[str] = set()  # 장애 궤도회로

    def load_static_data(self, path: str) -> None:
        """형상 정보 디렉토리에서 인프라 데이터 로드"""
        self._load_track_circuits(f"{path}/track_circuits.json")
        self._load_stations(f"{path}/stations.json")
        # rawdata/master_tc_stop.csv (있으면)
        rawdata_dir = os.path.join(os.path.dirname(os.path.dirname(path)), "rawdata")
        stop_csv = os.path.join(rawdata_dir, "master_tc_stop.csv")
        if os.path.exists(stop_csv):
            self._load_stop_tcs(stop_csv)

    def _load_track_circuits(self, filepath: str) -> None:
        with open(filepath, encoding="utf-8") as f:
            data = json.load(f)
        for item in data:
            tc = TrackCircuit(
                lncr_nm=item["lncr_nm"],
                length=item.get("length", 0.0),
                stn_cd=item.get("stn_cd"),
                is_rt_trigger=item.get("is_rt_trigger", False),
                is_rt_related=item.get("is_rt_related", False),
                direction=item.get("direction"),
            )
            self._track_circuits[tc.lncr_nm] = tc

    def _load_stations(self, filepath: str) -> None:
        with open(filepath, encoding="utf-8") as f:
            data = json.load(f)
        for item in data:
            stn = Station(
                stn_cd=item["stn_cd"],
                stn_nm=item["stn_nm"],
                track_circuits=item.get("track_circuits", []),
            )
            self._stations[stn.stn_cd] = stn
            for lncr_nm in stn.track_circuits:
                self._lncr_to_stn[lncr_nm] = stn.stn_cd

    def _load_stop_tcs(self, filepath: str) -> None:
        """master_tc_stop.csv에서 정차 궤도 표시."""
        count = 0
        with open(filepath, encoding="utf-8") as f:
            reader = csv.reader(f)
            next(reader)  # header
            for row in reader:
                tc_name = row[1]
                gl_stn_cd = row[2] if len(row) > 2 else ""
                if tc_name.startswith("E_T_"):
                    full_name = tc_name
                elif gl_stn_cd:
                    full_name = f"{gl_stn_cd}_{tc_name}"
                else:
                    full_name = tc_name
                tc = self._track_circuits.get(full_name)
                if tc:
                    tc.is_stop_tc = True
                    count += 1
        if count > 0:
            self.has_stop_tc_data = True

    # --- 궤도회로 조회/조작 ---

    def get_track_circuit(self, lncr_nm: str) -> Optional[TrackCircuit]:
        return self._track_circuits.get(lncr_nm)

    def occupy_track(self, lncr_nm: str, trn_no: str) -> None:
        tc = self._track_circuits[lncr_nm]
        tc.state = "OCCUPIED"
        tc.occupied_by = trn_no

    def release_track(self, lncr_nm: str) -> None:
        tc = self._track_circuits[lncr_nm]
        tc.state = "RELEASE"
        tc.occupied_by = None

    def lock_track(self, lncr_nm: str, trn_no: str) -> None:
        tc = self._track_circuits[lncr_nm]
        tc.locked_by = trn_no

    def unlock_track(self, lncr_nm: str) -> None:
        tc = self._track_circuits[lncr_nm]
        tc.locked_by = None

    def fault_track(self, lncr_nm: str) -> None:
        """궤도회로 장애 설정 (OCCUPIED + sentinel)"""
        tc = self._track_circuits.get(lncr_nm)
        if tc and tc.state != "OCCUPIED":
            tc.state = "OCCUPIED"
            tc.occupied_by = "__FAULT__"
        self._faulted_tcs.add(lncr_nm)

    def clear_fault(self, lncr_nm: str) -> None:
        """궤도회로 장애 해제"""
        tc = self._track_circuits.get(lncr_nm)
        if tc and tc.occupied_by == "__FAULT__":
            tc.state = "RELEASE"
            tc.occupied_by = None
        self._faulted_tcs.discard(lncr_nm)

    def is_faulted(self, lncr_nm: str) -> bool:
        return lncr_nm in self._faulted_tcs

    def is_route_trigger(self, lncr_nm: str) -> bool:
        tc = self._track_circuits.get(lncr_nm)
        return tc.is_rt_trigger if tc else False

    # --- 역 조회 ---

    def get_station(self, stn_cd: str) -> Optional[Station]:
        return self._stations.get(stn_cd)

    def get_station_by_lncr(self, lncr_nm: str) -> Optional[Station]:
        stn_cd = self._lncr_to_stn.get(lncr_nm)
        if stn_cd:
            return self._stations.get(stn_cd)
        # stn_cd가 역참조에 없으면 TrackCircuit의 stn_cd로 조회
        tc = self._track_circuits.get(lncr_nm)
        if tc and tc.stn_cd:
            return self._stations.get(tc.stn_cd)
        return None

    @property
    def track_circuit_count(self) -> int:
        return len(self._track_circuits)

    @property
    def station_count(self) -> int:
        return len(self._stations)
