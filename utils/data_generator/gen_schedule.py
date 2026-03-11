# -*- coding: utf-8 -*-
"""
열차 스케줄 생성 (train_schedule.json)

rawdata/schedule_table/ CSV 파일들을 파싱하여
시뮬레이터용 스케줄 JSON을 생성.
"""

import csv
import json
from datetime import datetime, timedelta
from pathlib import Path

from config import (
    RAWDATA_DIR, DATA_STATIC_DIR, DATA_SCHEDULE_DIR,
    STATION_NAME_TO_CODE, TARGET_STATION_NAMES,
    SCHEDULE_SKIP_KEYWORDS,
)
from parse_train_routes import parse_train_routes


def load_master_tc_stop():
    """
    정차역별 플랫폼 궤도 로드.

    Returns:
        dict: {역명: [(궤도회로명, 역코드), ...]}
    """
    path = RAWDATA_DIR / "master_tc_stop.csv"
    stops = {}
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            stn_name = row["역명"].strip()
            tc_name = row["궤도회로명"].strip()
            gl_code = row["일반선일경우_역코드"].strip()
            stops.setdefault(stn_name, []).append((tc_name, gl_code))
    return stops


def build_platform_set(master_stops):
    """역명 → 플랫폼 궤도명 set 매핑 (일반선 역코드 프리픽스 포함)"""
    result = {}
    for stn_name, tracks in master_stops.items():
        s = set()
        for tc_name, gl_code in tracks:
            s.add(f"{gl_code}_{tc_name}" if gl_code else tc_name)
        result[stn_name] = s
    return result


# 역코드 → 역명 역매핑 (플랫폼 매칭용)
_CODE_TO_NAME = {v: k for k, v in {
    "광명": "04", "천안아산": "20", "오송": "24", "대전": "011668",
}.items()}


def find_platform_in_route(route_list, first_stn_cd, platform_sets):
    """경로에서 첫 정차역의 플랫폼 궤도 위치를 찾아 (start_lncr, trimmed_route) 반환"""
    stn_name = _CODE_TO_NAME.get(first_stn_cd)
    if not stn_name:
        return None, route_list

    plat_tracks = platform_sets.get(stn_name, set())
    if not plat_tracks:
        return None, route_list

    for i, tc in enumerate(route_list):
        if tc in plat_tracks:
            return tc, route_list[i:]

    return None, route_list


def get_start_lncr(stn_name, master_stops):
    """역명에 해당하는 첫 번째 플랫폼 궤도 반환"""
    tracks = master_stops.get(stn_name, [])
    if not tracks:
        return None

    tc_name, gl_code = tracks[0]
    # 일반선: 역코드 프리픽스 추가
    if gl_code:
        return f"{gl_code}_{tc_name}"
    return tc_name


def should_skip_station(stn_name):
    """중간 지점(분기, 연동기계실 등)이면 True"""
    for kw in SCHEDULE_SKIP_KEYWORDS:
        if kw in stn_name:
            return True
    return False


def parse_time(time_str, base_date):
    """
    시각 문자열을 ISO 8601 datetime으로 변환.

    Args:
        time_str: "HH:MM:SS" 형식
        base_date: "YYYY-MM-DD" 형식

    Returns:
        str: ISO 8601 datetime 또는 None
    """
    if not time_str or time_str.strip() == "" or time_str.strip() == "-":
        return None
    try:
        dt = datetime.strptime(f"{base_date} {time_str.strip()}", "%Y-%m-%d %H:%M:%S")
        return dt.isoformat()
    except ValueError:
        return None


def parse_schedule_csv(csv_path, direction, base_date, master_stops):
    """
    개별 스케줄 CSV를 파싱.

    Returns:
        dict: 스케줄 데이터 또는 None (대상 역 없는 경우)
    """
    trn_no = csv_path.stem.upper()  # a0001 → A0001

    stops = []
    first_target_stn = None
    last_stn_name = None

    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            stn_name = row.get("역명", "").strip()
            arrival_str = row.get("도착", "").strip()
            departure_str = row.get("출발", "").strip()

            if not stn_name:
                continue

            last_stn_name = stn_name

            # 대상 역이 아니면 스킵
            if stn_name not in TARGET_STATION_NAMES:
                continue

            if should_skip_station(stn_name):
                continue

            stn_cd = STATION_NAME_TO_CODE.get(stn_name)
            if not stn_cd:
                continue

            arrival = parse_time(arrival_str, base_date)
            departure = parse_time(departure_str, base_date)

            # 도착/출발 모두 없으면 스킵 (통과역)
            if not arrival and not departure:
                continue

            # dwell_time 계산
            dwell_time = 0
            if arrival and departure:
                arr_dt = datetime.fromisoformat(arrival)
                dep_dt = datetime.fromisoformat(departure)
                dwell_time = (dep_dt - arr_dt).total_seconds()

            if first_target_stn is None:
                first_target_stn = stn_name

            stop = {
                "stn_cd": stn_cd,
                "arrival": arrival,
                "departure": departure,
                "dwell_time": dwell_time,
            }
            stops.append(stop)

    if not stops:
        return None

    # 시발역의 플랫폼 궤도
    start_lncr = get_start_lncr(first_target_stn, master_stops)
    if not start_lncr:
        start_lncr = "UNKNOWN"

    # 종착역 코드
    end_stn_cd = stops[-1]["stn_cd"]

    return {
        "trn_no": trn_no,
        "start_lncr": start_lncr,
        "end_stn_cd": end_stn_cd,
        "direction": direction,
        "stops": stops,
    }


def load_precomputed_routes():
    """사전계산 열차 경로 로드"""
    sh_path = (
        Path(__file__).resolve().parent.parent
        / "railway_network" / "output" / "routes_2025-03-06_gm_dj.sh"
    )
    if not sh_path.exists():
        print(f"[Schedule] 사전계산 경로 파일 없음: {sh_path}")
        return {}
    routes = parse_train_routes(str(sh_path))
    print(f"[Schedule] 사전계산 경로 로드: {len(routes)}대")
    return routes


def generate_schedule(base_date="2026-03-06"):
    """열차 스케줄 생성"""
    print(f"[Schedule] 기준 날짜: {base_date}")
    print("[Schedule] 플랫폼 궤도 정보 로드...")
    master_stops = load_master_tc_stop()
    platform_sets = build_platform_set(master_stops)

    # 사전계산 경로 로드
    precomputed = load_precomputed_routes()

    # rawdata 디렉토리 선택: base_date 이하에서 가장 가까운 날짜
    schedule_table_root = RAWDATA_DIR / "schedule_table"
    available_dirs = sorted(
        d.name for d in schedule_table_root.iterdir()
        if d.is_dir() and d.name.isdigit() and len(d.name) == 8
    )
    target = base_date.replace("-", "")  # "2025-03-10" → "20250310"
    candidates = [d for d in available_dirs if d <= target]
    chosen = candidates[-1] if candidates else available_dirs[0]
    print(f"[Schedule] rawdata 소스: {chosen} (요청: {target})")

    schedule_base = schedule_table_root / chosen / "경부선"
    schedules = []
    route_matched = 0
    skipped_no_route = []

    for dir_name, direction in [("하행", "DOWN"), ("상행", "UP")]:
        dir_path = schedule_base / dir_name
        if not dir_path.exists():
            print(f"  경고: {dir_path} 없음")
            continue

        csv_files = sorted(dir_path.glob("*.csv"))
        print(f"[Schedule] {dir_name}({direction}): {len(csv_files)}개 파일")

        for csv_path in csv_files:
            result = parse_schedule_csv(csv_path, direction, base_date, master_stops)
            if result:
                # 사전계산 경로 적용 (경로 없는 열차는 제외)
                trn_no = result["trn_no"]
                route_list = precomputed.get(trn_no)
                if route_list:
                    # 경로에서 첫 정차역 플랫폼 궤도 위치 찾기
                    first_stn_cd = result["stops"][0]["stn_cd"]
                    plat_lncr, trimmed = find_platform_in_route(
                        route_list, first_stn_cd, platform_sets
                    )
                    result["route_track_list"] = trimmed
                    result["start_lncr"] = plat_lncr or trimmed[0]
                    route_matched += 1
                    schedules.append(result)
                elif not precomputed:
                    # 사전계산 경로 파일 자체가 없으면 전체 포함
                    schedules.append(result)
                else:
                    skipped_no_route.append(trn_no)

    # 저장 — 날짜별 파일 + 레거시 파일
    DATA_SCHEDULE_DIR.mkdir(parents=True, exist_ok=True)
    date_path = DATA_SCHEDULE_DIR / f"{base_date}.json"
    legacy_path = DATA_SCHEDULE_DIR / "train_schedule.json"
    for path in (date_path, legacy_path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(schedules, f, ensure_ascii=False, indent=2)

    down_count = sum(1 for s in schedules if s["direction"] == "DOWN")
    up_count = sum(1 for s in schedules if s["direction"] == "UP")
    print(f"[Schedule] 저장: {date_path} ({len(schedules)}개 열차: 하행 {down_count}, 상행 {up_count})")
    if precomputed:
        print(f"[Schedule] 사전계산 경로 매칭: {route_matched}/{route_matched + len(skipped_no_route)}대")
        if skipped_no_route:
            print(f"[Schedule] 경로 없어 제외: {len(skipped_no_route)}대 ({', '.join(skipped_no_route)})")
    return schedules


if __name__ == "__main__":
    import sys
    base_date = sys.argv[1] if len(sys.argv) > 1 else "2026-03-06"
    generate_schedule(base_date)
