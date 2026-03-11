"""Static data API routes."""

from __future__ import annotations

import json

from fastapi import APIRouter, Query

from app.config import STATIC_DATA_PATH, get_schedule_path, list_schedule_dates
from app.services.ls_data_service import build_track_layout

router = APIRouter(prefix="/api/static", tags=["static"])


@router.get("/stations")
def get_stations():
    """Return station list."""
    with open(f"{STATIC_DATA_PATH}/stations.json", encoding="utf-8") as f:
        return json.load(f)


@router.get("/track_circuits")
def get_track_circuits():
    """Return track circuit list."""
    with open(f"{STATIC_DATA_PATH}/track_circuits.json", encoding="utf-8") as f:
        return json.load(f)


@router.get("/track_layout")
def get_track_layout():
    """Return main line track layout for LS view."""
    return build_track_layout()


@router.get("/schedule_dates")
def get_schedule_dates():
    """Return list of available schedule dates."""
    return {"dates": list_schedule_dates()}


@router.get("/schedules")
def get_schedules(date: str = Query(default=None)):
    """Return train schedule list for a given date."""
    path = get_schedule_path(date) if date else get_schedule_path("2025-03-06")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


@router.get("/station_layout/{stn_cd}")
def get_station_layout(stn_cd: str):
    """Return station internal track layout (Level 2 LS view).

    Extracts tracks belonging to the station from PIT table
    and returns node-edge graph structure.
    """
    with open(f"{STATIC_DATA_PATH}/stations.json", encoding="utf-8") as f:
        stations = json.load(f)

    stn = None
    for s in stations:
        if s["stn_cd"] == stn_cd:
            stn = s
            break
    if not stn:
        return {"error": f"Station {stn_cd} not found"}

    stn_tcs = set(stn.get("track_circuits", []))

    with open(f"{STATIC_DATA_PATH}/track_circuits.json", encoding="utf-8") as f:
        all_tcs = json.load(f)
    tc_info = {tc["lncr_nm"]: tc for tc in all_tcs}

    with open(f"{STATIC_DATA_PATH}/pit_table.json", encoding="utf-8") as f:
        pit = json.load(f)

    # Build nodes and edges for station tracks
    nodes = []
    edges = []
    entry_tracks = []
    exit_tracks = []

    pit_map = {p["lncr_nm"]: p for p in pit}

    for lncr_nm in sorted(stn_tcs):
        tc = tc_info.get(lncr_nm, {})
        nodes.append({
            "lncr_nm": lncr_nm,
            "length_m": tc.get("length", 0.0),
        })

        pit_entry = pit_map.get(lncr_nm, {})
        for next_tc in pit_entry.get("next_up", []):
            if next_tc in stn_tcs:
                edges.append({"from": lncr_nm, "to": next_tc})
            else:
                exit_tracks.append(lncr_nm)
        for prev_tc in pit_entry.get("next_down", []):
            if prev_tc not in stn_tcs:
                if lncr_nm not in entry_tracks:
                    entry_tracks.append(lncr_nm)

    return {
        "stn_cd": stn["stn_cd"],
        "stn_nm": stn["stn_nm"],
        "nodes": nodes,
        "edges": edges,
        "entry_tracks": list(set(entry_tracks)),
        "exit_tracks": list(set(exit_tracks)),
    }
