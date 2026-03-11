# -*- coding: utf-8 -*-
"""
진로 정보 생성 (routes.json)

PIT 테이블에서 분기점(next가 2개 이상)을 찾고,
각 분기점에서 합류점까지의 경로를 탐색하여 진로를 생성.
"""

import json
from collections import deque

from config import DATA_STATIC_DIR


def load_pit_table():
    """pit_table.json 로드"""
    pit_path = DATA_STATIC_DIR / "pit_table.json"
    with open(pit_path, "r", encoding="utf-8") as f:
        pit_list = json.load(f)

    adj = {}
    for entry in pit_list:
        adj[entry["lncr_nm"]] = {
            "next_up": entry["next_up"],
            "next_down": entry["next_down"],
        }
    return adj


def find_divergence_points(adj):
    """분기점 찾기: next_up 또는 next_down이 2개 이상인 궤도"""
    divergences = []
    for lncr_nm, dirs in adj.items():
        if len(dirs["next_up"]) >= 2:
            divergences.append((lncr_nm, "up"))
        if len(dirs["next_down"]) >= 2:
            divergences.append((lncr_nm, "down"))
    return divergences


def find_merge_point(adj, start, direction, branch_track):
    """
    분기점 start에서 branch_track 방향으로 BFS하여 합류점까지 경로 탐색.
    합류점: 다른 분기 경로와 합쳐지는 지점 (여러 궤도에서 진입 가능).

    Returns:
        list: 경로 궤도 리스트 (branch_track부터 합류점까지)
    """
    dir_key = f"next_{direction}"
    path = [branch_track]
    current = branch_track
    visited = {start, branch_track}
    max_depth = 50

    for _ in range(max_depth):
        nexts = adj.get(current, {}).get(dir_key, [])
        if not nexts:
            break
        if len(nexts) == 1:
            nxt = nexts[0]
            if nxt in visited:
                break
            path.append(nxt)
            visited.add(nxt)
            current = nxt
        else:
            # 또 다른 분기점 만남 → 여기서 끊기
            break

    return path


def generate_routes():
    """진로 정보 생성"""
    print("[Routes] PIT 테이블 로드...")
    adj = load_pit_table()

    print("[Routes] 분기점 탐색...")
    divergences = find_divergence_points(adj)
    print(f"  분기점: {len(divergences)}개")

    routes = []
    route_id_counter = 1

    for entry_lncr, direction in divergences:
        dir_key = f"next_{direction}"
        branches = adj[entry_lncr][dir_key]

        for branch_track in branches:
            path = find_merge_point(adj, entry_lncr, direction, branch_track)
            if not path:
                continue

            route = {
                "route_id": f"RT{route_id_counter:04d}",
                "entry_lncr": entry_lncr,
                "exit_lncr": path[-1],
                "direction": direction.upper(),
                "track_circuits": path,
            }
            routes.append(route)
            route_id_counter += 1

    # 저장
    DATA_STATIC_DIR.mkdir(parents=True, exist_ok=True)
    output_path = DATA_STATIC_DIR / "routes.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(routes, f, ensure_ascii=False, indent=2)

    print(f"[Routes] 저장: {output_path} ({len(routes)}개 진로)")
    return routes


if __name__ == "__main__":
    generate_routes()
