# -*- coding: utf-8 -*-
"""
고속선-일반선 연결점(Crossover) 데이터

A0035 열차 운행 이력(TB_LNCR_HSTRY_A0035)에서 추출한 전환점 정보.
추후 다른 열차 이력 분석으로 확장 가능.
"""

from db_config import get_connection

# =============================================================================
# 역코드 매핑
# =============================================================================

# 고속선 역코드 (2자리) -> 역명
HIGH_SPEED_STATIONS = {
    '00': '서울', '01': '용산', '02': '대전', '03': '동대구', '04': '광명',
    '05': '수서', '06': '06', '07': '성남', '08': '08', '09': '구성',
    '11': '동탄', '12': '12', '13': '13', '14': '14', '15': '평택지제',
    '16': '16', '17': '17', '18': '18', '20': '천안아산', '22': '22',
    '24': '오송', '25': '25', '26': '26', '28': '28', '37': '37',
    '39': '39', '41': '공주', '43': '43', '49': '49', '51': '51',
    '47': '김천구미', '74': '경주', '84': '울산',
}

# 일반선 역코드 (6자리) -> 역명 (TB_LNCR_HSTRY_A0035에서 발견된 역들)
GENERAL_LINE_STATIONS = {
    '010000': '서울',
    '011621': '대전조차장',
    '011668': '대전',
    '013239': '대구',
    '013271': '동대구',
    '014445': '부산',
}

# =============================================================================
# 고속선-일반선 연결점 데이터
# =============================================================================

# 연결점 리스트: (고속선 궤도회로, 일반선 궤도회로, 일반선 역코드)
# A0035 열차 이력에서 추출 (2024-07-01 ~ 2024-11-02, 양방향 포함)
#
# 아래 SQL 쿼리로 추출 (notes/crossover_data_guide.md 참조):
# -----------------------------------------------------------------------------
"""
SELECT DISTINCT
    -- 일반선(TK_) 궤도회로의 STN_CD를 선택
    CASE
        WHEN cur_lncr_nm LIKE 'TK_%' THEN cur_stn_cd
        ELSE prev_stn_cd
    END as STN_CD,
    CASE WHEN cur_lncr_nm LIKE 'E_T_%' THEN cur_lncr_nm ELSE prev_lncr_nm END as hs_track,
    CASE WHEN cur_lncr_nm LIKE 'TK_%' THEN cur_lncr_nm ELSE prev_lncr_nm END as gl_track
FROM (
    SELECT
        LAG(STN_CD) OVER (ORDER BY CRT_DT) AS prev_stn_cd,
        STN_CD AS cur_stn_cd,
        LAG(LNCR_NM) OVER (ORDER BY CRT_DT) AS prev_lncr_nm,
        LNCR_NM AS cur_lncr_nm
    FROM TB_LNCR_HSTRY_A0035
    WHERE TRN_NO = 'A0035'
) t
WHERE (cur_lncr_nm LIKE 'TK_%' AND prev_lncr_nm LIKE 'E_T_%')
   OR (cur_lncr_nm LIKE 'E_T_%' AND prev_lncr_nm LIKE 'TK_%')
ORDER BY STN_CD, hs_track;     
"""
# -----------------------------------------------------------------------------
CROSSOVER_LINKS = [
    # 서울/용산 지역 (010000) - 광명 이전이므로 제외
    # ('E_T_0157', 'TK_54T', '010000'),
    # ('E_T_0157', 'TK_10T', '010000'),
    # ('E_T_9675B', 'TK_25T', '010000'),

    # 대전조차장 지역 (011621) - 고속선 역코드 28
    ('E_T_2863A', 'TK_TC2905', '011621'),
    ('E_T_2863B', 'TK_23AT', '011621'),
    ('E_T_2863B', 'TK_TC2905', '011621'),
    ('E_T_2863B', 'TK_TC2907', '011621'),

    ('E_T_2902', 'TK_TC2904', '011621'), # 2025-03-06 모든 열차 통합

    # 대전 지역 (011668) - 고속선 역코드 33, 34
    ('E_T_3357A', 'TK_TC3353T', '011668'),
    ('E_T_3357A', 'TK_TC3401T', '011668'),
    ('E_T_3401', 'TK_TC3401T', '011668'),
    ('E_T_3405', 'TK_TC3401T', '011668'),
    ('E_T_3404B', 'TK_TC3356T', '011668'), # A0030 / 2025-03-06
    ('E_T_3357B', 'TK_TC3401T', '011668'), # 2025-03-06 모든 열차 통합

    # 대구 지역 (013239) - 고속선 역코드 56
    ('E_T_5641', 'TK_K3004T', '013239'),
    ('E_T_5641', 'TK_K3006T', '013239'),

    # 동대구 지역 (013271) - 고속선 역코드 63, 64
    ('E_T_6357A', 'TK_K3024T', '013271'),
    ('E_T_6357A', 'TK_K3026T', '013271'),
    ('E_T_6357B', 'TK_K3026T', '013271'),
    ('E_T_6403A', 'TK_K3026T', '013271'),

    # 부산 지역 (014445) - 고속선 역코드 70, 96
    ('E_T_7011', 'TK_TC9707T', '014445'),
    ('E_T_9675B', 'TK_TC9707T', '014445'),
]


def get_crossover_links():
    """연결점 리스트 반환"""
    return CROSSOVER_LINKS.copy()


def get_crossover_by_high_speed_track(track_name):
    """
    고속선 궤도회로로 연결된 일반선 궤도회로 찾기

    Args:
        track_name: 고속선 궤도회로명 (예: 'E_T_0157')

    Returns:
        list of (일반선 궤도회로, 일반선 역코드) 튜플
    """
    result = []
    for hs_track, gl_track, gl_stn in CROSSOVER_LINKS:
        if hs_track == track_name:
            result.append((gl_track, gl_stn))
    return result


def get_crossover_by_general_track(track_name):
    """
    일반선 궤도회로로 연결된 고속선 궤도회로 찾기

    Args:
        track_name: 일반선 궤도회로명 (예: 'TK_54T')

    Returns:
        list of (고속선 궤도회로, 일반선 역코드) 튜플
    """
    result = []
    for hs_track, gl_track, gl_stn in CROSSOVER_LINKS:
        if gl_track == track_name:
            result.append((hs_track, gl_stn))
    return result


def get_connected_general_stations(high_speed_tracks):
    """
    주어진 고속선 궤도회로 집합에서 연결된 일반선 역 목록 반환

    Args:
        high_speed_tracks: 고속선 궤도회로명 set 또는 list

    Returns:
        set of 일반선 역코드 (6자리)
    """
    stations = set()
    for track in high_speed_tracks:
        for gl_track, gl_stn in get_crossover_by_high_speed_track(track):
            stations.add(gl_stn)
    return stations


def extract_crossover_from_history(train_no='A0035'):
    """
    열차 이력 테이블에서 고속선-일반선 전환점 추출

    Args:
        train_no: 열차번호 (기본값: 'A0035')

    Returns:
        list of (고속선 궤도회로, 일반선 궤도회로, 일반선 역코드) 튜플
    """
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    # 테이블명 동적 생성 (열차번호에 따라)
    table_name = f'TB_LNCR_HSTRY_{train_no}'

    query = f"""
    SELECT DISTINCT
        CASE
            WHEN cur_lncr_nm LIKE 'E_T_%' THEN cur_lncr_nm
            ELSE prev_lncr_nm
        END as high_speed_track,
        CASE
            WHEN cur_lncr_nm LIKE 'TK_%' THEN cur_lncr_nm
            ELSE prev_lncr_nm
        END as general_track,
        STN_CD
    FROM (
        SELECT
            STN_CD,
            LAG(LNCR_NM) OVER (ORDER BY CRT_DT) AS prev_lncr_nm,
            LNCR_NM AS cur_lncr_nm,
            LAG(RLRD_HSTRY_DAT_ID) OVER (ORDER BY CRT_DT) AS prev_type,
            RLRD_HSTRY_DAT_ID AS cur_type
        FROM {table_name}
        WHERE TRN_NO = %s
    ) t
    WHERE (cur_type = 'From RUT' AND prev_type = 'From STP')
       OR (cur_type = 'From STP' AND prev_type = 'From RUT')
    """

    cursor.execute(query, (train_no,))
    rows = cursor.fetchall()

    result = []
    for row in rows:
        hs_track = row['high_speed_track']
        gl_track = row['general_track']
        stn_cd = row['STN_CD']

        # 고속선 궤도가 E_T_로 시작하고, 일반선 궤도가 TK_로 시작하는지 확인
        if hs_track and gl_track and hs_track.startswith('E_T_') and gl_track.startswith('TK_'):
            result.append((hs_track, gl_track, stn_cd))

    conn.close()
    return result


def print_crossover_summary():
    """연결점 정보 요약 출력"""
    print("=" * 60)
    print("고속선-일반선 연결점 (Crossover) 정보")
    print("=" * 60)

    # 역별로 그룹화
    by_station = {}
    for hs_track, gl_track, gl_stn in CROSSOVER_LINKS:
        if gl_stn not in by_station:
            by_station[gl_stn] = []
        by_station[gl_stn].append((hs_track, gl_track))

    for stn_cd, links in sorted(by_station.items()):
        stn_name = GENERAL_LINE_STATIONS.get(stn_cd, stn_cd)
        print(f"\n[{stn_name} ({stn_cd})]")
        for hs_track, gl_track in links:
            print(f"  {hs_track} <-> {gl_track}")

    print(f"\n총 연결점: {len(CROSSOVER_LINKS)}개")
    print(f"관련 역: {len(by_station)}개")


if __name__ == '__main__':
    print_crossover_summary()

    print("\n" + "=" * 60)
    print("DB에서 연결점 추출 테스트 (A0035)")
    print("=" * 60)

    try:
        extracted = extract_crossover_from_history('A0035')
        print(f"\n추출된 연결점: {len(extracted)}개")
        for hs, gl, stn in extracted[:10]:
            stn_name = GENERAL_LINE_STATIONS.get(stn, stn)
            print(f"  {hs} <-> {gl} ({stn_name})")
        if len(extracted) > 10:
            print(f"  ... 외 {len(extracted) - 10}개")
    except Exception as e:
        print(f"DB 연결 실패: {e}")
