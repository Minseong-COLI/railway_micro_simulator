"""TG (Train Graph) data transformation service.

Converts simulation event_log into time-distance points for visualization.
Features ported from utils/plot_tg.py:
  - calibrate: per-train distance calibration using official station distances
  - split-dwell: separate travel time and dwell time at stations
  - schedule lines: rawdata schedule overlay data
  - expanded station labels: LABELED_STATIONS with names
"""

from __future__ import annotations

import csv
import json
import os
import unicodedata
from datetime import datetime, timedelta
from typing import Optional, List, Dict




def _find_subdir(parent: str, name_nfc: str) -> Optional[str]:
    """Find a subdirectory by NFC name, handling NFD filesystems (macOS/Docker)."""
    direct = os.path.join(parent, name_nfc)
    if os.path.exists(direct):
        return direct
    if not os.path.isdir(parent):
        return None
    for entry in os.listdir(parent):
        if unicodedata.normalize("NFC", entry) == name_nfc:
            return os.path.join(parent, entry)
    return None

from app.config import STATIC_DATA_PATH, RAWDATA_DIR, get_schedule_path
from app.services.result_store import SimulationResult


# Labeled stations for TG Y-axis (same as plot_tg.py)
LABELED_STATIONS = [
    ("04", "광명"),
    ("20", "천안아산"),
    ("24", "오송"),
    ("011668", "대전"),
    ("47", "김천구미"),
    ("013271", "동대구"),
    ("74", "경주"),
    ("84", "울산"),
    ("014445", "부산"),
]


# ============================================================
# rawdata loaders (ported from plot_tg.py)
# ============================================================

def _load_stop_tc_map() -> dict[str, str]:
    """rawdata/master_tc_stop.csv → {lncr_nm: station_name}."""
    path = os.path.join(RAWDATA_DIR, "master_tc_stop.csv")
    if not os.path.exists(path):
        return {}
    tc_map = {}
    with open(path, encoding="utf-8") as f:
        reader = csv.reader(f)
        next(reader)
        for row in reader:
            stn_name = row[0]
            tc_name = row[1]
            gl_stn_cd = row[2] if len(row) > 2 else ""
            if tc_name.startswith("E_T_"):
                full_name = tc_name
            elif gl_stn_cd:
                full_name = f"{gl_stn_cd}_{tc_name}"
            else:
                full_name = tc_name
            tc_map[full_name] = stn_name
    return tc_map


def _load_avg_dwell() -> tuple[dict, dict]:
    """Returns (by_train_station, stn_name_to_code)."""
    by_train_station = {}
    stn_name_to_code = {}
    path = os.path.join(RAWDATA_DIR, "avg_dwell_by_train_station.csv")
    if not os.path.exists(path):
        return by_train_station, stn_name_to_code
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            trn_no = row["열차번호"]
            stn_name = row["역명"]
            stn_code = row["역코드"]
            by_train_station[(trn_no, stn_name)] = float(row["평균정차시간(초)"])
            stn_name_to_code[stn_name] = stn_code
    return by_train_station, stn_name_to_code


def _build_schedule_stn_map() -> dict[str, float]:
    """rawdata schedule_table → {stn_cd: distance_from_gwangmyeong_m}."""
    name_to_code = {}
    dwell_path = os.path.join(RAWDATA_DIR, "avg_dwell_by_train_station.csv")
    if os.path.exists(dwell_path):
        with open(dwell_path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                name_to_code[row["역명"]] = row["역코드"]

    name_to_dist_km = {}
    sch_dir = os.path.join(RAWDATA_DIR, "schedule_table")
    if os.path.isdir(sch_dir):
        dates = sorted(d for d in os.listdir(sch_dir) if not d.startswith("."))
        if dates:
            kb_dir = _find_subdir(os.path.join(sch_dir, dates[-1]), "경부선")
            down_dir = _find_subdir(kb_dir, "하행") if kb_dir else None
            if down_dir and os.path.isdir(down_dir):
                csvs = sorted(os.listdir(down_dir))
                if csvs:
                    with open(os.path.join(down_dir, csvs[0]), encoding="utf-8") as f:
                        for row in csv.DictReader(f):
                            stn_name = row["역명"]
                            cum_km = float(row["누적거리"])
                            if stn_name not in name_to_dist_km:
                                name_to_dist_km[stn_name] = cum_km

    gm_dist_km = name_to_dist_km.get("광명", 0)
    stn_dist_map = {}
    for stn_name, stn_cd in name_to_code.items():
        if stn_name in name_to_dist_km:
            stn_dist_map[stn_cd] = (name_to_dist_km[stn_name] - gm_dist_km) * 1000
    return stn_dist_map


def _load_rawdata_schedule_lines(
    stn_y_map: dict[str, float],
    date_str: str = "2025-03-06",
) -> dict[str, list[dict]]:
    """rawdata/schedule_table → {trn_no: [{time, distance_km}, ...]}."""
    name_to_code = {}
    dwell_path = os.path.join(RAWDATA_DIR, "avg_dwell_by_train_station.csv")
    if os.path.exists(dwell_path):
        with open(dwell_path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                name_to_code[row["역명"]] = row["역코드"]

    station_y = {}
    for name, code in name_to_code.items():
        if code in stn_y_map:
            station_y[name] = stn_y_map[code]

    if not station_y:
        return {}

    result = {}
    sch_dir = os.path.join(RAWDATA_DIR, "schedule_table")
    if not os.path.isdir(sch_dir):
        return result
    dates = sorted(d for d in os.listdir(sch_dir) if not d.startswith("."))
    if not dates:
        return result
    base_dir = _find_subdir(os.path.join(sch_dir, dates[-1]), "경부선")
    if not base_dir:
        return result
    base_date = datetime.strptime(date_str, "%Y-%m-%d")

    for direction in ["하행", "상행"]:
        dir_path = _find_subdir(base_dir, direction)
        if not dir_path or not os.path.isdir(dir_path):
            continue
        for csv_file in sorted(os.listdir(dir_path)):
            if not csv_file.endswith(".csv"):
                continue
            trn_no = csv_file.replace(".csv", "").upper()
            with open(os.path.join(dir_path, csv_file), encoding="utf-8") as f:
                rows = list(csv.DictReader(f))

            points = []
            prev_t = None
            day_offset = timedelta()
            for row in rows:
                stn_name = row["역명"]
                if stn_name not in station_y:
                    continue
                y_m = station_y[stn_name]
                for time_str in [row.get("도착", ""), row.get("출발", "")]:
                    if not time_str or not time_str.strip():
                        continue
                    parts = time_str.strip().split(":")
                    if len(parts) < 2:
                        continue
                    try:
                        h, m = int(parts[0]), int(parts[1])
                    except ValueError:
                        continue
                    s = int(parts[2]) if len(parts) > 2 else 0
                    t = base_date + timedelta(hours=h, minutes=m, seconds=s) + day_offset
                    if prev_t and t < prev_t - timedelta(minutes=5):
                        day_offset += timedelta(days=1)
                        t += timedelta(days=1)
                    prev_t = t
                    dist_km = round(y_m / 1000, 4)
                    t_iso = t.isoformat()
                    if points and points[-1]["time"] == t_iso and points[-1].get("distance_km") == dist_km:
                        continue
                    points.append({"time": t_iso, "distance_km": dist_km})

            if len(points) >= 2:
                result[trn_no] = points

    return result


# ============================================================
# Calibration (ported from plot_tg.py)
# ============================================================

def _build_train_calibrator(
    route_track_list: list[str],
    direction: str,
    tcs: dict,
    sch_stn_dist: dict,
    stop_tc_to_stn_cd: dict,
) -> Optional[list[tuple[float, float]]]:
    """Build (tc_cum_dist, official_dist) anchor pairs for one train."""
    cum = 0.0
    tc_cum = {}
    for tc_name in route_track_list:
        tc_cum[tc_name] = cum
        cum += tcs.get(tc_name, {}).get("length", 0.0)

    stn_first_cum = {}
    if stop_tc_to_stn_cd:
        for tc_name in route_track_list:
            stn_cd = stop_tc_to_stn_cd.get(tc_name)
            if stn_cd and stn_cd not in stn_first_cum:
                stn_first_cum[stn_cd] = tc_cum[tc_name]
    for tc_name in route_track_list:
        stn_cd = tcs.get(tc_name, {}).get("stn_cd")
        if stn_cd and stn_cd not in stn_first_cum:
            stn_first_cum[stn_cd] = tc_cum[tc_name]

    anchors = []
    for stn_cd, tc_dist in stn_first_cum.items():
        if stn_cd in sch_stn_dist:
            anchors.append((tc_dist, sch_stn_dist[stn_cd]))

    if len(anchors) < 2:
        return None

    anchors.sort(key=lambda x: x[0])

    # Extrapolate start
    if anchors[0][0] > 0:
        tc0, off0 = anchors[0]
        tc1, off1 = anchors[1]
        slope = (off1 - off0) / (tc1 - tc0) if tc1 != tc0 else 0
        anchors.insert(0, (0.0, off0 - slope * tc0))

    # Extrapolate end
    total_cum = cum
    if anchors[-1][0] < total_cum:
        tc_a, off_a = anchors[-2]
        tc_b, off_b = anchors[-1]
        slope = (off_b - off_a) / (tc_b - tc_a) if tc_b != tc_a else 0
        anchors.append((total_cum, off_b + slope * (total_cum - tc_b)))

    return anchors


def _calibrate_y(tc_cum_dist: float, anchors: list[tuple[float, float]]) -> float:
    """Piecewise linear interpolation."""
    if tc_cum_dist <= anchors[0][0]:
        return anchors[0][1]
    if tc_cum_dist >= anchors[-1][0]:
        return anchors[-1][1]
    for i in range(len(anchors) - 1):
        tc_a, off_a = anchors[i]
        tc_b, off_b = anchors[i + 1]
        if tc_a <= tc_cum_dist <= tc_b:
            if tc_b == tc_a:
                return off_a
            t = (tc_cum_dist - tc_a) / (tc_b - tc_a)
            return off_a + t * (off_b - off_a)
    return anchors[-1][1]


def _build_all_calibrators(
    tcs: dict, sch_stn_dist: dict, stop_tc_to_stn_cd: dict,
    schedule_path: str = "",
) -> dict:
    """Build calibrators for all trains. Returns {trn_no: {anchors, tc_cum}}."""
    path = schedule_path or get_schedule_path("2025-03-06")
    with open(path, encoding="utf-8") as f:
        scheds = json.load(f)

    calibrators = {}
    for s in scheds:
        trn_no = s["trn_no"]
        route = s.get("route_track_list")
        if not route:
            continue
        anchors = _build_train_calibrator(
            route, s["direction"], tcs, sch_stn_dist, stop_tc_to_stn_cd,
        )
        if not anchors:
            continue
        cum = 0.0
        tc_cum = {}
        for tc_name in route:
            tc_cum[tc_name] = cum
            cum += tcs.get(tc_name, {}).get("length", 0.0)
        calibrators[trn_no] = {"anchors": anchors, "tc_cum": tc_cum}

    return calibrators


# ============================================================
# Split-dwell (ported from plot_tg.py)
# ============================================================

def _get_stop_station_names(schedule: dict, stn_name_to_code: dict) -> set:
    code_to_name = {v: k for k, v in stn_name_to_code.items()}
    names = set()
    for stop in schedule.get("stops", []):
        if stop.get("dwell_time", 0) > 0:
            stn_cd = stop["stn_cd"]
            if stn_cd in code_to_name:
                names.add(code_to_name[stn_cd])
    return names


def _build_split_dwell_points(
    trn_no: str,
    evts: list[tuple[datetime, str]],
    stop_tc_map: dict,
    avg_dwell: dict,
    stn_name_to_code: dict,
    schedule: dict,
    calibrators: dict,
) -> list[tuple[datetime, float, str]]:
    """Build points with split-dwell applied. Returns [(datetime, dist_m, lncr_nm), ...]."""
    def _get_y(lncr_nm: str) -> Optional[float]:
        if trn_no in calibrators:
            cal = calibrators[trn_no]
            tc_cum_dist = cal["tc_cum"].get(lncr_nm)
            if tc_cum_dist is not None:
                return _calibrate_y(tc_cum_dist, cal["anchors"])
        return None

    stop_station_names = _get_stop_station_names(schedule, stn_name_to_code)
    points = []
    if not evts:
        return points

    t0, lncr0 = evts[0]
    y0 = _get_y(lncr0)
    if y0 is not None:
        points.append((t0, y0, lncr0))

    split_applied = set()

    for j in range(len(evts) - 1):
        t_cur, lncr_cur = evts[j]
        t_next, lncr_next = evts[j + 1]
        y_next = _get_y(lncr_next)
        if y_next is None:
            continue

        station = stop_tc_map.get(lncr_next)
        if (station
                and station in stop_station_names
                and station not in split_applied):
            avg_dw = avg_dwell.get((trn_no, station))
            if avg_dw and avg_dw > 0:
                split_applied.add(station)
                total_sec = (t_next - t_cur).total_seconds()
                travel_sec = max(total_sec - avg_dw, 0)
                arr_time = t_cur + timedelta(seconds=travel_sec)
                points.append((arr_time, y_next, lncr_next))
                points.append((t_next, y_next, lncr_next))
                continue

        points.append((t_next, y_next, lncr_next))

    return points


def _load_actual_events(trn_no: str, date_str: str) -> list[tuple[datetime, str]]:
    """Fetch raw historical events (time, lncr_nm) from local CSV files.
    
    Path: rawdata/actual_history/{date_str}/{trn_no}.csv
    Format: CRT_DT (ISO or YYYY-MM-DD HH:MM:SS), LNCR_NM
    Returns [(datetime, lncr_nm), ...].
    """
    path = os.path.join(RAWDATA_DIR, "actual_history", date_str, f"{trn_no}.csv")
    if not os.path.exists(path):
        return []
        
    try:
        events = []
        with open(path, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                t_str = row.get("CRT_DT", "")
                lncr = row.get("LNCR_NM", "")
                if not t_str or not lncr:
                    continue
                try:
                    # Support multiple formats
                    if "T" in t_str:
                        t = datetime.fromisoformat(t_str)
                    else:
                        t = datetime.strptime(t_str, "%Y-%m-%d %H:%M:%S")
                    events.append((t, lncr))
                except ValueError:
                    continue
        return events
    except Exception as e:
        print(f"Warning: Failed to parse actual events for {trn_no} at {path}: {e}")
        return []


# ============================================================
# Module-level cache
# ============================================================

_cache: dict = {}
_calibrator_cache: dict = {}  # {date_str: calibrators}


def _get_rawdata_cache(date: str = "") -> dict:
    """Load and cache rawdata resources.

    Calibrators are cached per-date since they depend on the schedule file.
    """
    if not _cache:
        with open(f"{STATIC_DATA_PATH}/track_circuits.json", encoding="utf-8") as f:
            tcs = {tc["lncr_nm"]: tc for tc in json.load(f)}

        sch_stn_dist = _build_schedule_stn_map()
        stop_tc_map = _load_stop_tc_map()
        avg_dwell, stn_name_to_code = _load_avg_dwell()

        stop_tc_to_stn_cd = {}
        if stop_tc_map and stn_name_to_code:
            for lncr, stn_name in stop_tc_map.items():
                stn_cd = stn_name_to_code.get(stn_name)
                if stn_cd:
                    stop_tc_to_stn_cd[lncr] = stn_cd

        stn_y_map = {}
        for stn_cd, dist_m in sch_stn_dist.items():
            if 0 <= dist_m <= 140000:
                stn_y_map[stn_cd] = dist_m

        station_list = []
        for stn_cd, stn_nm in LABELED_STATIONS:
            if stn_cd in stn_y_map:
                station_list.append({
                    "stn_cd": stn_cd,
                    "stn_nm": stn_nm,
                    "distance_km": round(stn_y_map[stn_cd] / 1000, 2),
                })
        station_list.sort(key=lambda x: x["distance_km"])

        _cache.update({
            "tcs": tcs,
            "sch_stn_dist": sch_stn_dist,
            "stop_tc_map": stop_tc_map,
            "avg_dwell": avg_dwell,
            "stn_name_to_code": stn_name_to_code,
            "stop_tc_to_stn_cd": stop_tc_to_stn_cd,
            "stn_y_map": stn_y_map,
            "station_list": station_list,
        })

    # Resolve calibrators for the requested date
    schedule_path = get_schedule_path(date) if date else get_schedule_path("2025-03-06")
    cache_key = schedule_path
    if cache_key not in _calibrator_cache:
        _calibrator_cache[cache_key] = _build_all_calibrators(
            _cache["tcs"], _cache["sch_stn_dist"], _cache["stop_tc_to_stn_cd"],
            schedule_path=schedule_path,
        )

    # Return combined cache with date-specific calibrators
    result = dict(_cache)
    result["calibrators"] = _calibrator_cache[cache_key]
    return result


def get_station_distances() -> list[dict]:
    return _get_rawdata_cache()["station_list"]


def get_track_distances() -> dict[str, float]:
    """Return {lncr_nm: cumulative_distance_m} for all route TCs.

    Uses the first DOWN route from schedule to compute cumulative distances,
    then fills in UP routes. Used by LS data service for track layout.
    """
    cache = _get_rawdata_cache()
    tcs = cache["tcs"]

    with open(get_schedule_path("2025-03-06"), encoding="utf-8") as f:
        scheds = json.load(f)

    track_dist: dict[str, float] = {}

    # DOWN routes first
    for s in scheds:
        if s.get("direction") != "DOWN":
            continue
        route = s.get("route_track_list", [])
        cum = 0.0
        for tc_name in route:
            if tc_name not in track_dist:
                track_dist[tc_name] = cum
            cum += tcs.get(tc_name, {}).get("length", 0.0)

    max_down = max(track_dist.values()) if track_dist else 0

    # UP routes (reverse mapping)
    for s in scheds:
        if s.get("direction") != "UP":
            continue
        route = s.get("route_track_list", [])
        total_len = sum(tcs.get(tc, {}).get("length", 0.0) for tc in route)
        if total_len <= 0:
            continue
        cum = 0.0
        ref = max_down if max_down > 0 else total_len
        for tc_name in route:
            if tc_name not in track_dist:
                track_dist[tc_name] = ref * (1.0 - cum / total_len)
            cum += tcs.get(tc_name, {}).get("length", 0.0)

    return track_dist


def _insert_emergency_stop_segments(
    trn_no: str,
    raw_points: list[tuple],
    incidents_input: list,
) -> list[tuple]:
    """Insert horizontal segments for EMERGENCY_STOP incidents targeting this train.

    For each emergency stop, adds two points at the last known distance:
    one at the stop trigger time and one at the stop end time.
    Points are 3-tuples (datetime, dist_m, lncr_nm).
    """
    stops = []
    for inc in incidents_input:
        if inc.get("type") != "EMERGENCY_STOP":
            continue
        if inc.get("target_train") != trn_no:
            continue
        try:
            trigger = datetime.fromisoformat(inc["trigger_time"])
            end = trigger + timedelta(seconds=inc["duration_seconds"])
            stops.append((trigger, end))
        except Exception:
            continue

    if not stops:
        return raw_points

    result_pts = list(raw_points)
    for trigger, end in stops:
        # Find the last point at or before trigger time
        last_dist = None
        last_lncr = ""
        for pt in raw_points:
            if pt[0] <= trigger:
                last_dist = pt[1]
                last_lncr = pt[2] if len(pt) > 2 else ""
            else:
                break
        if last_dist is None:
            continue
        result_pts.append((trigger, last_dist, last_lncr))
        result_pts.append((end, last_dist, last_lncr))

    result_pts.sort(key=lambda x: x[0])
    return result_pts


def build_tg_data(result: SimulationResult) -> dict:
    sim_date = (result.params or {}).get("date", "")
    if not sim_date and result.event_log:
        for ev in result.event_log:
            if "time" in ev:
                sim_date = ev["time"][:10]
                break
    if not sim_date:
        sim_date = "2025-03-06"
        
    cache = _get_rawdata_cache(date=sim_date)
    print(f"DEBUG: build_tg_data sim_date='{sim_date}'", flush=True)
    calibrators = cache["calibrators"]
    stop_tc_map = cache["stop_tc_map"]
    avg_dwell = cache["avg_dwell"]
    stn_name_to_code = cache["stn_name_to_code"]
    stn_y_map = cache["stn_y_map"]
    stations = cache["station_list"]

    # Train direction + schedule lookup
    train_dirs = {}
    train_schedules = {}
    schedules = result.schedules or []
    for sch in schedules:
        train_dirs[sch["trn_no"]] = sch.get("direction", "DOWN")
        train_schedules[sch["trn_no"]] = sch

    # Group events by train: [(datetime, lncr_nm), ...]
    train_events: dict[str, list[tuple[datetime, str]]] = {}
    for ev in result.event_log:
        trn = ev.get("trn_no", "")
        if not trn:
            continue
        lncr = ev.get("lncr_nm", "")
        # Accept if train has calibrator (even if lncr not in generic map)
        if trn in calibrators:
            cal = calibrators[trn]
            if lncr not in cal["tc_cum"]:
                continue
        else:
            continue  # no calibrator = skip (should not happen for scheduled trains)
        t = datetime.fromisoformat(ev["time"])
        train_events.setdefault(trn, []).append((t, lncr))

    # Build stop records lookup
    stop_lookup: dict[str, list[dict]] = {}
    for sr in result.stop_records:
        trn = sr.get("trn_no", "")
        stop_lookup.setdefault(trn, []).append(sr)

    # Station code → name lookup
    stn_names = {stn_cd: stn_nm for stn_cd, stn_nm in LABELED_STATIONS}

    # Build trains with calibrate + split-dwell
    trains = {}
    all_times = []
    
    # Process ALL scheduled trains (to include Actual TG even if not simulated)
    for sch in schedules:
        trn_no = sch["trn_no"]
        evts = train_events.get(trn_no, [])
        direction = sch.get("direction", "DOWN")
        schedule = sch
        cal = calibrators.get(trn_no)
        
        # We need calibrator to plot anything on the TG
        if not cal:
            continue

        # Apply split-dwell (always)
        raw_points = []
        if evts:
            if stop_tc_map and avg_dwell:
                raw_points = _build_split_dwell_points(
                    trn_no, evts, stop_tc_map, avg_dwell,
                    stn_name_to_code, schedule, calibrators,
                )
            else:
                # Fallback: calibrate only (no split-dwell)
                for t, lncr in evts:
                    tc_cum_dist = cal["tc_cum"].get(lncr)
                    if tc_cum_dist is not None:
                        raw_points.append((t, _calibrate_y(tc_cum_dist, cal["anchors"]), lncr))

        # --- Actual TG (Historical) ---
        actual_points = []
        actual_evts = _load_actual_events(trn_no, sim_date)
        if actual_evts and trn_no == "A0001":
            print(f"DEBUG: trn_no={trn_no} actual_evts count={len(actual_evts)}")
        
        if actual_evts:
            raw_actual = _build_split_dwell_points(
                trn_no, actual_evts, stop_tc_map, avg_dwell,
                stn_name_to_code, schedule, calibrators,
            )
            for pt in raw_actual:
                actual_points.append({
                    "time": pt[0].isoformat(),
                    "distance_km": round(pt[1] / 1000, 2),
                    "lncr_nm": pt[2] if len(pt) > 2 else "",
                })
                all_times.append(pt[0].isoformat())

        # Even if no points, we include the train so the frontend can draw its schedule line
        # if not raw_points and not actual_points:
        #     continue

        # Insert horizontal segments for EMERGENCY_STOP incidents
        raw_points = _insert_emergency_stop_segments(
            trn_no, raw_points, result.incidents_input,
        )

        points = []
        for pt in raw_points:
            t, dist_m = pt[0], pt[1]
            lncr = pt[2] if len(pt) > 2 else ""
            points.append({
                "time": t.isoformat(),
                "distance_km": round(dist_m / 1000, 2),
                "lncr_nm": lncr,
            })
            all_times.append(t.isoformat())

        # Build stops
        stops = []
        for sr in stop_lookup.get(trn_no, []):
            stn_cd = sr.get("stn_cd", "")
            stops.append({
                "stn_nm": stn_names.get(stn_cd, stn_cd),
                "arrival": sr.get("arrival_time", ""),
                "departure": sr.get("departure_time", ""),
            })


        # (Removing duplicate Actual TG processing block)

        trains[trn_no] = {
            "direction": direction,
            "points": points,
            "actual_points": actual_points,
            "stops": stops,
            "physics_points": [],  # Placeholder
        }

    # --- Physics Points (Predicted) ---
    physics_by_train = {}
    paths = getattr(result, "predicted_paths", [])
    print(f"DEBUG: build_tg_data found {len(paths)} predicted path points in result", flush=True)
    
    for pt in paths:
        trn = pt["trn_no"]
        physics_by_train.setdefault(trn, []).append(pt)

    print(f"DEBUG: physics_by_train keys: {list(physics_by_train.keys())}", flush=True)
    for trn_no, pts in physics_by_train.items():
        if trn_no not in trains:
            continue
        cal = calibrators.get(trn_no)
        if not cal:
            continue

        abs_points = []
        current_lncr = None
        cum_in_track = 0.0

        for pt in pts:
            lncr = pt["lncr_nm"]
            if lncr != current_lncr:
                current_lncr = lncr
                cum_in_track = 0.0
            
            cum_in_track = pt["rel_dist"]
            tc_start_dist = cal["tc_cum"].get(current_lncr, 0.0)
            abs_dist_m = tc_start_dist + (cum_in_track if cum_in_track >= 0 else 0)
            
            calibrated_y = _calibrate_y(abs_dist_m, cal["anchors"])
            
            # Ensure time is string
            t_str = pt["time"]
            if isinstance(t_str, datetime):
                t_str = t_str.isoformat()

            abs_points.append({
                "time": t_str,
                "distance_km": round(calibrated_y / 1000, 3), # Increase precision for smooth lines
                "speed": pt["speed"],
                "mode": pt["mode"]
            })
        print(f"DEBUG: Train {trn_no} generated {len(abs_points)} physics_points", flush=True)
        trains[trn_no]["physics_points"] = abs_points

    # Time range
    time_range = {}
    if all_times:
        all_times.sort()
        time_range = {"start": all_times[0], "end": all_times[-1]}

    # Incidents with calibrated distance mapping
    tg_incidents = _build_tg_incidents(result.incidents_input, calibrators, cache["tcs"], cache["sch_stn_dist"])

    # Groups
    groups = {"direction": {"DOWN": [], "UP": []}}
    for trn_no, data in trains.items():
        d = data["direction"]
        if d in groups["direction"]:
            groups["direction"][d].append(trn_no)

    # Schedule lines (rawdata)
    schedule_lines = {}
    if stn_y_map:
        sim_date = all_times[0][:10] if all_times else "2025-03-06"
        print(f"DEBUG: build_tg_data all_times={len(all_times)} sim_date='{sim_date}'", flush=True)
        schedule_lines = _load_rawdata_schedule_lines(stn_y_map, date_str=sim_date)
        print(f"DEBUG: build_tg_data generated {len(schedule_lines)} schedule_lines", flush=True)

    return {
        "trains": trains,
        "stations": stations,
        "time_range": time_range,
        "incidents": tg_incidents,
        "groups": groups,
        "schedule_lines": schedule_lines,
    }


def _build_tg_incidents(
    incidents_input: list, calibrators: dict, tcs: dict,
    sch_stn_dist: dict = None,
) -> list[dict]:
    """Map incidents to calibrated distance coordinates."""
    if sch_stn_dist is None:
        sch_stn_dist = _get_rawdata_cache().get("sch_stn_dist", {})

    tg_incidents = []
    for inc in incidents_input:
        tg_inc = {
            "id": inc["id"],
            "type": inc["type"],
            "trigger_time": inc["trigger_time"],
            "end_time": "",
            "description": inc.get("description", ""),
        }
        try:
            trigger = datetime.fromisoformat(inc["trigger_time"])
            end = trigger + timedelta(seconds=inc["duration_seconds"])
            tg_inc["end_time"] = end.isoformat()
        except Exception:
            pass

        if inc["type"] == "EMERGENCY_STOP":
            tg_inc["target_train"] = inc.get("target_train")
        elif inc["type"] == "TC_FAULT":
            tc = inc.get("target_tc", "")
            tg_inc["target_tc"] = tc
            dist = _get_calibrated_tc_dist(tc, calibrators, tcs, sch_stn_dist)
            if dist is not None:
                tg_inc["target_distance_km"] = round(dist / 1000, 2)
        elif inc["type"] == "SPEED_RESTRICT":
            target_tcs = inc.get("target_tcs", [])
            tg_inc["target_tcs"] = target_tcs
            dists = []
            for t in target_tcs:
                d = _get_calibrated_tc_dist(t, calibrators, tcs, sch_stn_dist)
                if d is not None:
                    dists.append(d / 1000)
            if dists:
                tg_inc["distance_range_km"] = [round(min(dists), 2), round(max(dists), 2)]

        tg_incidents.append(tg_inc)
    return tg_incidents


def _get_calibrated_tc_dist(
    tc_name: str, calibrators: dict, tcs: dict, sch_stn_dist: dict,
) -> Optional[float]:
    """Get calibrated distance for a TC using any available calibrator."""
    for trn_no, cal in calibrators.items():
        tc_cum_dist = cal["tc_cum"].get(tc_name)
        if tc_cum_dist is not None:
            return _calibrate_y(tc_cum_dist, cal["anchors"])
    return None
