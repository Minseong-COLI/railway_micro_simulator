# -*- coding: utf-8 -*-
"""
궤도회로 정보 생성 (track_circuits.json)

length_map.json + tc_metadata.json + PIT 테이블 + routes 정보를 통합하여
시뮬레이터용 궤도회로 데이터를 생성.
"""

import json

from config import (
    RAWDATA_DIR, DATA_STATIC_DIR,
    HS_STATION_CODES, GL_STATION_CODES,
)


def load_length_map():
    """궤도회로별 길이 로드"""
    path = RAWDATA_DIR / "length_map.json"
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_tc_metadata():
    """궤도회로별 메타데이터 로드"""
    path = RAWDATA_DIR / "tc_metadata.json"
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_pit_table():
    """pit_table.json에서 궤도 목록과 분기점 정보 로드"""
    path = DATA_STATIC_DIR / "pit_table.json"
    with open(path, "r", encoding="utf-8") as f:
        pit_list = json.load(f)

    pit_tracks = set()
    # 분기점 직전 궤도: next_up 또는 next_down이 2개 이상인 궤도
    trigger_tracks = set()
    for entry in pit_list:
        pit_tracks.add(entry["lncr_nm"])
        if len(entry["next_up"]) >= 2 or len(entry["next_down"]) >= 2:
            trigger_tracks.add(entry["lncr_nm"])

    return pit_tracks, trigger_tracks


def load_route_tracks():
    """routes.json에서 진로 구성 궤도 목록 로드"""
    path = DATA_STATIC_DIR / "routes.json"
    try:
        with open(path, "r", encoding="utf-8") as f:
            routes = json.load(f)
    except FileNotFoundError:
        return set()

    route_tracks = set()
    for route in routes:
        for tc in route.get("track_circuits", []):
            route_tracks.add(tc)
    return route_tracks


def extract_stn_cd(lncr_nm):
    """궤도회로 ID에서 역코드 추출"""
    if lncr_nm.startswith("E_T_") and len(lncr_nm) >= 6:
        return lncr_nm[4:6]  # 고속선 2자리 코드
    # 일반선: {6자리역코드}_{궤도명}
    parts = lncr_nm.split("_", 1)
    if len(parts) >= 2 and len(parts[0]) == 6 and parts[0].isdigit():
        return parts[0]
    return None


def is_target_track(lncr_nm):
    """대상 구간(광명~부산)에 속하는 궤도인지 확인"""
    stn_cd = extract_stn_cd(lncr_nm)
    if stn_cd is None:
        return False
    if len(stn_cd) == 2:
        return stn_cd in set(HS_STATION_CODES)
    return stn_cd in set(GL_STATION_CODES)


def generate_track_circuits():
    """궤도회로 정보 생성"""
    print("[TrackCircuits] 원시 데이터 로드...")
    length_map = load_length_map()
    tc_metadata = load_tc_metadata()

    print("[TrackCircuits] PIT/진로 데이터 로드...")
    pit_tracks, trigger_tracks = load_pit_table()
    route_tracks = load_route_tracks()

    # PIT에 있는 궤도를 기준으로 생성 (PIT에 없는 궤도는 시뮬레이션에 불필요)
    track_circuits = []
    missing_length = 0

    for lncr_nm in sorted(pit_tracks):
        # 길이 정보
        length = length_map.get(lncr_nm, 0.0)
        if length == 0.0:
            missing_length += 1

        # 역코드
        stn_cd = extract_stn_cd(lncr_nm)

        # 메타데이터
        meta = tc_metadata.get(lncr_nm, {})

        # 방향 결정 (고속선: 궤도명 끝자리로 추정, 정확하지 않음)
        direction = "UP"  # 기본값

        tc = {
            "lncr_nm": lncr_nm,
            "length": round(length, 2),
            "stn_cd": stn_cd,
            "is_rt_trigger": lncr_nm in trigger_tracks,
            "is_rt_related": lncr_nm in route_tracks,
            "direction": direction,
        }
        track_circuits.append(tc)

    # 저장
    DATA_STATIC_DIR.mkdir(parents=True, exist_ok=True)
    output_path = DATA_STATIC_DIR / "track_circuits.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(track_circuits, f, ensure_ascii=False, indent=2)

    print(f"[TrackCircuits] 저장: {output_path} ({len(track_circuits)}개 궤도)")
    if missing_length > 0:
        print(f"  (길이 정보 없는 궤도: {missing_length}개 → 0.0m)")
    return track_circuits


if __name__ == "__main__":
    generate_track_circuits()
