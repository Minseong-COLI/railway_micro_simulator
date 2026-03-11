# -*- coding: utf-8 -*-
"""
고속선 궤도회로 데이터 로더

고속선 궤도회로 정보를 TRACKCIRCUITLINK 테이블에서 로드.

TRACKNAME 형식: E_T_[2자리 역코드][궤도명]
예시:
    E_T_0403A  -> 역코드: 04 (광명), 궤도명: 03A
    E_T_2001T  -> 역코드: 20 (천안아산), 궤도명: 01T
    E_T_0157   -> 역코드: 01 (용산), 궤도명: 57

TRACKCIRCUITLINK 테이블 구조:
    TRACKNAME       - 현재 궤도회로 ID
    LEFTTRACKNAME   - 왼쪽(상행 방향) 연결 궤도회로
    RIGHTTRACKNAME  - 오른쪽(하행 방향) 연결 궤도회로

특수 값:
    'SB' - 종단 마커 (Stop Buffer), 선로 끝을 의미
    'ZZ_*' - 경계 마커, 경로 탐색에서 제외
"""

import re
from db_config import get_connection
from crossover_data import HIGH_SPEED_STATIONS


def extract_station_code(track_id):
    """
    궤도회로 ID에서 역코드(2자리) 추출

    Args:
        track_id: 궤도회로 ID (예: 'E_T_0403A')

    Returns:
        str: 2자리 역코드 (예: '04') 또는 빈 문자열

    Examples:
        'E_T_0403A' -> '04'
        'E_T_2001T' -> '20'
        'TK_TC2905' -> ''  (고속선 형식 아님)
    """
    if track_id and track_id.startswith('E_T_') and len(track_id) >= 6:
        return track_id[4:6]
    return ''


def extract_track_name(track_id):
    """
    궤도회로 ID에서 궤도명(역코드 제외) 추출

    Args:
        track_id: 궤도회로 ID (예: 'E_T_0403A')

    Returns:
        str: 궤도명 (예: '03A')

    Examples:
        'E_T_0403A' -> '03A'
        'E_T_2001T' -> '01T'
    """
    if track_id and track_id.startswith('E_T_') and len(track_id) > 6:
        return track_id[6:]
    return track_id[4:] if track_id and track_id.startswith('E_T_') else track_id


def load_high_speed_data(station_codes_2digit, include_adjacent=True, adjacent_depth=1):
    """
    고속선 역코드(2자리) 기반 궤도회로 로드

    BFS(너비 우선 탐색) 알고리즘을 사용하여 대상 역의 궤도회로와
    인접 역의 궤도회로를 함께 로드합니다.

    알고리즘:
    =========
    1단계: 대상 역 궤도회로 로드
        - TRACKNAME이 'E_T_{역코드}%' 패턴인 모든 레코드 조회
        - 예: station_codes_2digit=['04']일 때 'E_T_04%' 패턴 조회
        - 이 결과가 target_tracks가 됨

    2단계: 인접 궤도회로 BFS 확장 (include_adjacent=True일 때)
        - 현재 로드된 궤도회로의 LEFT/RIGHT 연결을 검사
        - 아직 로드되지 않은 궤도회로를 new_adjacent에 추가
        - 'SB'(종단 마커)는 제외
        - adjacent_depth만큼 반복하여 점점 멀리 있는 궤도회로 포함
        - 이 결과가 adjacent_tracks가 됨

    시각화 예시 (adjacent_depth=1):
    ===============================
    [대상역 04]     [인접역 06]
      E_T_0401 ─── E_T_0615D ← adjacent
      E_T_0403 ─── E_T_0613  ← adjacent
      ...

    adjacent_depth=2일 때:
      - depth=1: 인접역 06의 궤도회로 포함
      - depth=2: 그 다음 역 08의 궤도회로 포함

    Args:
        station_codes_2digit: 고속선 역코드 리스트 (예: ['04', '20'])
        include_adjacent: 인접 궤도회로 포함 여부 (기본값: True)
        adjacent_depth: 인접 궤도회로 검색 깊이 (기본값: 1)
                       1이면 바로 연결된 궤도회로만 포함
                       2이면 한 단계 더 확장

    Returns:
        tuple: (links, target_tracks, adjacent_tracks)
        - links: 궤도회로 연결 정보 리스트
                 [{TRACKNAME, LEFTTRACKNAME, RIGHTTRACKNAME}, ...]
        - target_tracks: 대상 역의 궤도회로 ID set (요청한 역코드에 해당)
        - adjacent_tracks: 인접 궤도회로 ID set (대상 역과 연결되었지만 다른 역코드)
    """
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    # ==========================================================================
    # 1단계: 대상 역의 궤도회로 로드
    # ==========================================================================
    # TRACKNAME이 'E_T_{역코드}%' 패턴인 모든 레코드 조회
    # 예: ['04', '20'] -> "TRACKNAME LIKE 'E_T_04%' OR TRACKNAME LIKE 'E_T_20%'"
    like_clauses = " OR ".join([f"TRACKNAME LIKE 'E_T_{code}%'" for code in station_codes_2digit])
    cursor.execute(f"SELECT TRACKNAME, LEFTTRACKNAME, RIGHTTRACKNAME FROM TRACKCIRCUITLINK WHERE {like_clauses}")
    links = cursor.fetchall()

    # 잘못된 궤도회로 수정 
    # 26.01.27 : TRACKCIRCUITLINK 에서 E_T_3428A 의 좌측 궤도회로가 E_T_3428B 가 아닌 E_T_2428B 로 되어 있음
    for i, l in enumerate(links):
        if l['TRACKNAME'] == 'E_T_3428A':
            links[i]['LEFTTRACKNAME'] = 'E_T_3428B'

    # target_tracks: 요청한 역코드에 해당하는 궤도회로 집합
    target_tracks = set(l['TRACKNAME'] for l in links)

    # all_loaded: 이미 로드된 모든 궤도회로 (중복 로드 방지용)
    all_loaded = set(target_tracks)

    # adjacent_tracks: 인접 궤도회로 집합 (대상 역과 다른 역코드)
    adjacent_tracks = set()

    # ==========================================================================
    # 2단계: 인접 궤도회로 BFS 확장
    # ==========================================================================
    if include_adjacent:
        # current_links: 현재 깊이에서 처리할 궤도회로 연결 정보
        current_links = links

        for depth in range(adjacent_depth):
            # 이번 깊이에서 새로 발견된 인접 궤도회로
            new_adjacent = set()

            # 현재 궤도회로의 좌/우 연결 검사
            for l in current_links:
                left, right = l['LEFTTRACKNAME'], l['RIGHTTRACKNAME']

                # 왼쪽 연결 확인
                # - 'SB'(종단 마커) 제외
                # - 이미 로드된 궤도회로 제외
                if left and left != 'SB' and left not in all_loaded:
                    new_adjacent.add(left)

                # 오른쪽 연결 확인
                if right and right != 'SB' and right not in all_loaded:
                    new_adjacent.add(right)

            # 새로 발견된 인접 궤도회로가 없으면 종료
            if not new_adjacent:
                break

            # 새 인접 궤도회로의 연결 정보 로드
            adjacent_list = "', '".join(new_adjacent)
            cursor.execute(f"""
                SELECT TRACKNAME, LEFTTRACKNAME, RIGHTTRACKNAME
                FROM TRACKCIRCUITLINK
                WHERE TRACKNAME IN ('{adjacent_list}')
            """)
            current_links = cursor.fetchall()

            # 결과에 추가
            links.extend(current_links)
            all_loaded.update(new_adjacent)
            adjacent_tracks.update(new_adjacent)

    conn.close()
    return links, target_tracks, adjacent_tracks


def load_track_lengths():
    """
    EQUIP_KILOMETER 테이블에서 궤도회로 길이 정보 로드

    EQUIP_KILOMETER 테이블 구조:
        DEVNAME     - 장치명 (궤도회로 ID와 동일)
        DESCRIPTION - 킬로미터 정보 (예: "18.582-19.747, 광명터널")

    Returns:
        dict: {궤도회로ID: {start_km, end_km, length_km, length_m, description}}

    Examples:
        {
            'E_T_0401': {
                'start_km': 18.582,
                'end_km': 19.747,
                'length_km': 1.165,
                'length_m': 1165,
                'description': '18.582-19.747, 광명터널'
            }
        }
    """
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT DEVNAME, DESCRIPTION
        FROM EQUIP_KILOMETER
        WHERE DEVNAME LIKE 'E_T_%'
    """)

    lengths = {}
    for row in cursor.fetchall():
        devname = row['DEVNAME']
        description = row['DESCRIPTION']
        parsed = parse_length_from_description(description)
        if parsed is not None:
            lengths[devname] = {
                'start_km': parsed['start_km'],
                'end_km': parsed['end_km'],
                'length_km': parsed['length_km'],
                'length_m': int(parsed['length_km'] * 1000),
                'description': description
            }

    conn.close()
    return lengths


def parse_length_from_description(description):
    """
    DESCRIPTION 필드에서 시작/끝 킬로미터 및 길이 추출

    Args:
        description: EQUIP_KILOMETER.DESCRIPTION 값
                    형식: "시작km-끝km, 설명" (예: "18.582-19.747, 광명터널")

    Returns:
        dict: {start_km, end_km, length_km} 또는 None (파싱 실패 시)

    Parsing Logic:
        정규식 r'(\d+\.\d+)-(\d+\.\d+)'로 "숫자.숫자-숫자.숫자" 패턴 추출
        길이 = |끝km - 시작km| (절대값으로 계산)
    """
    if not description:
        return None
    match = re.match(r'(\d+\.\d+)-(\d+\.\d+)', description)
    if match:
        start_km = float(match.group(1))
        end_km = float(match.group(2))
        length_km = abs(end_km - start_km)
        return {
            'start_km': start_km,
            'end_km': end_km,
            'length_km': length_km
        }
    return None


def get_station_name(station_code_2digit):
    """
    고속선 역코드(2자리)로 역명 조회

    Args:
        station_code_2digit: 2자리 역코드 (예: '04')

    Returns:
        str: 역명 (예: '광명') 또는 역코드 그대로 (매핑 없을 때)

    역코드 예시:
        '00': 서울, '04': 광명, '20': 천안아산, '24': 오송
    """
    return HIGH_SPEED_STATIONS.get(station_code_2digit, station_code_2digit)


def print_high_speed_summary(station_codes_2digit):
    """
    고속선 역의 궤도회로 정보 요약 출력

    Args:
        station_codes_2digit: 고속선 역코드 리스트 (예: ['04', '20'])

    출력 내용:
        - 대상 궤도회로 수 (요청한 역코드에 해당)
        - 인접 궤도회로 수 (대상 역과 연결된 다른 역)
        - 총 연결 레코드 수
        - 길이 정보 보유 현황
        - 총 길이 (km)
    """
    links, target, adjacent = load_high_speed_data(station_codes_2digit)
    track_lengths = load_track_lengths()

    station_names = [get_station_name(c) for c in station_codes_2digit]
    print(f"\n[{', '.join(station_names)}] 궤도회로 정보")
    print("=" * 60)
    print(f"대상 궤도회로: {len(target)}개")
    print(f"인접 궤도회로: {len(adjacent)}개")
    print(f"총 연결 레코드: {len(links)}개")

    # 길이 정보 있는 것 계산
    with_length = sum(1 for t in target if t in track_lengths)
    total_length = sum(track_lengths[t]['length_m'] for t in target if t in track_lengths)

    print(f"길이 정보 있음: {with_length}/{len(target)}개")
    print(f"총 길이: {total_length/1000:.2f}km")


# =============================================================================
# 테스트 코드
# =============================================================================
if __name__ == '__main__':
    print("=" * 60)
    print("고속선 궤도회로 데이터 로더 테스트")
    print("=" * 60)

    # 테스트 1: 단일 역(광명) 데이터 로드
    # 예상 결과: 대상 ~50개, 인접 ~6개 (역 06과 연결)
    print_high_speed_summary(['04'])

    # 테스트 2: 두 역(광명~천안아산) 데이터 로드
    # 중간 역(06, 08, ...)은 포함되지 않음 - 명시적으로 지정해야 함
    print_high_speed_summary(['04', '20'])

    # 테스트 3: 역코드/궤도명 추출 함수 테스트
    print("\n" + "=" * 60)
    print("역코드/궤도명 추출 테스트")
    print("=" * 60)

    test_tracks = ['E_T_0403A', 'E_T_2001T', 'E_T_0157']
    for track in test_tracks:
        stn_code = extract_station_code(track)
        stn_name = get_station_name(stn_code)
        track_name = extract_track_name(track)
        print(f"  {track} -> 역: {stn_name}({stn_code}), 궤도: {track_name}")
