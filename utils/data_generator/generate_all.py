#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
시뮬레이터 데이터 전체 생성

의존성 순서에 따라 5개 JSON 데이터를 순차 생성:
  1. pit_table.json       (궤도 연결관계)
  2. routes.json          (진로 정보)
  3. track_circuits.json  (궤도회로 정보)
  4. stations.json        (역 정보)
  5. train_schedule.json  (열차 스케줄)

사용법:
  python utils/data_generator/generate_all.py
  python utils/data_generator/generate_all.py --date 2026-03-06
"""

import sys
import os
import argparse
import time

# 스크립트 디렉토리를 path에 추가
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from gen_pit_table import generate_pit_table
from gen_routes import generate_routes
from gen_track_circuits import generate_track_circuits
from gen_stations import generate_stations
from gen_schedule import generate_schedule


def main():
    parser = argparse.ArgumentParser(description="시뮬레이터 데이터 전체 생성")
    parser.add_argument("--date", default="2026-03-06", help="스케줄 기준 날짜 (YYYY-MM-DD)")
    args = parser.parse_args()

    start = time.time()
    print("=" * 60)
    print("시뮬레이터 데이터 생성 시작")
    print("=" * 60)

    # 1. PIT 테이블
    print("\n--- [1/5] PIT 테이블 ---")
    generate_pit_table()

    # 2. 진로 정보
    print("\n--- [2/5] 진로 정보 ---")
    generate_routes()

    # 3. 궤도회로 정보
    print("\n--- [3/5] 궤도회로 정보 ---")
    generate_track_circuits()

    # 4. 역 정보
    print("\n--- [4/5] 역 정보 ---")
    generate_stations()

    # 5. 열차 스케줄
    print("\n--- [5/5] 열차 스케줄 ---")
    generate_schedule(args.date)

    elapsed = time.time() - start
    print("\n" + "=" * 60)
    print(f"전체 생성 완료 ({elapsed:.1f}초)")
    print("=" * 60)

    # 출력 파일 확인
    from config import DATA_STATIC_DIR, DATA_SCHEDULE_DIR
    print("\n생성된 파일:")
    for p in sorted(DATA_STATIC_DIR.glob("*.json")):
        size_kb = p.stat().st_size / 1024
        print(f"  {p.relative_to(DATA_STATIC_DIR.parent.parent)} ({size_kb:.1f}KB)")
    for p in sorted(DATA_SCHEDULE_DIR.glob("*.json")):
        size_kb = p.stat().st_size / 1024
        print(f"  {p.relative_to(DATA_SCHEDULE_DIR.parent.parent)} ({size_kb:.1f}KB)")


if __name__ == "__main__":
    main()
