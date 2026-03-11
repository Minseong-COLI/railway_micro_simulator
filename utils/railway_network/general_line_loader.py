# -*- coding: utf-8 -*-
"""
일반선 궤도회로 데이터 로더

일반선 궤도회로 정보를 고속선과 동일한 형식으로 로드.
- 고속선: TRACKCIRCUITLINK 테이블 (TRACKNAME에 역코드 포함)
- 일반선: tb_capit + tb_catrk + tb_castn 조인 (역코드는 stn_cd 컬럼)
"""

from db_config import get_connection
from crossover_data import GENERAL_LINE_STATIONS


def load_general_line_data_by_station(station_codes_6digit):
    """
    일반선 역코드(6자리) 기반 궤도회로 로드

    Args:
        station_codes_6digit: 일반선 역코드 리스트 (예: ['010000', '011621'])

    Returns:
        tuple: (links, target_tracks, station_info)
        - links: [{TRACKNAME, LEFTTRACKNAME, RIGHTTRACKNAME, STN_CD, STN_NM}, ...]
        - target_tracks: 대상 궤도회로 set
        - station_info: {STN_CD: STN_NM} 매핑
    """
    if not station_codes_6digit:
        return [], set(), {}

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    # WHERE 절 생성
    placeholders = ', '.join(['%s'] * len(station_codes_6digit))

    # 궤도회로명에 역코드 접두사 붙여서 고유하게 만들기
    # 동일한 궤도회로명이 여러 역에 존재할 수 있기 때문
    query = f"""
    SELECT
        cpit.pit_cd,
        cpit.stn_cd as STN_CD,
        stn.stn_nm as STN_NM,
        c_ctrk.trk_nm as RAW_TRACKNAME,
        prev_ctrk.trk_nm as RAW_LEFTTRACKNAME,
        next_ctrk.trk_nm as RAW_RIGHTTRACKNAME,
        prev_pit.stn_cd as LEFT_STN_CD,
        next_pit.stn_cd as RIGHT_STN_CD
    FROM tb_capit cpit
    LEFT JOIN (SELECT trk_cd, stn_cd, trk_nm FROM tb_catrk) c_ctrk
        ON cpit.trk_cd = c_ctrk.trk_cd
    LEFT JOIN (SELECT trk_cd, stn_cd, trk_nm FROM tb_catrk) prev_ctrk
        ON cpit.prev_trk_cd = prev_ctrk.trk_cd
    LEFT JOIN (SELECT trk_cd, stn_cd, trk_nm FROM tb_catrk) next_ctrk
        ON cpit.next_trk_cd = next_ctrk.trk_cd
    LEFT JOIN tb_castn stn
        ON cpit.stn_cd = stn.stn_cd
    LEFT JOIN tb_capit prev_pit
        ON cpit.prev_trk_cd = prev_pit.trk_cd AND prev_pit.stn_cd IN ({placeholders})
    LEFT JOIN tb_capit next_pit
        ON cpit.next_trk_cd = next_pit.trk_cd AND next_pit.stn_cd IN ({placeholders})
    WHERE cpit.stn_cd IN ({placeholders})
    ORDER BY cpit.stn_cd, cpit.pit_cd
    """

    # placeholders가 3번 사용되므로 파라미터도 3배로
    params = station_codes_6digit * 3
    cursor.execute(query, params)
    rows = cursor.fetchall()

    # 결과 정리 - 궤도회로명에 역코드 접두사 붙이기
    links = []
    target_tracks = set()
    station_info = {}

    def make_unique_name(trk_nm, stn_cd):
        """궤도회로명에 역코드 접두사 붙여서 고유하게 만들기"""
        if trk_nm and stn_cd:
            return f"{stn_cd}_{trk_nm}"
        return trk_nm

    for row in rows:
        raw_track = row['RAW_TRACKNAME']
        stn_cd = row['STN_CD']
        if raw_track:
            # 현재 궤도회로: 현재 역코드 사용
            track_name = make_unique_name(raw_track, stn_cd)

            # LEFT: prev_pit의 역코드가 있으면 그것 사용, 없으면 현재 역코드
            left_stn = row['LEFT_STN_CD'] or stn_cd
            left_track = make_unique_name(row['RAW_LEFTTRACKNAME'], left_stn) if row['RAW_LEFTTRACKNAME'] else None

            # RIGHT: next_pit의 역코드가 있으면 그것 사용, 없으면 현재 역코드
            right_stn = row['RIGHT_STN_CD'] or stn_cd
            right_track = make_unique_name(row['RAW_RIGHTTRACKNAME'], right_stn) if row['RAW_RIGHTTRACKNAME'] else None

            links.append({
                'TRACKNAME': track_name,
                'LEFTTRACKNAME': left_track,
                'RIGHTTRACKNAME': right_track,
                'STN_CD': stn_cd,
                'STN_NM': row['STN_NM'],
                'RAW_TRACKNAME': raw_track  # 원래 이름 보존 (표시용)
            })
            target_tracks.add(track_name)

            if stn_cd and row['STN_NM']:
                station_info[stn_cd] = row['STN_NM']

    conn.close()
    return links, target_tracks, station_info


def load_general_line_data_by_track(track_names):
    """
    특정 궤도회로명으로 데이터 로드 (연결점 탐색용)

    Args:
        track_names: 궤도회로명 리스트 (예: ['TK_54T', 'TK_TC2905'])

    Returns:
        tuple: (links, tracks, station_info)
    """
    if not track_names:
        return [], set(), {}

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    placeholders = ', '.join(['%s'] * len(track_names))

    query = f"""
    SELECT
        cpit.pit_cd,
        cpit.stn_cd as STN_CD,
        stn.stn_nm as STN_NM,
        c_ctrk.trk_nm as TRACKNAME,
        prev_ctrk.trk_nm as LEFTTRACKNAME,
        next_ctrk.trk_nm as RIGHTTRACKNAME
    FROM tb_capit cpit
    LEFT JOIN (SELECT trk_cd, stn_cd, trk_nm FROM tb_catrk) c_ctrk
        ON cpit.trk_cd = c_ctrk.trk_cd
    LEFT JOIN (SELECT trk_cd, stn_cd, trk_nm FROM tb_catrk) prev_ctrk
        ON cpit.prev_trk_cd = prev_ctrk.trk_cd
    LEFT JOIN (SELECT trk_cd, stn_cd, trk_nm FROM tb_catrk) next_ctrk
        ON cpit.next_trk_cd = next_ctrk.trk_cd
    LEFT JOIN tb_castn stn
        ON cpit.stn_cd = stn.stn_cd
    WHERE c_ctrk.trk_nm IN ({placeholders})
    ORDER BY cpit.stn_cd, cpit.pit_cd
    """

    cursor.execute(query, track_names)
    rows = cursor.fetchall()

    links = []
    tracks = set()
    station_info = {}

    for row in rows:
        track_name = row['TRACKNAME']
        if track_name:
            links.append({
                'TRACKNAME': track_name,
                'LEFTTRACKNAME': row['LEFTTRACKNAME'],
                'RIGHTTRACKNAME': row['RIGHTTRACKNAME'],
                'STN_CD': row['STN_CD'],
                'STN_NM': row['STN_NM']
            })
            tracks.add(track_name)

            if row['STN_CD'] and row['STN_NM']:
                station_info[row['STN_CD']] = row['STN_NM']

    conn.close()
    return links, tracks, station_info


def get_general_track_station(track_name):
    """
    일반선 궤도회로의 역 정보 조회

    Args:
        track_name: 궤도회로명 (예: 'TK_54T')

    Returns:
        tuple: (STN_CD, STN_NM) 또는 (None, None)
    """
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    query = """
    SELECT DISTINCT
        cpit.stn_cd as STN_CD,
        stn.stn_nm as STN_NM
    FROM tb_capit cpit
    JOIN tb_catrk trk ON cpit.trk_cd = trk.trk_cd
    LEFT JOIN tb_castn stn ON cpit.stn_cd = stn.stn_cd
    WHERE trk.trk_nm = %s
    """

    cursor.execute(query, (track_name,))
    row = cursor.fetchone()
    conn.close()

    if row:
        return row['STN_CD'], row['STN_NM']
    return None, None


def load_all_general_stations():
    """
    모든 일반선 역 목록 로드

    Returns:
        dict: {STN_CD: STN_NM}
    """
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT stn_cd, stn_nm FROM tb_castn ORDER BY stn_cd")
    rows = cursor.fetchall()
    conn.close()

    return {row['stn_cd']: row['stn_nm'] for row in rows}


def print_general_line_summary(station_code_6digit):
    """일반선 역의 궤도회로 정보 요약 출력"""
    links, tracks, station_info = load_general_line_data_by_station([station_code_6digit])

    stn_name = station_info.get(station_code_6digit, station_code_6digit)
    print(f"\n[{stn_name} ({station_code_6digit})] 궤도회로 정보")
    print("=" * 60)
    print(f"총 궤도회로: {len(tracks)}개")
    print(f"총 연결 레코드: {len(links)}개")

    print("\n궤도회로 목록 (처음 20개):")
    for i, link in enumerate(links[:20]):
        left = link['LEFTTRACKNAME'] or '-'
        right = link['RIGHTTRACKNAME'] or '-'
        print(f"  {link['TRACKNAME']:15} | LEFT: {left:15} | RIGHT: {right}")

    if len(links) > 20:
        print(f"  ... 외 {len(links) - 20}개")


if __name__ == '__main__':
    print("=" * 60)
    print("일반선 궤도회로 데이터 로더 테스트")
    print("=" * 60)

    # 테스트 1: 대전조차장 (011621) 데이터 로드
    print_general_line_summary('011621')

    # 테스트 2: 특정 궤도회로 조회
    print("\n" + "=" * 60)
    print("특정 궤도회로 조회 테스트")
    print("=" * 60)

    test_tracks = ['TK_TC2905', 'TK_TC2907', 'TK_54T']
    for track in test_tracks:
        stn_cd, stn_nm = get_general_track_station(track)
        if stn_cd:
            print(f"  {track} -> {stn_nm} ({stn_cd})")
        else:
            print(f"  {track} -> 정보 없음")

    # 테스트 3: 연결점 관련 역들 조회
    print("\n" + "=" * 60)
    print("연결점 관련 역 궤도회로 수")
    print("=" * 60)

    for stn_cd, stn_nm in GENERAL_LINE_STATIONS.items():
        links, tracks, _ = load_general_line_data_by_station([stn_cd])
        print(f"  {stn_nm} ({stn_cd}): {len(tracks)}개 궤도회로")
