"""Simulation results API routes."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from app.services.result_store import store
from app.services.tg_data_service import build_tg_data
from app.services.ls_data_service import build_state_at

router = APIRouter(prefix="/api/simulations/{sim_id}/results", tags=["results"])


def _get_result(sim_id: str):
    result = store.get(sim_id)
    if not result:
        raise HTTPException(404, f"Simulation {sim_id} not found")
    if result.status != "completed":
        raise HTTPException(400, f"Simulation {sim_id} status: {result.status}")
    if not result.has_data():
        raise HTTPException(410, "시뮬레이션 데이터가 만료되었습니다. 재실행이 필요합니다.")
    return result


@router.get("/summary")
def get_summary(sim_id: str):
    """Return simulation summary statistics (available even for expired data)."""
    result = store.get(sim_id)
    if not result:
        raise HTTPException(404, f"Simulation {sim_id} not found")
    if result.status != "completed":
        raise HTTPException(400, f"Simulation {sim_id} status: {result.status}")
    data = dict(result.summary) if result.summary else {}
    data["incidents_input"] = result.incidents_input or []
    return data


@router.get("/event_log")
def get_event_log(
    sim_id: str,
    trains: Optional[str] = Query(None, description="Comma-separated train numbers"),
    limit: int = Query(5000, ge=1, le=100000),
    offset: int = Query(0, ge=0),
):
    """Return event log with optional train filter and pagination."""
    result = _get_result(sim_id)
    events = result.event_log

    if trains:
        train_set = set(trains.split(","))
        events = [e for e in events if e.get("trn_no") in train_set]

    total = len(events)
    events = events[offset:offset + limit]
    return {"total": total, "offset": offset, "limit": limit, "events": events}


@router.get("/stop_records")
def get_stop_records(sim_id: str):
    """Return station stop records."""
    return _get_result(sim_id).stop_records


@router.get("/train_end_records")
def get_train_end_records(sim_id: str):
    """Return train completion records."""
    return _get_result(sim_id).train_end_records


@router.get("/delay_alarms")
def get_delay_alarms(sim_id: str):
    """Return delay alarm records."""
    return _get_result(sim_id).delay_alarms


@router.get("/incident_log")
def get_incident_log(sim_id: str):
    """Return incident log records enriched with target info."""
    result = _get_result(sim_id)
    # Build incident_id → target info lookup from incidents_input
    target_map: dict[str, dict] = {}
    for inc in result.incidents_input:
        inc_id = inc.get("id", "")
        info: dict = {}
        if inc.get("type") == "EMERGENCY_STOP":
            info["target_train"] = inc.get("target_train", "")
        elif inc.get("type") == "TC_FAULT":
            info["target_tc"] = inc.get("target_tc", "")
        elif inc.get("type") == "SPEED_RESTRICT":
            info["target_tcs"] = inc.get("target_tcs", [])
        if inc_id:
            target_map[inc_id] = info

    enriched = []
    for log in result.incident_log:
        entry = {**log}
        inc_id = log.get("incident_id", "")
        if inc_id in target_map:
            entry.update(target_map[inc_id])
        enriched.append(entry)
    return enriched


@router.get("/delay_heatmap")
def get_delay_heatmap(sim_id: str):
    """Return per-train, per-station delay data for heatmap visualization."""
    from datetime import datetime

    result = _get_result(sim_id)

    STATION_ORDER = ["04", "20", "24", "011668"]
    STATION_NAMES = {"04": "광명", "20": "천안아산", "24": "오송", "011668": "대전"}

    # Build planned times from schedules
    planned: dict[tuple[str, str], dict] = {}
    train_meta: dict[str, dict] = {}
    for sched in result.schedules:
        trn = sched["trn_no"]
        direction = sched.get("direction", "DOWN")
        train_meta[trn] = {"direction": direction}
        for stop in sched.get("stops", []):
            stn = stop["stn_cd"]
            planned[(trn, stn)] = {
                "arrival": stop.get("arrival"),
                "departure": stop.get("departure"),
            }

    # Build actual times from stop_records
    actual: dict[tuple[str, str], dict] = {}
    for rec in result.stop_records:
        trn = rec["trn_no"]
        stn = rec["stn_cd"]
        actual[(trn, stn)] = {
            "arrival": rec.get("arrival_time"),
            "departure": rec.get("departure_time"),
        }

    def _parse_dt(s):
        if not s:
            return None
        try:
            return datetime.fromisoformat(s)
        except (ValueError, TypeError):
            return None

    # Compute delays
    trains_down = sorted(
        [t for t, m in train_meta.items() if m["direction"] == "DOWN"]
    )
    trains_up = sorted(
        [t for t, m in train_meta.items() if m["direction"] == "UP"]
    )

    rows = []
    for trn in trains_down + trains_up:
        delays = []
        for stn in STATION_ORDER:
            p = planned.get((trn, stn))
            a = actual.get((trn, stn))
            if p and a:
                p_arr = _parse_dt(p["arrival"])
                a_arr = _parse_dt(a["arrival"])
                if p_arr and a_arr:
                    delay_sec = (a_arr - p_arr).total_seconds()
                    delays.append({
                        "stn_cd": stn,
                        "delay_seconds": round(delay_sec),
                        "planned": p["arrival"],
                        "actual": a["arrival"],
                    })
                else:
                    # No planned arrival (pass-through station)
                    delays.append({"stn_cd": stn, "delay_seconds": None})
            else:
                delays.append({"stn_cd": stn, "delay_seconds": None})
        rows.append({
            "trn_no": trn,
            "direction": train_meta[trn]["direction"],
            "delays": delays,
        })

    return {
        "stations": [{"stn_cd": s, "stn_nm": STATION_NAMES[s]} for s in STATION_ORDER],
        "trains": rows,
    }


@router.get("/train_detail/{trn_no}")
def get_train_detail(sim_id: str, trn_no: str):
    """Return detailed timeline for a specific train."""
    from datetime import datetime

    result = _get_result(sim_id)

    # Find schedule for this train
    schedule = None
    for sched in result.schedules:
        if sched["trn_no"] == trn_no:
            schedule = sched
            break

    if not schedule:
        raise HTTPException(404, f"Train {trn_no} not found in schedules")

    STATION_NAMES = {"04": "광명", "20": "천안아산", "24": "오송", "011668": "대전"}

    def _parse_dt(s):
        if not s:
            return None
        try:
            return datetime.fromisoformat(s)
        except (ValueError, TypeError):
            return None

    # Stop records for this train
    stops = [r for r in result.stop_records if r["trn_no"] == trn_no]
    stop_map = {r["stn_cd"]: r for r in stops}

    # Build station timeline
    station_timeline = []
    for planned_stop in schedule.get("stops", []):
        stn = planned_stop["stn_cd"]
        actual_stop = stop_map.get(stn)
        p_arr = _parse_dt(planned_stop.get("arrival"))
        a_arr = _parse_dt(actual_stop.get("arrival_time")) if actual_stop else None
        p_dep = _parse_dt(planned_stop.get("departure"))
        a_dep = _parse_dt(actual_stop.get("departure_time")) if actual_stop else None

        entry = {
            "stn_cd": stn,
            "stn_nm": STATION_NAMES.get(stn, stn),
            "planned_arrival": planned_stop.get("arrival"),
            "actual_arrival": actual_stop.get("arrival_time") if actual_stop else None,
            "planned_departure": planned_stop.get("departure"),
            "actual_departure": actual_stop.get("departure_time") if actual_stop else None,
            "dwell_time": planned_stop.get("dwell_time", 0),
        }
        if p_arr and a_arr:
            entry["arrival_delay_sec"] = round((a_arr - p_arr).total_seconds())
        if p_dep and a_dep:
            entry["departure_delay_sec"] = round((a_dep - p_dep).total_seconds())
        station_timeline.append(entry)

    # Key events (STAY, incident-related)
    key_events = []
    for ev in result.event_log:
        if ev.get("trn_no") != trn_no:
            continue
        if ev["type"] in ("STAY_START", "STAY_END", "STATION_STOP", "STATION_DEPART", "TRAIN_END"):
            key_events.append(ev)

    # Incident events involving this train
    incidents = []
    for log in result.incident_log:
        inc_id = log.get("incident_id", "")
        # Check if this incident targets this train
        for inc in result.incidents_input:
            if inc.get("id") == inc_id and inc.get("target_train") == trn_no:
                incidents.append({**log, "target_train": trn_no})
                break

    # Train end record
    end_time = None
    for rec in result.train_end_records:
        if rec["trn_no"] == trn_no:
            end_time = rec["end_time"]
            break

    # Summary stats
    total_delay = 0
    delay_count = 0
    for st in station_timeline:
        d = st.get("arrival_delay_sec")
        if d is not None:
            total_delay += d
            delay_count += 1

    stay_count = sum(1 for ev in key_events if ev["type"] == "STAY_START")

    return {
        "trn_no": trn_no,
        "direction": schedule.get("direction", "DOWN"),
        "end_time": end_time,
        "station_timeline": station_timeline,
        "key_events": key_events,
        "incidents": incidents,
        "summary": {
            "total_stops": len(stops),
            "stay_count": stay_count,
            "avg_delay_sec": round(total_delay / delay_count) if delay_count else 0,
            "max_delay_sec": max(
                (st.get("arrival_delay_sec", 0) or 0 for st in station_timeline),
                default=0,
            ),
        },
    }


@router.get("/delay_propagation")
def get_delay_propagation(sim_id: str):
    """Analyze delay propagation from incidents.

    Improvements over naive approach:
    1. Direction filtering — only same-direction trains are candidates
    2. Route filtering — TC_FAULT/SPEED_RESTRICT only affect trains whose
       route_track_list passes through the affected TC(s)
    3. Pre-incident baseline — subtracts pre-existing delay to isolate
       the delay actually caused by the incident
    4. STAY-based evidence — checks event_log for STAY events during
       the incident window as corroborating evidence
    """
    from datetime import datetime, timedelta

    result = _get_result(sim_id)

    if not result.incidents_input:
        return {"incidents": [], "overall": {}}

    STATION_NAMES = {"04": "광명", "20": "천안아산", "24": "오송", "011668": "대전"}

    def _parse_dt(s):
        if not s:
            return None
        try:
            return datetime.fromisoformat(s)
        except (ValueError, TypeError):
            return None

    # --- Build lookup tables ---

    # Per-schedule info: direction, route TCs, stops
    train_info: dict[str, dict] = {}
    for sched in result.schedules:
        trn = sched["trn_no"]
        train_info[trn] = {
            "direction": sched.get("direction", "DOWN"),
            "route_tcs": set(sched.get("route_track_list", [])),
            "stops": sched.get("stops", []),
        }

    # Planned arrival per (train, station)
    planned_map: dict[tuple[str, str], str] = {}
    for trn, info in train_info.items():
        for stop in info["stops"]:
            arr = stop.get("arrival")
            if arr:
                planned_map[(trn, stop["stn_cd"])] = arr

    # Actual arrival per (train, station)
    actual_map: dict[tuple[str, str], str] = {}
    for rec in result.stop_records:
        actual_map[(rec["trn_no"], rec["stn_cd"])] = rec.get("arrival_time", "")

    def delay_sec(trn, stn):
        p = _parse_dt(planned_map.get((trn, stn)))
        a = _parse_dt(actual_map.get((trn, stn)))
        if p and a:
            return round((a - p).total_seconds())
        return None

    # STAY events index: trn_no -> list of STAY_START times
    stay_events: dict[str, list[datetime]] = {}
    for ev in result.event_log:
        if ev.get("type") == "STAY_START":
            trn = ev.get("trn_no", "")
            t = _parse_dt(ev.get("time"))
            if trn and t:
                stay_events.setdefault(trn, []).append(t)

    # --- Helper: determine incident direction(s) ---

    def _incident_directions(inc) -> set[str]:
        """Determine which direction(s) an incident affects."""
        inc_type = inc.get("type", "")
        if inc_type == "EMERGENCY_STOP":
            target = inc.get("target_train", "")
            if target and target in train_info:
                return {train_info[target]["direction"]}
        elif inc_type == "TC_FAULT":
            tc = inc.get("target_tc", "")
            if tc:
                dirs = set()
                for trn, info in train_info.items():
                    if tc in info["route_tcs"]:
                        dirs.add(info["direction"])
                return dirs if dirs else {"DOWN", "UP"}
        elif inc_type == "SPEED_RESTRICT":
            tcs = set(inc.get("target_tcs", []))
            if tcs:
                dirs = set()
                for trn, info in train_info.items():
                    if tcs & info["route_tcs"]:
                        dirs.add(info["direction"])
                return dirs if dirs else {"DOWN", "UP"}
        return {"DOWN", "UP"}  # fallback: both directions

    def _route_passes_tcs(route_tcs: set, target_tcs: set) -> bool:
        """Check if train route passes through any of the target TCs."""
        return bool(route_tcs & target_tcs)

    # --- Analyze each incident ---

    incident_analyses = []
    for inc in result.incidents_input:
        inc_id = inc.get("id", "")
        inc_type = inc.get("type", "")
        trigger_time = _parse_dt(inc.get("trigger_time"))
        duration = inc.get("duration_seconds", 0)
        end_time = trigger_time + timedelta(seconds=duration) if trigger_time else None

        # Determine affected directions and target TCs
        affected_dirs = _incident_directions(inc)
        target_tcs = set()
        if inc_type == "TC_FAULT":
            tc = inc.get("target_tc", "")
            if tc:
                target_tcs = {tc}
        elif inc_type == "SPEED_RESTRICT":
            target_tcs = set(inc.get("target_tcs", []))

        affected = []
        for trn, info in train_info.items():
            # Filter 1: direction
            if info["direction"] not in affected_dirs:
                continue

            # Filter 2: route passes through affected TCs (TC_FAULT, SPEED_RESTRICT)
            if target_tcs and not _route_passes_tcs(info["route_tcs"], target_tcs):
                continue

            # Calculate pre-incident baseline delay
            baseline_delay = 0
            if trigger_time:
                for stop in info["stops"]:
                    p_arr = _parse_dt(stop.get("arrival"))
                    if p_arr and p_arr < trigger_time:
                        d = delay_sec(trn, stop["stn_cd"])
                        if d is not None:
                            baseline_delay = d  # last known delay before incident

            # Find first station with significant NEW delay after incident
            for stop in info["stops"]:
                p_arr = _parse_dt(stop.get("arrival"))
                if not p_arr or not trigger_time or p_arr < trigger_time:
                    continue
                d = delay_sec(trn, stop["stn_cd"])
                if d is not None:
                    new_delay = d - baseline_delay
                    if new_delay > 30:  # >30s new delay attributable to incident
                        # Corroborate: did this train STAY during incident window?
                        had_stay = False
                        for st in stay_events.get(trn, []):
                            if trigger_time <= st <= (end_time or trigger_time):
                                had_stay = True
                                break

                        affected.append({
                            "trn_no": trn,
                            "direction": info["direction"],
                            "stn_cd": stop["stn_cd"],
                            "stn_nm": STATION_NAMES.get(stop["stn_cd"], stop["stn_cd"]),
                            "delay_seconds": d,
                            "new_delay_seconds": new_delay,
                            "baseline_delay": baseline_delay,
                            "had_stay": had_stay,
                        })
                        break  # first delayed station per train

        target_label = ""
        if inc_type == "EMERGENCY_STOP":
            target_label = inc.get("target_train", "")
        elif inc_type == "TC_FAULT":
            target_label = inc.get("target_tc", "")
        elif inc_type == "SPEED_RESTRICT":
            tcs = inc.get("target_tcs", [])
            target_label = ", ".join(tcs[:2]) + (f" 외 {len(tcs)-2}" if len(tcs) > 2 else "")

        new_delays = [a["new_delay_seconds"] for a in affected]
        incident_analyses.append({
            "incident_id": inc_id,
            "type": inc_type,
            "trigger_time": inc.get("trigger_time"),
            "duration_seconds": duration,
            "target": target_label,
            "affected_direction": sorted(affected_dirs),
            "affected_trains": sorted(affected, key=lambda x: -x["new_delay_seconds"]),
            "affected_count": len(affected),
            "stay_confirmed": sum(1 for a in affected if a["had_stay"]),
            "avg_delay_sec": round(sum(new_delays) / len(new_delays)) if new_delays else 0,
            "max_delay_sec": max(new_delays) if new_delays else 0,
        })

    # Overall stats
    all_delays = []
    for trn, info in train_info.items():
        for stop in info["stops"]:
            d = delay_sec(trn, stop["stn_cd"])
            if d is not None:
                all_delays.append(d)

    return {
        "incidents": incident_analyses,
        "overall": {
            "total_trains": len(result.schedules),
            "trains_with_delay": sum(1 for d in all_delays if d > 60),
            "avg_delay_sec": round(sum(all_delays) / len(all_delays)) if all_delays else 0,
            "max_delay_sec": max(all_delays) if all_delays else 0,
        },
    }


@router.get("/tg_data")
def get_tg_data(sim_id: str):
    """Return TG (Train Graph) visualization data."""
    result = _get_result(sim_id)
    return build_tg_data(result)


@router.get("/state_at")
def get_state_at(
    sim_id: str,
    time: str = Query(..., description="ISO 8601 datetime"),
):
    """Return simulation state at a specific time (for LS view)."""
    result = _get_result(sim_id)
    return build_state_at(result, time)
