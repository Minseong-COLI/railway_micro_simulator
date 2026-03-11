"""열차운행선도(TG: Train Graph) 시각화

사용법:
    python3 utils/plot_tg.py                                  # 시뮬레이션 실행 + TG
    python3 utils/plot_tg.py --from-output                    # 기존 output/ 결과로 TG
    python3 utils/plot_tg.py --from-output --y-axis index     # 궤도회로 순번 기준
    python3 utils/plot_tg.py --from-output --split-dwell      # 정차시간 분리 표시
    python3 utils/plot_tg.py --from-output --show-schedule    # 스케줄 오버레이 (rawdata)
    python3 utils/plot_tg.py --from-output --full-range       # Y축 전체 범위 (기본: 광명-대전)
    python3 utils/plot_tg.py --from-output --calibrate        # 열차별 거리보정 (공식거리 기준)
    python3 utils/plot_tg.py --trains A0001,A0003             # 특정 열차만
    python3 utils/plot_tg.py --model lstm                     # LSTM 모델로 시뮬 + TG
    python3 utils/plot_tg.py --model physics                  # 물리 엔진 모델로 시뮬 + TG
"""

import argparse
import csv
import json
import os
import sys
from collections import deque

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from datetime import datetime, timedelta
from matplotlib.lines import Line2D

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)
RAWDATA_DIR = os.path.join(BASE_DIR, "rawdata")

# 주요 역 (TG Y축 라벨용) - 하행 방향 순서
LABELED_STATIONS = [
    ("04", "광명"),
    ("20", "천안아산"),
    ("24", "오송"),
    ("011668", "대전"),
    ("47", "김천구미"),
    ("013271", "동대구"),
    ("74", "경주"),
    ("84", "울산"),
    ("014445", "부산"),
]

# Y축 표시 범위 (km). None이면 전체 표시.
# 현재 PIT 데이터가 광명~오송 구간만 커버하므로 해당 범위로 제한.
# 추후 전체 노선 연결 시 None으로 변경.
PLOT_Y_RANGE_KM = (0, 140)


def build_track_maps(static_path: str, schedule_path: str = None) -> dict:
    """궤도회로 거리/순번 매핑 생성.

    사전계산 경로(route_track_list)가 있으면 DOWN/UP 기준 경로에서
    누적 거리를 계산하여 정확한 매핑을 생성한다.
    경로가 없으면 PIT chain 추적으로 폴백한다.

    Returns:
        {
            "track_distances": {lncr_nm: 누적거리(m)},
            "stn_distances":   {stn_cd: 누적거리(m)},
            "track_indices":   {lncr_nm: 순번(int)},
            "stn_indices":     {stn_cd: 순번(int)},
            "tc_stn_cds":      {lncr_nm: stn_cd},
        }
    """
    with open(os.path.join(static_path, "pit_table.json"), encoding="utf-8") as f:
        pit = {e["lncr_nm"]: e for e in json.load(f)}
    with open(os.path.join(static_path, "track_circuits.json"), encoding="utf-8") as f:
        tcs = {tc["lncr_nm"]: tc for tc in json.load(f)}

    track_distances = {}
    stn_distances = {}
    tc_stn_cds = {}

    # 사전계산 경로 수집
    all_routes = []  # [(direction, route_track_list), ...]
    if schedule_path and os.path.exists(schedule_path):
        with open(schedule_path, encoding="utf-8") as f:
            for s in json.load(f):
                if s.get("route_track_list"):
                    all_routes.append((s["direction"], s["route_track_list"]))

    def _assign(tc_name, dist):
        """거리 할당 + 역 거리 등록 헬퍼."""
        if tc_name not in track_distances:
            track_distances[tc_name] = dist
        tc = tcs.get(tc_name, {})
        stn_cd = tc.get("stn_cd")
        if stn_cd:
            tc_stn_cds[tc_name] = stn_cd
            if stn_cd not in stn_distances:
                stn_distances[stn_cd] = dist

    # 경로에 실제 등장하는 궤도 집합 (인덱스 계산용)
    route_track_set = set()
    for _, route in all_routes:
        route_track_set.update(route)

    if all_routes:
        # === Route-based mapping ===
        # 1단계: DOWN 경로 먼저 처리 → max_down_dist 확정
        # 2단계: UP 경로는 max_down_dist에 맞춰 스케일링
        # _assign은 이미 매핑된 궤도를 덮어쓰지 않으므로,
        # 첫 기준 경로가 우선, 이후 경로는 빠진 궤도만 보완.
        for direction, route in all_routes:
            if direction == "DOWN":
                cum = 0.0
                for tc_name in route:
                    _assign(tc_name, cum)
                    cum += tcs.get(tc_name, {}).get("length", 0.0)

        # DOWN 최대 거리 (UP 스케일링 기준)
        max_down_dist = max(track_distances.values()) if track_distances else 0

        for direction, route in all_routes:
            if direction == "UP":
                total_len = sum(
                    tcs.get(tc, {}).get("length", 0.0) for tc in route
                )
                if total_len <= 0:
                    continue
                cum = 0.0
                for tc_name in route:
                    # UP 거리를 DOWN 스케일에 맞춤
                    ref = max_down_dist if max_down_dist > 0 else total_len
                    dist = ref * (1.0 - cum / total_len)
                    _assign(tc_name, dist)
                    cum += tcs.get(tc_name, {}).get("length", 0.0)
    else:
        # === PIT chain fallback (사전계산 경로 없을 때) ===
        current = "E_T_0417J"
        visited = set()
        cum_dist = 0.0
        while current and current not in visited:
            visited.add(current)
            tc = tcs.get(current, {})
            _assign(current, cum_dist)
            cum_dist += tc.get("length", 0.0)
            entry = pit.get(current, {})
            nd = entry.get("next_down", [])
            current = nd[0] if len(nd) >= 1 else None

        # BFS로 일반선 트랙 확장 탐색
        queue = deque(track_distances.keys())
        while queue:
            t = queue.popleft()
            entry = pit.get(t, {})
            t_dist = track_distances[t]
            t_len = tcs.get(t, {}).get("length", 0.0)
            for neighbor in (entry.get("next_down", [])
                             + entry.get("next_up", [])):
                if neighbor in track_distances:
                    continue
                if neighbor.startswith("E_T_"):
                    continue
                _assign(neighbor, t_dist + t_len)
                queue.append(neighbor)

    # Phase 3: 잔여 궤도 폴백 (stn_cd 기반 역 위치 매핑)
    for lncr_nm, tc in tcs.items():
        stn_cd = tc.get("stn_cd")
        if stn_cd:
            tc_stn_cds[lncr_nm] = stn_cd
        if lncr_nm not in track_distances:
            if stn_cd and stn_cd in stn_distances:
                track_distances[lncr_nm] = stn_distances[stn_cd]

    # 인덱스: 경로 사용 궤도만 거리순 정렬 → 순번 할당
    # 미사용 궤도(일반선 내부 등)가 인덱스를 왜곡하지 않도록 제외
    max_dist = max(track_distances.values()) if track_distances else 1
    if route_track_set:
        sorted_route_tracks = sorted(
            ((tc, d) for tc, d in track_distances.items()
             if tc in route_track_set),
            key=lambda x: x[1],
        )
        max_route_idx = len(sorted_route_tracks) - 1
        track_indices = {tc: i for i, (tc, _) in enumerate(sorted_route_tracks)}
        # 경로 미사용 궤도: 거리 비례 인덱스 보간
        for tc_name, d in track_distances.items():
            if tc_name not in track_indices:
                track_indices[tc_name] = int(d / max_dist * max_route_idx)
    else:
        sorted_tracks = sorted(track_distances.items(), key=lambda x: x[1])
        track_indices = {tc: i for i, (tc, _) in enumerate(sorted_tracks)}

    stn_indices = {}
    for tc_name, i in track_indices.items():
        stn_cd = tc_stn_cds.get(tc_name)
        if stn_cd and stn_cd not in stn_indices:
            stn_indices[stn_cd] = i

    return {
        "track_distances": track_distances,
        "stn_distances": stn_distances,
        "track_indices": track_indices,
        "stn_indices": stn_indices,
        "tc_stn_cds": tc_stn_cds,
    }


def build_schedule_stn_map() -> dict:
    """rawdata/schedule_table + avg_dwell에서 역코드 → 광명 기준 거리(m) 매핑 생성.

    Returns:
        {stn_cd: distance_from_gwangmyeong_m}
    """
    # 1) 역명 → 역코드 (avg_dwell에서)
    name_to_code = {}
    dwell_path = os.path.join(RAWDATA_DIR, "avg_dwell_by_train_station.csv")
    if os.path.exists(dwell_path):
        with open(dwell_path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                name_to_code[row["역명"]] = row["역코드"]

    # 2) 역명 → 누적거리(km) (schedule_table에서, 첫 번째 하행 열차 사용)
    name_to_dist_km = {}
    sch_dir = os.path.join(RAWDATA_DIR, "schedule_table")
    if os.path.exists(sch_dir):
        dates = sorted(d for d in os.listdir(sch_dir) if not d.startswith("."))
        if dates:
            down_dir = os.path.join(sch_dir, dates[-1], "경부선", "하행")
            if os.path.isdir(down_dir):
                csvs = sorted(os.listdir(down_dir))
                if csvs:
                    with open(os.path.join(down_dir, csvs[0]),
                              encoding="utf-8") as f:
                        for row in csv.DictReader(f):
                            stn_name = row["역명"]
                            cum_km = float(row["누적거리"])
                            if stn_name not in name_to_dist_km:
                                name_to_dist_km[stn_name] = cum_km

    # 3) 역코드 → 광명 기준 거리(m)
    # rawdata 누적거리는 서울=0 기준이므로 광명 오프셋 차감
    gm_dist_km = name_to_dist_km.get("광명", 0)
    stn_dist_map = {}
    for stn_name, stn_cd in name_to_code.items():
        if stn_name in name_to_dist_km:
            stn_dist_map[stn_cd] = (name_to_dist_km[stn_name] - gm_dist_km) * 1000

    return stn_dist_map


def _build_train_calibrator(
    route_track_list: list[str],
    direction: str,
    tcs: dict,
    sch_stn_dist: dict,
    stop_tc_to_stn_cd: dict = None,
) -> list[tuple[float, float]] | None:
    """열차 경로의 누적TC거리 → 공식거리 앵커 포인트 생성.

    Args:
        route_track_list: 열차의 사전계산 경로 궤도 리스트
        direction: "DOWN" 또는 "UP"
        tcs: {lncr_nm: {"length": m, "stn_cd": ...}}
        sch_stn_dist: {stn_cd: official_distance_m} (광명=0 기준)
        stop_tc_to_stn_cd: {lncr_nm: stn_cd} stop TC 매핑 (master_tc_stop 기반)

    Returns:
        [(tc_cum, official_dist), ...] 오름차순 정렬, 또는 None (앵커 부족)
    """
    # 경로 따라 누적거리 계산
    cum = 0.0
    tc_cum = {}
    for tc_name in route_track_list:
        tc_cum[tc_name] = cum
        cum += tcs.get(tc_name, {}).get("length", 0.0)

    # 경로상 역 위치: stop TC 우선, 없으면 stn_cd 폴백
    stn_first_cum = {}
    # 1차: stop TC 탐색 (승강장 정차 궤도 = 정확한 위치)
    if stop_tc_to_stn_cd:
        for tc_name in route_track_list:
            stn_cd = stop_tc_to_stn_cd.get(tc_name)
            if stn_cd and stn_cd not in stn_first_cum:
                stn_first_cum[stn_cd] = tc_cum[tc_name]
    # 2차: stop TC에 없는 역은 stn_cd로 폴백 (역 구내 진입점)
    for tc_name in route_track_list:
        stn_cd = tcs.get(tc_name, {}).get("stn_cd")
        if stn_cd and stn_cd not in stn_first_cum:
            stn_first_cum[stn_cd] = tc_cum[tc_name]

    # 앵커 생성: (tc_cum_dist, official_dist)
    anchors = []
    for stn_cd, tc_dist in stn_first_cum.items():
        if stn_cd in sch_stn_dist:
            anchors.append((tc_dist, sch_stn_dist[stn_cd]))

    if len(anchors) < 2:
        return None

    # tc_cum 오름차순 정렬
    anchors.sort(key=lambda x: x[0])

    # 경로 시작/끝 외삽: 첫 앵커 이전, 마지막 앵커 이후 구간도 커버
    # 시작점 외삽
    if anchors[0][0] > 0:
        # 첫 두 앵커 기울기로 외삽
        tc0, off0 = anchors[0]
        tc1, off1 = anchors[1]
        slope = (off1 - off0) / (tc1 - tc0) if tc1 != tc0 else 0
        start_off = off0 - slope * tc0
        anchors.insert(0, (0.0, start_off))

    # 끝점 외삽
    total_cum = cum
    if anchors[-1][0] < total_cum:
        tc_a, off_a = anchors[-2]
        tc_b, off_b = anchors[-1]
        slope = (off_b - off_a) / (tc_b - tc_a) if tc_b != tc_a else 0
        end_off = off_b + slope * (total_cum - tc_b)
        anchors.append((total_cum, end_off))

    return anchors


def _calibrate_y(tc_cum_dist: float, anchors: list[tuple[float, float]]) -> float:
    """구간별 선형보간으로 tc 누적거리 → 공식거리 변환."""
    if tc_cum_dist <= anchors[0][0]:
        return anchors[0][1]
    if tc_cum_dist >= anchors[-1][0]:
        return anchors[-1][1]

    for i in range(len(anchors) - 1):
        tc_a, off_a = anchors[i]
        tc_b, off_b = anchors[i + 1]
        if tc_a <= tc_cum_dist <= tc_b:
            if tc_b == tc_a:
                return off_a
            t = (tc_cum_dist - tc_a) / (tc_b - tc_a)
            return off_a + t * (off_b - off_a)

    return anchors[-1][1]


def build_train_calibrators(
    schedule_path: str, tcs: dict, sch_stn_dist: dict,
    stop_tc_to_stn_cd: dict = None,
) -> dict:
    """전체 열차의 calibrator (앵커 리스트) 생성.

    Args:
        stop_tc_to_stn_cd: {lncr_nm: stn_cd} stop TC 매핑 (master_tc_stop 기반).
            없으면 track_circuits.json의 stn_cd만 사용.

    Returns:
        {trn_no: {"anchors": [...], "tc_cum": {lncr_nm: cum_dist}}}
    """
    with open(schedule_path, encoding="utf-8") as f:
        scheds = json.load(f)

    calibrators = {}
    for s in scheds:
        trn_no = s["trn_no"]
        route = s.get("route_track_list")
        if not route:
            continue
        direction = s["direction"]
        anchors = _build_train_calibrator(
            route, direction, tcs, sch_stn_dist, stop_tc_to_stn_cd
        )
        if not anchors:
            continue

        # TC별 누적거리도 미리 계산
        cum = 0.0
        tc_cum = {}
        for tc_name in route:
            tc_cum[tc_name] = cum
            cum += tcs.get(tc_name, {}).get("length", 0.0)

        calibrators[trn_no] = {"anchors": anchors, "tc_cum": tc_cum}

    return calibrators


def load_stop_tc_map() -> dict:
    """rawdata/master_tc_stop.csv → {lncr_nm: 역명} (정차 궤도 → 역명).

    일반선 궤도는 역코드를 prefix로 붙여 full lncr_nm 생성.
    """
    path = os.path.join(RAWDATA_DIR, "master_tc_stop.csv")
    if not os.path.exists(path):
        return {}
    tc_map = {}
    with open(path, encoding="utf-8") as f:
        reader = csv.reader(f)
        next(reader)  # header
        for row in reader:
            stn_name = row[0]
            tc_name = row[1]
            gl_stn_cd = row[2] if len(row) > 2 else ""
            if tc_name.startswith("E_T_"):
                full_name = tc_name
            elif gl_stn_cd:
                full_name = f"{gl_stn_cd}_{tc_name}"
            else:
                full_name = tc_name
            tc_map[full_name] = stn_name
    return tc_map


def load_avg_dwell() -> tuple[dict, dict]:
    """avg_dwell CSV 로드.

    Returns:
        by_train_station: {(열차번호, 역명): 평균정차시간(초)}
        stn_name_to_code: {역명: 역코드}
    """
    by_train_station = {}
    stn_name_to_code = {}
    path = os.path.join(RAWDATA_DIR, "avg_dwell_by_train_station.csv")
    if not os.path.exists(path):
        return by_train_station, stn_name_to_code
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            trn_no = row["열차번호"]
            stn_name = row["역명"]
            stn_code = row["역코드"]
            by_train_station[(trn_no, stn_name)] = float(row["평균정차시간(초)"])
            stn_name_to_code[stn_name] = stn_code
    return by_train_station, stn_name_to_code


def load_rawdata_schedule_lines(
    stn_y_map: dict,
    date_str: str = "2026-03-06",
) -> dict[str, list[tuple[datetime, float]]]:
    """rawdata/schedule_table → {trn_no: [(datetime, y_meters), ...]}.

    stn_y_map의 Y좌표를 사용하여 시뮬레이션과 동일한 좌표계로 스케줄 생성.
    역명 → 역코드 → stn_y_map[역코드] 체인으로 Y 위치 결정.
    """
    # 역명 → 역코드 매핑
    name_to_code = {}
    dwell_path = os.path.join(RAWDATA_DIR, "avg_dwell_by_train_station.csv")
    if os.path.exists(dwell_path):
        with open(dwell_path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                name_to_code[row["역명"]] = row["역코드"]

    # 역명 → y_meters (stn_y_map 경유)
    station_y = {}
    for name, code in name_to_code.items():
        if code in stn_y_map:
            station_y[name] = stn_y_map[code]

    if not station_y:
        return {}

    result = {}
    sch_dir = os.path.join(RAWDATA_DIR, "schedule_table")
    if not os.path.isdir(sch_dir):
        return result
    dates = sorted(d for d in os.listdir(sch_dir) if not d.startswith("."))
    if not dates:
        return result
    base_dir = os.path.join(sch_dir, dates[-1], "경부선")
    base_date = datetime.strptime(date_str, "%Y-%m-%d")

    for direction in ["하행", "상행"]:
        dir_path = os.path.join(base_dir, direction)
        if not os.path.isdir(dir_path):
            continue

        for csv_file in sorted(os.listdir(dir_path)):
            if not csv_file.endswith(".csv"):
                continue
            trn_no = csv_file.replace(".csv", "").upper()

            with open(os.path.join(dir_path, csv_file), encoding="utf-8") as f:
                rows = list(csv.DictReader(f))

            points = []
            prev_t = None
            day_offset = timedelta()

            for row in rows:
                stn_name = row["역명"]
                if stn_name not in station_y:
                    continue
                y_m = station_y[stn_name]

                for time_str in [row.get("도착", ""), row.get("출발", "")]:
                    if not time_str or not time_str.strip():
                        continue
                    parts = time_str.strip().split(":")
                    h, m = int(parts[0]), int(parts[1])
                    s = int(parts[2]) if len(parts) > 2 else 0
                    t = base_date + timedelta(
                        hours=h, minutes=m, seconds=s
                    ) + day_offset
                    if prev_t and t < prev_t - timedelta(minutes=5):
                        day_offset += timedelta(days=1)
                        t += timedelta(days=1)
                    prev_t = t
                    if points and points[-1] == (t, y_m):
                        continue
                    points.append((t, y_m))

            if len(points) >= 2:
                result[trn_no] = points

    return result


def _get_stop_station_names(schedule: dict, stn_name_to_code: dict) -> set:
    """스케줄에서 정차역 역명 set 반환 (dwell_time > 0인 역)."""
    code_to_name = {v: k for k, v in stn_name_to_code.items()}
    names = set()
    for stop in schedule.get("stops", []):
        if stop.get("dwell_time", 0) > 0:
            stn_cd = stop["stn_cd"]
            if stn_cd in code_to_name:
                names.add(code_to_name[stn_cd])
    return names


def run_simulation(max_events=None, seed=42, model_type="random",
                    weights_dir=None, date_str="2025-03-06"):
    """시뮬레이션 실행 후 event_log 반환"""
    from src.config import SimulationConfig
    from src.core.event_manager import EventManager
    from src.core.initializer import Initializer
    from src.core.simulator import Simulator
    from src.history.simulation_history import SimulationHistory
    from src.logic.route_decision import RouteDecision
    from src.logic.route_strategies import AllPermitStrategy
    from src.logic.track_circuit_graph import TrackCircuitGraph
    from src.prediction.random_model import RandomModel
    from src.runtime.infra_manager import InfraManager
    from src.runtime.train_manager import TrainManager

    static_path = os.path.join(BASE_DIR, "data", "static")
    schedule_path = os.path.join(BASE_DIR, "data", "schedule", "train_schedule.json")

    cfg = SimulationConfig(
        static_data_path=static_path,
        schedule_path=schedule_path,
        max_events=max_events,
    )
    em = EventManager()
    tm = TrainManager()
    im = InfraManager()
    tg = TrackCircuitGraph()
    hist = SimulationHistory()

    init = Initializer(em, tm, im, tg)
    init.initialize(cfg)

    if model_type == "lstm":
        from src.prediction.lstm_model import LSTMModel
        w = weights_dir or os.path.join(BASE_DIR, "prediction_model", "v8", "weights")
        model = LSTMModel(weights_dir=w, date_str=date_str)
    elif model_type == "physics":
        from src.prediction.physics_model import PhysicsModel
        model = PhysicsModel(im, seed=seed)
    else:
        model = RandomModel(im, seed=seed)
    has_precomputed = any(
        t.schedule.route_track_list for t in tm.get_all_trains() if t.schedule
    )
    if has_precomputed:
        rd = None
    else:
        strat = AllPermitStrategy()
        strat.load_routes(os.path.join(static_path, "routes.json"))
        rd = RouteDecision(im, tg, strat)

    sim = Simulator(
        config=cfg, event_manager=em, train_manager=tm,
        infra_manager=im, track_graph=tg, prediction_model=model,
        history=hist, route_decision=rd,
    )
    sim.run()
    hist.save(os.path.join(BASE_DIR, "output"))

    print(f"시뮬레이션 완료: {sim.event_count} 이벤트, "
          f"{hist.summary()['total_trains_completed']}/{tm.train_count} 완주")

    return hist.event_log


def load_event_log(output_path: str) -> list[dict]:
    with open(os.path.join(output_path, "event_log.json"), encoding="utf-8") as f:
        return json.load(f)


def load_schedules(schedule_path: str) -> dict:
    with open(schedule_path, encoding="utf-8") as f:
        return {s["trn_no"]: s for s in json.load(f)}


def _build_schedule_points(schedule: dict, stn_y_map: dict,
                           y_scale: float) -> list[tuple]:
    """스케줄 stops → [(datetime, y), ...] 리스트 생성.

    자정 넘김 처리: 시각이 역행하면 이후 모든 시각에 +1일 적용.
    """
    points = []
    stops = schedule.get("stops", [])
    day_offset = timedelta()
    prev_time = None

    for stop in stops:
        stn_cd = stop.get("stn_cd")
        if stn_cd not in stn_y_map:
            continue
        y_val = stn_y_map[stn_cd] * y_scale
        for t_str in [stop.get("arrival"), stop.get("departure")]:
            if not t_str:
                continue
            t = datetime.fromisoformat(t_str) + day_offset
            if prev_time and t < prev_time - timedelta(minutes=5):
                day_offset += timedelta(days=1)
                t += timedelta(days=1)
            prev_time = t
            # 동일 역 도착/출발 중복 제거
            if points and points[-1] == (t, y_val):
                continue
            points.append((t, y_val))
    return points


def plot_tg(
    event_log: list[dict],
    track_y_map: dict,
    stn_y_map: dict,
    schedules: dict,
    y_mode: str = "distance",
    train_filter: list[str] = None,
    output_file: str = "output/train_graph.png",
    min_stations: int = 3,
    split_dwell: bool = False,
    stop_tc_map: dict = None,
    avg_dwell_by_train_station: dict = None,
    stn_name_to_code: dict = None,
    show_schedule: bool = False,
    rawdata_schedule: dict = None,
    y_range_km: tuple = None,
    calibrators: dict = None,
    tc_stn_cds: dict = None,  # 추가: 궤도-역 매핑
):
    """열차운행선도(TG) 그리기"""
    y_scale = 1 / 1000 if y_mode == "distance" else 1

    # 열차별 이벤트 수집: [(time, lncr_nm, type), ...]
    train_events: dict[str, list[tuple[datetime, str, str]]] = {}
    for ev in event_log:
        trn_no = ev["trn_no"]
        if train_filter and trn_no not in train_filter:
            continue
            
        # 가독성을 위해 TG에 불필요한 이벤트 필터링
        if ev.get("type") in ("INCIDENT_START", "INCIDENT_END", "LONG_DELAY_CHECK"):
            continue
            
        # calibrate 모드에서는 track_y_map에 없어도 calibrator에 있으면 OK
        if calibrators and trn_no in calibrators:
            cal = calibrators[trn_no]
            if ev["lncr_nm"] not in cal["tc_cum"] and ev["lncr_nm"] not in track_y_map:
                continue
        elif ev["lncr_nm"] not in track_y_map:
            continue
            
        t = datetime.fromisoformat(ev["time"])
        train_events.setdefault(trn_no, []).append((t, ev["lncr_nm"], ev.get("type", "LNCR_PASS")))

    # (time, y) 포인트 생성
    trains: dict[str, list[tuple[datetime, float]]] = {}
    split_stats = {}
    
    for trn_no, evts in train_events.items():
        # --split-dwell이 활성화되었으나 로그에 STOP_* 이벤트가 없는 경우에만 기존 로직 사용 (폴백)
        has_logged_stops = any(e[2].startswith("STOP_") for e in evts)
        
        if split_dwell and not has_logged_stops and avg_dwell_by_train_station is not None:
            # (evts 구조 변경에 맞춘 legacy call 생략 - 필요시 수정)
            points = [] # 임시
        else:
            # 로그에 명시된 이벤트를 기반으로 좌표 결정
            points = []
            for i in range(len(evts)):
                t, lncr, knd = evts[i]
                
                # Y 결정 로직: 이벤트 의미에 따라 Y 결정
                if knd in ("STOP_START", "STOP_END"):
                    # 정차 이벤트는 해당 역의 위치로 고정 (수평선 형성)
                    stn_cd = tc_stn_cds.get(lncr) if tc_stn_cds else None
                    if stn_cd in stn_y_map:
                        y_val = stn_y_map[stn_cd]
                    else:
                        y_val = track_y_map.get(lncr, 0)
                elif knd == "LNCR_PASS" and i + 1 < len(evts):
                    # 통과(탈출) 이벤트는 '다음' 궤도의 시작점을 Y로 사용 (사선 이동 형성)
                    next_lncr = evts[i+1][1]
                    y_val = track_y_map.get(next_lncr, track_y_map.get(lncr, 0))
                else:
                    y_val = track_y_map.get(lncr, 0)

                # 보정(Calibration) 적용
                if calibrators and trn_no in calibrators:
                    cal = calibrators[trn_no]
                    # LNCR_PASS인 경우 탈출 지점(다음 궤도 시작점) 기준으로 보정
                    ref_lncr = evts[i+1][1] if (knd == "LNCR_PASS" and i + 1 < len(evts)) else lncr
                    tc_cum_dist = cal["tc_cum"].get(ref_lncr)
                    if tc_cum_dist is not None:
                        y_val = _calibrate_y(tc_cum_dist, cal["anchors"])

                points.append((t, y_val * y_scale))

            # 중복 포인트 제거 (같은 시간, 같은 Y)
            if points:
                unique_points = [points[0]]
                for p in points[1:]:
                    if p != unique_points[-1]:
                        unique_points.append(p)
                points = unique_points
                
        trains[trn_no] = points

    if split_dwell and split_stats:
        total_splits = sum(len(v) for v in split_stats.values())
        print(f"split-dwell 적용: {len(split_stats)}대 열차, "
              f"총 {total_splits}개 정차역")
        for trn_no in sorted(split_stats)[:5]:
            for stn, total_s, dwell_s in split_stats[trn_no]:
                print(f"  {trn_no} {stn}: total={total_s:.0f}s, "
                      f"dwell={dwell_s:.0f}s, travel={max(total_s-dwell_s,0):.0f}s")
        if len(split_stats) > 5:
            print(f"  ... (나머지 {len(split_stats)-5}대 생략)")

    # 최소 역 수 필터
    if not train_filter:
        stn_y_set = {round(v * y_scale, 2) for v in stn_y_map.values()}
        tol = 1.0 if y_mode == "distance" else 3
        filtered = {}
        for trn_no, points in trains.items():
            visited = set()
            for _, y in points:
                for sy in stn_y_set:
                    if abs(round(y, 2) - sy) < tol:
                        visited.add(sy)
                        break
            if len(visited) >= min_stations:
                filtered[trn_no] = points
        trains = filtered

    if not trains:
        print("그릴 데이터가 없습니다.")
        return

    n_down = sum(1 for t in trains
                 if schedules.get(t, {}).get("direction") == "DOWN")
    n_up = sum(1 for t in trains
               if schedules.get(t, {}).get("direction") == "UP")
    print(f"TG 그리기: {len(trains)}대 열차 (하행 {n_down}, 상행 {n_up})")

    # --- 그래프 ---
    fig, ax = plt.subplots(figsize=(22, 12))

    down_color = "#1565C0"
    up_color = "#C62828"
    schedule_color = "#4CAF50"

    for trn_no, points in sorted(trains.items()):
        direction = schedules.get(trn_no, {}).get("direction", "DOWN")
        color = down_color if direction == "DOWN" else up_color
        alpha = 0.5 if len(trains) > 20 else 0.7
        lw = 0.7 if len(trains) > 30 else 1.0

        times = [p[0] for p in points]
        ys = [p[1] for p in points]
        ax.plot(times, ys, color=color, alpha=alpha, linewidth=lw)

    # 스케줄 오버레이
    n_schedule = 0
    if show_schedule:
        for trn_no in trains:
            # rawdata schedule (34개 역, 고밀도) 우선 사용
            raw_pts = rawdata_schedule.get(trn_no) if rawdata_schedule else None
            if raw_pts and len(raw_pts) >= 2:
                sch_times = [p[0] for p in raw_pts]
                sch_ys = [p[1] * y_scale for p in raw_pts]
                n_schedule += 1
            else:
                # 폴백: train_schedule.json stops
                sch = schedules.get(trn_no)
                if not sch:
                    continue
                sch_points = _build_schedule_points(sch, stn_y_map, y_scale)
                if len(sch_points) < 2:
                    continue
                sch_times = [p[0] for p in sch_points]
                sch_ys = [p[1] for p in sch_points]
                n_schedule += 1
            sch_alpha = 0.5 if len(trains) > 20 else 0.8
            ax.plot(sch_times, sch_ys, color=schedule_color,
                    linestyle="--", linewidth=1.5, alpha=sch_alpha)
        if n_schedule:
            src = "rawdata" if rawdata_schedule else "schedule.json"
            print(f"스케줄 오버레이: {n_schedule}대 ({src})")

    # 축
    ax.set_xlabel("시간", fontfamily="AppleGothic", fontsize=12)
    y_label = "거리 (km)" if y_mode == "distance" else "궤도회로 순번"
    ax.set_ylabel(y_label, fontfamily="AppleGothic", fontsize=12)

    mode_str = "거리 기준" if y_mode == "distance" else "궤도회로 순번 기준"
    ax.set_title(f"열차운행선도 ({mode_str})",
                 fontfamily="AppleGothic", fontsize=16, pad=15)

    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    ax.xaxis.set_major_locator(mdates.HourLocator())
    ax.xaxis.set_minor_locator(mdates.MinuteLocator(byminute=[0, 15, 30, 45]))
    fig.autofmt_xdate(rotation=45)

    ax.margins(x=0.02)
    fig.subplots_adjust(right=0.92)

    # Y축 범위 제한 (margins 이후에 설정해야 autoscale에 덮이지 않음)
    if y_range_km and y_mode == "distance":
        ax.set_ylim(y_range_km[0], y_range_km[1])

    # 주요 역 수평선 + 우측 라벨
    ylim = ax.get_ylim()
    xlim = ax.get_xlim()
    for stn_cd, stn_nm in LABELED_STATIONS:
        if stn_cd in stn_y_map:
            y_val = stn_y_map[stn_cd] * y_scale
            if not (ylim[0] <= y_val <= ylim[1]):
                continue
            ax.axhline(y=y_val, color="#9E9E9E", linewidth=0.5,
                       linestyle="-", alpha=0.5)
            ax.text(
                xlim[1], y_val, f" {stn_nm} ",
                fontsize=9, va="center", ha="left",
                color="#424242", fontfamily="AppleGothic",
                bbox=dict(boxstyle="round,pad=0.15", facecolor="white",
                          edgecolor="none", alpha=0.8),
            )

    # 범례
    legend_elements = [
        Line2D([0], [0], color=down_color, lw=2,
               label=f"하행 DOWN ({n_down}대)"),
        Line2D([0], [0], color=up_color, lw=2,
               label=f"상행 UP ({n_up}대)"),
    ]
    if show_schedule:
        legend_elements.append(
            Line2D([0], [0], color=schedule_color, lw=1.5, linestyle="--",
                   label="스케줄"))
    ax.legend(handles=legend_elements,
              prop={"family": "AppleGothic", "size": 10}, loc="upper left")

    ax.grid(True, alpha=0.2)
    ax.tick_params(labelsize=9)

    os.makedirs(os.path.dirname(output_file)
                if os.path.dirname(output_file) else ".", exist_ok=True)
    fig.savefig(output_file, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"TG 저장: {output_file}")


def _build_split_dwell_points(
    trn_no: str,
    evts: list[tuple[datetime, str]],
    track_y_map: dict,
    y_scale: float,
    stop_tc_map: dict,
    avg_dwell_by_train_station: dict,
    stn_name_to_code: dict,
    schedule: dict,
    calibrators: dict = None,
) -> tuple[list[tuple[datetime, float]], list[tuple[str, float, float]]]:
    """DOC_02 기반 정차시간 분리 포인트 생성.

    참고: prediction_model/v8/doc/DOC_02_정차시간_분리.md
    참고: ref/tg_example/evaluate_v8_dc.py plot_tg_diagram()

    정차 감지: lncr_next가 stop_tc_map의 정차 TC인 pair를 감지.
    시뮬레이터에서 dwell은 (TC_before → stop_TC) pair에 포함되므로
    도착하는 TC(lncr_next)를 기준으로 검사해야 한다.

    알고리즘:
      - 정차 감지된 쌍 (j, j+1): total_time에서 avg_dwell 분리
        travel = max(total_time - avg_dwell, 0)
        → arrival (time_j + travel, y_j+1) + departure (time_j+1, y_j+1)
      - split_applied set으로 역당 1회만 적용

    Returns:
        (points, applied_list)
        applied_list: [(station_name, total_sec, avg_dwell_sec), ...]
    """
    def _get_y(lncr_nm: str) -> float:
        """calibrator 우선, 폴백은 track_y_map."""
        if calibrators and trn_no in calibrators:
            cal = calibrators[trn_no]
            tc_cum_dist = cal["tc_cum"].get(lncr_nm)
            if tc_cum_dist is not None:
                return _calibrate_y(tc_cum_dist, cal["anchors"]) * y_scale
        return track_y_map.get(lncr_nm, 0) * y_scale

    stop_station_names = _get_stop_station_names(schedule, stn_name_to_code)

    points = []
    applied_list = []
    if not evts:
        return points, applied_list

    # 첫 포인트
    t0, lncr0 = evts[0]
    points.append((t0, _get_y(lncr0)))

    split_applied = set()

    for j in range(len(evts) - 1):
        t_cur, lncr_cur = evts[j]
        t_next, lncr_next = evts[j + 1]
        y_next = _get_y(lncr_next)

        # 정차 감지: lncr_next가 정차 TC인지 확인
        station = stop_tc_map.get(lncr_next) if stop_tc_map else None

        if (station
                and station in stop_station_names
                and station not in split_applied):
            avg_dwell = avg_dwell_by_train_station.get((trn_no, station))
            if avg_dwell and avg_dwell > 0:
                split_applied.add(station)
                total_sec = (t_next - t_cur).total_seconds()
                travel_sec = max(total_sec - avg_dwell, 0)
                # arrival: diagonal ends here
                arr_time = t_cur + timedelta(seconds=travel_sec)
                points.append((arr_time, y_next))
                # departure: horizontal dwell
                points.append((t_next, y_next))
                applied_list.append((station, total_sec, avg_dwell))
                continue

        points.append((t_next, y_next))

    return points, applied_list


def main():
    parser = argparse.ArgumentParser(description="열차운행선도(TG) 시각화")
    parser.add_argument("--from-output", action="store_true",
                        help="기존 output/ 결과 사용")
    parser.add_argument("--max-events", type=int, default=None,
                        help="최대 이벤트 수")
    parser.add_argument("--seed", type=int, default=42, help="랜덤 시드")
    parser.add_argument("--trains", type=str, default=None,
                        help="표시할 열차 (쉼표 구분)")
    parser.add_argument("--output", type=str, default=None,
                        help="출력 파일 (기본: output/train_graph_{y-axis}.png)")
    parser.add_argument("--min-stations", type=int, default=3,
                        help="최소 방문 역 수 (기본 3)")
    parser.add_argument("--model", choices=["random", "lstm", "physics"],
                        default="random", help="예측 모델 (random, lstm, physics)")
    parser.add_argument("--date", default="2025-03-06",
                        help="시뮬레이션 날짜 (LSTM용)")
    parser.add_argument("--weights-dir", default=None,
                        help="LSTM 가중치 디렉토리")
    parser.add_argument("--y-axis", choices=["distance", "index"],
                        default="distance",
                        help="Y축: distance (거리 km) 또는 index (궤도회로 순번)")
    parser.add_argument("--split-dwell", action="store_true",
                        help="정차시간 분리 시각화 (수평 구간으로 표시)")
    parser.add_argument("--show-schedule", action="store_true",
                        help="스케줄 라인 오버레이")
    parser.add_argument("--full-range", action="store_true",
                        help="Y축 전체 범위 표시 (기본: 광명-대전 구간만)")
    parser.add_argument("--calibrate", action="store_true",
                        help="열차별 거리보정 (공식 역간거리 기준 piecewise 보간)")
    args = parser.parse_args()

    static_path = os.path.join(BASE_DIR, "data", "static")
    schedule_path = os.path.join(BASE_DIR, "data", "schedule",
                                 "train_schedule.json")
    output_path = os.path.join(BASE_DIR, "output")

    maps = build_track_maps(static_path, schedule_path=schedule_path)
    tc_stn_cds = maps["tc_stn_cds"]

    # 시뮬레이션 데이터의 최대 거리 (범위 필터용)
    max_data_dist = max(maps["stn_distances"].values()) if maps["stn_distances"] else 0
    max_data_idx = max(maps["stn_indices"].values()) if maps["stn_indices"] else 0

    if args.y_axis == "distance":
        track_y_map = maps["track_distances"]
        stn_y_map = dict(maps["stn_distances"])
        # schedule_table 기반 공식 역거리로 덮어쓰기 (정확한 오버레이 위함)
        sch_stn_map = build_schedule_stn_map()
        for stn_cd, dist_m in sch_stn_map.items():
            if dist_m <= max_data_dist * 1.5: # 넉넉하게 범위 확인
                stn_y_map[stn_cd] = dist_m
                
        # 정차 궤도(Stop TC)의 위치를 해당 역의 공식 위치와 강제 동기화
        stop_tc_to_stn_name = load_stop_tc_map()
        avg_dwell_ts, stn_name_to_code = load_avg_dwell()
        for tc_nm, stn_name in stop_tc_to_stn_name.items():
            stn_cd = stn_name_to_code.get(stn_name)
            if stn_cd in stn_y_map:
                track_y_map[tc_nm] = stn_y_map[stn_cd]
    else:
        track_y_map = maps["track_indices"]
        stn_y_map = dict(maps["stn_indices"])
        # 데이터 범위 내 역만 인덱스 추정
        sch_stn_map = build_schedule_stn_map()
        for stn_cd, dist_m in sch_stn_map.items():
            if (stn_cd not in stn_y_map and max_data_dist > 0
                    and dist_m <= max_data_dist * 1.1):
                stn_y_map[stn_cd] = int(dist_m / max_data_dist * max_data_idx)

    if args.from_output:
        event_log = load_event_log(output_path)
        print(f"기존 결과 로드: {len(event_log)} 이벤트")
    else:
        event_log = run_simulation(
            max_events=args.max_events, seed=args.seed,
            model_type=args.model, weights_dir=args.weights_dir,
            date_str=args.date,
        )

    schedules = load_schedules(schedule_path)
    train_filter = args.trains.split(",") if args.trains else None

    # split-dwell / calibrate 공통 데이터 로드
    stop_tc_map_data = None
    avg_dwell_data = None
    stn_name_to_code = None
    if args.split_dwell or args.calibrate:
        stop_tc_map_data = load_stop_tc_map()
        avg_dwell_data, stn_name_to_code = load_avg_dwell()
        if args.split_dwell:
            if stop_tc_map_data:
                print(f"split-dwell: 정차궤도 {len(stop_tc_map_data)}개, "
                      f"열차별 평균정차시간 {len(avg_dwell_data)}개")
            else:
                print("경고: master_tc_stop.csv 없음 (split-dwell 비활성)")

    output_file = args.output or f"output/train_graph_{args.y_axis}.png"

    # 열차별 거리보정 (--calibrate)
    cal_data = None
    if args.calibrate and args.y_axis == "distance":
        with open(os.path.join(static_path, "track_circuits.json"),
                  encoding="utf-8") as f:
            tcs_raw = {tc["lncr_nm"]: tc for tc in json.load(f)}
        sch_stn_map_cal = build_schedule_stn_map()
        # stop TC → stn_cd 매핑 (앵커에 승강장 위치 사용)
        stop_tc_to_stn_cd = {}
        if stop_tc_map_data and stn_name_to_code:
            for lncr, stn_name in stop_tc_map_data.items():
                stn_cd = stn_name_to_code.get(stn_name)
                if stn_cd:
                    stop_tc_to_stn_cd[lncr] = stn_cd
        cal_data = build_train_calibrators(
            schedule_path, tcs_raw, sch_stn_map_cal, stop_tc_to_stn_cd
        )
        if cal_data:
            print("거리보정(calibrate): %d대 열차 앵커 생성 (stop TC 기준)"
                  % len(cal_data))
            # stn_y_map을 공식거리로 덮어쓰기 (기존 TC 거리→공식거리)
            for stn_cd, dist_m in sch_stn_map_cal.items():
                if 0 <= dist_m <= 140000:
                    stn_y_map[stn_cd] = dist_m
    elif args.calibrate and args.y_axis == "index":
        print("경고: --calibrate는 distance 모드에서만 동작합니다.")

    # rawdata 스케줄 로드 (calibrate 이후에 로드해야 공식거리 stn_y_map 반영)
    rawdata_sch = None
    if args.show_schedule:
        sim_date = event_log[0]["time"][:10] if event_log else args.date
        rawdata_sch = load_rawdata_schedule_lines(
            stn_y_map=stn_y_map, date_str=sim_date,
        )
        if rawdata_sch:
            print(f"rawdata 스케줄 로드: {len(rawdata_sch)}대")

    # Y축 범위
    y_range = None if args.full_range else PLOT_Y_RANGE_KM

    plot_tg(
        event_log, track_y_map, stn_y_map,
        schedules, y_mode=args.y_axis, train_filter=train_filter,
        output_file=output_file, min_stations=args.min_stations,
        split_dwell=args.split_dwell,
        stop_tc_map=stop_tc_map_data,
        avg_dwell_by_train_station=avg_dwell_data,
        stn_name_to_code=stn_name_to_code,
        show_schedule=args.show_schedule,
        rawdata_schedule=rawdata_sch,
        y_range_km=y_range,
        calibrators=cal_data,
        tc_stn_cds=tc_stn_cds,
    )


if __name__ == "__main__":
    main()
