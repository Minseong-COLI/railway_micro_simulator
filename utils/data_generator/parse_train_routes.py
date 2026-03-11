# -*- coding: utf-8 -*-
"""
사전계산 열차 경로 파서

Redis ZADD 형식의 .sh 파일에서 열차별 궤도회로 순서 리스트를 추출.

입력 형식 (.sh):
  redis-cli -n 2 ZADD route:A0001:2025-03-06 0 "E_T_0403A" 1 "E_T_0403B" ...

출력:
  dict: {trn_no: [track_circuit_name, ...]}
"""

import re
from pathlib import Path


def parse_train_routes(sh_path):
    """
    .sh 파일에서 열차별 궤도회로 경로를 파싱.

    Args:
        sh_path: .sh 파일 경로

    Returns:
        dict: {trn_no: [궤도회로명 순서 리스트]}
    """
    routes = {}  # {trn_no: {index: track_name}}

    with open(sh_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or line.startswith("set "):
                continue

            # redis-cli -n 2 ZADD route:{trn_no}:{date} idx "track" ...
            m = re.match(r'redis-cli\s+-n\s+\d+\s+ZADD\s+route:(\w+):', line)
            if not m:
                continue

            trn_no = m.group(1)
            if trn_no not in routes:
                routes[trn_no] = {}

            # 인덱스와 궤도명 쌍 추출: 0 "E_T_0403A" 1 "E_T_0403B" ...
            pairs = re.findall(r'(\d+)\s+"([^"]+)"', line)
            for idx_str, track_name in pairs:
                routes[trn_no][int(idx_str)] = track_name

    # 인덱스 순서로 정렬하여 리스트로 변환
    result = {}
    for trn_no, idx_map in sorted(routes.items()):
        sorted_tracks = [track for _, track in sorted(idx_map.items())]
        result[trn_no] = sorted_tracks

    return result


if __name__ == "__main__":
    import json

    sh_file = Path(__file__).resolve().parent.parent / "railway_network" / "output" / "routes_2025-03-06_gm_dj.sh"
    routes = parse_train_routes(sh_file)
    print(f"열차 수: {len(routes)}")
    for trn_no, tracks in sorted(routes.items()):
        print(f"  {trn_no}: {len(tracks)}개 궤도 ({tracks[0]} → {tracks[-1]})")
