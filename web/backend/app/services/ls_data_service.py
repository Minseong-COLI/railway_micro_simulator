"""LS (Line Schematic) data service.

Provides:
- Main line track layout (DOWN/UP) with cumulative distances
- State reconstruction at a given time (train positions, TC states)
"""

from __future__ import annotations

import csv
import json
from datetime import datetime, timedelta
from typing import Optional

from app.config import STATIC_DATA_PATH, RAWDATA_DIR, get_schedule_path
from app.services.tg_data_service import get_track_distances, get_station_distances
from app.services.result_store import SimulationResult


def build_track_layout() -> dict:
    """Build main line track layout for LS view.

    Returns dict matching TrackLayoutResponse schema.
    """
    track_dist = get_track_distances()
    stations = get_station_distances()

    with open(f"{STATIC_DATA_PATH}/track_circuits.json", encoding="utf-8") as f:
        tcs = json.load(f)
    tc_info = {tc["lncr_nm"]: tc for tc in tcs}

    with open(get_schedule_path("2025-03-06"), encoding="utf-8") as f:
        schedules = json.load(f)

    main_tracks = {"DOWN": [], "UP": []}

    # Collect unique main line TCs from routes
    seen = {"DOWN": set(), "UP": set()}
    for sch in schedules:
        direction = sch.get("direction", "DOWN")
        route = sch.get("route_track_list", [])
        for lncr_nm in route:
            if lncr_nm in seen[direction]:
                continue
            seen[direction].add(lncr_nm)
            dist_m = track_dist.get(lncr_nm)
            if dist_m is None:
                continue
            tc = tc_info.get(lncr_nm, {})
            main_tracks[direction].append({
                "lncr_nm": lncr_nm,
                "distance_km": round(dist_m / 1000, 3),
                "length_m": tc.get("length", 0.0),
                "stn_cd": tc.get("stn_cd"),
            })

    for d in main_tracks:
        main_tracks[d].sort(key=lambda x: x["distance_km"])

    total_km = max(
        (t["distance_km"] for tracks in main_tracks.values() for t in tracks),
        default=0,
    )

    # Load stop TCs from master_tc_stop.csv
    stop_tcs: dict[str, dict[str, list[str]]] = {}
    down_names = {tc["lncr_nm"] for tc in main_tracks["DOWN"]}
    up_names = {tc["lncr_nm"] for tc in main_tracks["UP"]}
    try:
        with open(f"{RAWDATA_DIR}/master_tc_stop.csv", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                stn_nm = row["역명"]
                tc_nm = row["궤도회로명"]
                if stn_nm not in stop_tcs:
                    stop_tcs[stn_nm] = {"DOWN": [], "UP": []}
                if tc_nm in down_names:
                    stop_tcs[stn_nm]["DOWN"].append(tc_nm)
                if tc_nm in up_names:
                    stop_tcs[stn_nm]["UP"].append(tc_nm)
    except FileNotFoundError:
        pass

    return {
        "stations": stations,
        "main_tracks": main_tracks,
        "stop_tcs": stop_tcs,
        "total_distance_km": round(total_km, 2),
        "track_count": len(tc_info),
        "directions": ["DOWN", "UP"],
    }


def build_state_at(result: SimulationResult, time_str: str) -> dict:
    """Reconstruct simulation state at a specific time.

    Scans event_log to find last known position of each train
    before the given time.
    """
    target_time = time_str
    track_dist = get_track_distances()

    # Find last event for each train before target_time
    train_last: dict[str, dict] = {}
    for ev in result.event_log:
        if ev["time"] <= target_time:
            trn = ev.get("trn_no", "")
            if trn:
                train_last[trn] = ev
        else:
            break  # event_log is time-ordered

    # Build train direction lookup
    train_dirs = {}
    for sch in (result.schedules or []):
        train_dirs[sch["trn_no"]] = sch.get("direction", "DOWN")

    # Check which trains have ended
    ended_trains = set()
    for ter in result.train_end_records:
        end_time = ter.get("end_time", "")
        if end_time <= target_time:
            ended_trains.add(ter.get("trn_no", ""))

    # Build dwelling lookup: trains currently stopped at a station
    dwelling_trains: dict[str, str] = {}  # trn_no -> stn_cd
    for rec in result.stop_records:
        arr = rec.get("arrival_time", "")
        dep = rec.get("departure_time") or ""
        if arr <= target_time and (not dep or dep > target_time):
            dwelling_trains[rec["trn_no"]] = rec["stn_cd"]

    # Build STAY lookup: trains waiting (blocked by another train)
    staying_trains: set[str] = set()
    for ev in result.event_log:
        if ev["time"] > target_time:
            break
        trn = ev.get("trn_no", "")
        if ev.get("type") == "STAY_START":
            staying_trains.add(trn)
        elif ev.get("type") == "STAY_END":
            staying_trains.discard(trn)

    # Build train states
    trains = []
    occupied_tcs: dict[str, str] = {}
    for trn_no, ev in train_last.items():
        lncr_nm = ev.get("lncr_nm", "")
        dist_m = track_dist.get(lncr_nm, 0.0)

        if trn_no in ended_trains:
            state = "COMPLETED"
        elif trn_no in dwelling_trains:
            state = "STOPPED"
        elif trn_no in staying_trains:
            state = "STAY"
        else:
            state = "RUNNING"

        train_entry = {
            "trn_no": trn_no,
            "state": state,
            "lncr_nm": lncr_nm,
            "direction": train_dirs.get(trn_no, "DOWN"),
            "distance_km": round(dist_m / 1000, 2),
        }
        if state == "STOPPED":
            train_entry["stop_stn"] = dwelling_trains[trn_no]

        trains.append(train_entry)

        if state != "COMPLETED":
            occupied_tcs[lncr_nm] = trn_no

    # Active incidents at target_time
    faulted_tcs = []
    speed_restricted_tcs = []
    active_incidents = []
    for inc in result.incidents_input:
        try:
            trigger = datetime.fromisoformat(inc["trigger_time"])
            end = trigger + timedelta(seconds=inc["duration_seconds"])
            target_dt = datetime.fromisoformat(target_time)
            if trigger <= target_dt <= end:
                active_incidents.append(inc)
                if inc["type"] == "TC_FAULT":
                    tc = inc.get("target_tc", "")
                    if tc:
                        faulted_tcs.append(tc)
                elif inc["type"] == "SPEED_RESTRICT":
                    speed_restricted_tcs.extend(inc.get("target_tcs", []))
        except Exception:
            pass

    # Stats
    running = sum(1 for t in trains if t["state"] == "RUNNING")
    stopped = sum(1 for t in trains if t["state"] == "STOPPED")
    stay = sum(1 for t in trains if t["state"] == "STAY")
    completed = sum(1 for t in trains if t["state"] == "COMPLETED")
    total = len(result.schedules or [])
    waiting = total - len(train_last)

    return {
        "time": target_time,
        "trains": trains,
        "occupied_tcs": occupied_tcs,
        "faulted_tcs": faulted_tcs,
        "speed_restricted_tcs": speed_restricted_tcs,
        "active_incidents": active_incidents,
        "stats": {
            "total_trains": total,
            "running": running,
            "stopped": stopped,
            "stay": stay,
            "completed": completed,
            "waiting": waiting,
        },
    }
