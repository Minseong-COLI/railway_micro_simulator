# -*- coding: utf-8 -*-
"""
PIT 테이블 생성 (pit_table.json)

고속선 TRACKCIRCUITLINK.sql + 일반선 tb_capit.sql/tb_catrk.sql +
크로스오버 연결점을 통합하여 궤도회로 간 연결관계를 생성.

방향 규칙:
  - next_up: 상행 방향 (부산→서울) = LEFTTRACKNAME (고속선) / prev_trk_cd (일반선)
  - next_down: 하행 방향 (서울→부산) = RIGHTTRACKNAME (고속선) / next_trk_cd (일반선)
"""

import json
from collections import defaultdict

from config import (
    SQL_HS_DIR, SQL_GL_DIR, DATA_STATIC_DIR,
    HS_STATION_CODES, GL_STATION_CODES, CROSSOVER_LINKS,
)
from parse_sql import parse_insert_statements


def extract_hs_station_code(track_id):
    """E_T_0403A → '04'"""
    if track_id and track_id.startswith("E_T_") and len(track_id) >= 6:
        return track_id[4:6]
    return ""


def load_high_speed_pit():
    """
    고속선 TRACKCIRCUITLINK.sql 파싱 → 방향별 인접 리스트

    Returns:
        dict: {lncr_nm: {"next_up": set, "next_down": set}}
    """
    sql_path = SQL_HS_DIR / "TRACKCIRCUITLINK.sql"
    rows = parse_insert_statements(str(sql_path), "TRACKCIRCUITLINK")

    # 대상 역코드 + 인접 역코드 (1단계 확장) 수집
    target_codes = set(HS_STATION_CODES)
    target_tracks = set()
    adjacent_tracks = set()

    # 1차: 대상 역코드 궤도 수집
    for row in rows:
        track = row.get("TRACKNAME", "")
        code = extract_hs_station_code(track)
        if code in target_codes:
            target_tracks.add(track)

    # 2차: 인접 궤도 수집 (대상 궤도의 이웃)
    for row in rows:
        track = row.get("TRACKNAME", "")
        left = row.get("LEFTTRACKNAME", "")
        right = row.get("RIGHTTRACKNAME", "")

        if track in target_tracks:
            if left and left != "SB" and not left.startswith("E_T_ZZ"):
                adjacent_tracks.add(left)
            if right and right != "SB" and not right.startswith("E_T_ZZ"):
                adjacent_tracks.add(right)

    all_tracks = target_tracks | adjacent_tracks

    # 인접 리스트 구성
    adjacency = defaultdict(lambda: {"next_up": set(), "next_down": set()})

    for row in rows:
        track = row.get("TRACKNAME", "")
        left = row.get("LEFTTRACKNAME", "")
        right = row.get("RIGHTTRACKNAME", "")

        if track not in all_tracks:
            continue

        # LEFT = 상행 방향(서울 방면) = next_up (자기 참조 제외)
        if left and left != "SB" and left != track and not left.startswith("E_T_ZZ") and left in all_tracks:
            adjacency[track]["next_up"].add(left)

        # RIGHT = 하행 방향(부산 방면) = next_down (자기 참조 제외)
        if right and right != "SB" and right != track and not right.startswith("E_T_ZZ") and right in all_tracks:
            adjacency[track]["next_down"].add(right)

    return dict(adjacency)


def load_general_line_pit():
    """
    일반선 tb_capit.sql + tb_catrk.sql 파싱 → 방향별 인접 리스트

    Returns:
        dict: {lncr_nm: {"next_up": set, "next_down": set}}
    """
    # 1. tb_catrk: trk_cd → (stn_cd, trk_nm) 매핑
    trk_path = SQL_GL_DIR / "tb_catrk.sql"
    trk_rows = parse_insert_statements(str(trk_path), "tb_catrk")

    trk_map = {}  # {trk_cd: (stn_cd, trk_nm)}
    target_stn_set = set(GL_STATION_CODES)

    for row in trk_rows:
        trk_cd = row.get("trk_cd")
        stn_cd = str(row.get("stn_cd", "")).strip()
        trk_nm = str(row.get("trk_nm", "")).strip()
        if trk_cd is not None:
            trk_map[trk_cd] = (stn_cd, trk_nm)

    def resolve_track_name(trk_cd):
        """trk_cd를 유니크한 궤도명으로 변환: {stn_cd}_{trk_nm}"""
        if trk_cd is None or trk_cd == -1:
            return None
        info = trk_map.get(trk_cd)
        if not info:
            return None
        stn_cd, trk_nm = info
        return f"{stn_cd}_{trk_nm}"

    # 2. tb_capit: 연결관계 파싱
    pit_path = SQL_GL_DIR / "tb_capit.sql"
    pit_rows = parse_insert_statements(str(pit_path), "tb_capit")

    adjacency = defaultdict(lambda: {"next_up": set(), "next_down": set()})

    for row in pit_rows:
        stn_cd = str(row.get("stn_cd", "")).strip()
        if stn_cd not in target_stn_set:
            continue

        trk_cd = row.get("trk_cd")
        prev_trk_cd = row.get("prev_trk_cd")
        next_trk_cd = row.get("next_trk_cd")

        lncr_nm = resolve_track_name(trk_cd)
        if not lncr_nm:
            continue

        # 일반선은 고속선과 방향 규약이 반대:
        #   prev_trk_cd = 하행 방향 (부산 방면) = next_down
        #   next_trk_cd = 상행 방향 (서울 방면) = next_up
        # (visualize_train_path-v7.py의 LEFT/RIGHT 반전 처리와 동일 근거)
        prev_nm = resolve_track_name(prev_trk_cd)
        if prev_nm and prev_nm != lncr_nm:
            adjacency[lncr_nm]["next_down"].add(prev_nm)

        next_nm = resolve_track_name(next_trk_cd)
        if next_nm and next_nm != lncr_nm:
            adjacency[lncr_nm]["next_up"].add(next_nm)

    return dict(adjacency)


def add_crossover_links(adjacency):
    """크로스오버 연결점을 인접 리스트에 추가"""
    for hs_track, gl_track, gl_stn in CROSSOVER_LINKS:
        # 일반선 궤도명에 역코드 프리픽스
        gl_prefixed = f"{gl_stn}_{gl_track}"

        # 고속선→일반선: 하행 방향 (next_down)으로 연결
        if hs_track not in adjacency:
            adjacency[hs_track] = {"next_up": set(), "next_down": set()}
        adjacency[hs_track]["next_down"].add(gl_prefixed)

        # 일반선→고속선: 상행 방향 (next_up)으로 연결
        if gl_prefixed not in adjacency:
            adjacency[gl_prefixed] = {"next_up": set(), "next_down": set()}
        adjacency[gl_prefixed]["next_up"].add(hs_track)


def generate_pit_table():
    """PIT 테이블 통합 생성"""
    print("[PIT] 고속선 데이터 로드...")
    hs_adj = load_high_speed_pit()
    print(f"  고속선 궤도: {len(hs_adj)}개")

    print("[PIT] 일반선 데이터 로드...")
    gl_adj = load_general_line_pit()
    print(f"  일반선 궤도: {len(gl_adj)}개")

    # 통합
    adjacency = {}
    for lncr_nm, dirs in hs_adj.items():
        adjacency[lncr_nm] = {
            "next_up": set(dirs["next_up"]),
            "next_down": set(dirs["next_down"]),
        }
    for lncr_nm, dirs in gl_adj.items():
        if lncr_nm in adjacency:
            adjacency[lncr_nm]["next_up"] |= dirs["next_up"]
            adjacency[lncr_nm]["next_down"] |= dirs["next_down"]
        else:
            adjacency[lncr_nm] = {
                "next_up": set(dirs["next_up"]),
                "next_down": set(dirs["next_down"]),
            }

    # 크로스오버 추가
    print("[PIT] 크로스오버 연결 추가...")
    add_crossover_links(adjacency)

    # JSON 직렬화 (set → list)
    pit_list = []
    for lncr_nm in sorted(adjacency.keys()):
        dirs = adjacency[lncr_nm]
        pit_list.append({
            "lncr_nm": lncr_nm,
            "next_up": sorted(dirs["next_up"]),
            "next_down": sorted(dirs["next_down"]),
        })

    # 저장
    DATA_STATIC_DIR.mkdir(parents=True, exist_ok=True)
    output_path = DATA_STATIC_DIR / "pit_table.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(pit_list, f, ensure_ascii=False, indent=2)

    print(f"[PIT] 저장: {output_path} ({len(pit_list)}개 궤도)")
    return adjacency


if __name__ == "__main__":
    generate_pit_table()
