# -*- coding: utf-8 -*-
"""
역 정보 생성 (stations.json)

STATION.csv + track_circuits.json에서 역별 궤도회로 목록을 구성.
"""

import csv
import json

from config import RAWDATA_DIR, DATA_STATIC_DIR, HS_STATION_CODES, GL_STATION_CODES


def load_station_csv():
    """STATION.csv 로드"""
    path = RAWDATA_DIR / "STATION.csv"
    stations = []
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            stations.append(row)
    return stations


def load_track_circuits():
    """track_circuits.json에서 역코드별 궤도 목록 구성"""
    path = DATA_STATIC_DIR / "track_circuits.json"
    with open(path, "r", encoding="utf-8") as f:
        tc_list = json.load(f)

    stn_tracks = {}  # {stn_cd: [lncr_nm, ...]}
    for tc in tc_list:
        stn_cd = tc.get("stn_cd")
        if stn_cd:
            stn_tracks.setdefault(stn_cd, []).append(tc["lncr_nm"])

    return stn_tracks


def generate_stations():
    """역 정보 생성"""
    print("[Stations] 데이터 로드...")
    station_csv = load_station_csv()
    stn_tracks = load_track_circuits()

    hs_codes = set(HS_STATION_CODES)
    gl_codes = set(GL_STATION_CODES)

    stations = []
    for row in station_csv:
        korname = row["KORNAME"].strip('"')
        ixlno = row["IXLNO"].strip('"')
        tids = row["TIDSSTATIONID"].strip('"')

        # 역코드 결정: IXLNO가 있으면 고속선 2자리, 없으면 TIDSSTATIONID 6자리
        if ixlno and ixlno != "-":
            stn_cd = ixlno
            if stn_cd not in hs_codes:
                continue
        else:
            stn_cd = tids
            if stn_cd not in gl_codes:
                continue

        # 해당 역의 궤도회로 목록
        track_list = stn_tracks.get(stn_cd, [])

        station = {
            "stn_cd": stn_cd,
            "stn_nm": korname,
            "track_circuits": sorted(track_list),
        }
        stations.append(station)

    # 저장
    DATA_STATIC_DIR.mkdir(parents=True, exist_ok=True)
    output_path = DATA_STATIC_DIR / "stations.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(stations, f, ensure_ascii=False, indent=2)

    print(f"[Stations] 저장: {output_path} ({len(stations)}개 역)")
    for s in stations:
        print(f"  {s['stn_nm']}({s['stn_cd']}): 궤도 {len(s['track_circuits'])}개")
    return stations


if __name__ == "__main__":
    generate_stations()
