"""WebSocket streaming endpoint for real-time simulation."""

from __future__ import annotations

import asyncio
import queue
import threading
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.services.streaming_history import StreamingHistory
from app.services.simulator_service import run_simulation_with_history
from app.services.tg_data_service import _get_rawdata_cache, _calibrate_y

router = APIRouter()

BATCH_SIZE = 200  # send TG points every N events


def _calibrate_batch(
    events: list[dict], calibrators: dict, train_dirs: dict,
) -> dict[str, list[dict]]:
    """Convert raw LNCR_PASS events to calibrated TG points grouped by train."""
    tg_points: dict[str, list[dict]] = {}
    for ev in events:
        trn = ev["trn_no"]
        lncr = ev["lncr_nm"]
        cal = calibrators.get(trn)
        if not cal:
            continue
        tc_cum = cal["tc_cum"].get(lncr)
        if tc_cum is None:
            continue
        dist_m = _calibrate_y(tc_cum, cal["anchors"])
        tg_points.setdefault(trn, []).append({
            "time": ev["time"],
            "distance_km": round(dist_m / 1000, 2),
        })
    return tg_points


@router.websocket("/ws/simulate")
async def ws_simulate(websocket: WebSocket):
    await websocket.accept()

    # Receive simulation params
    try:
        raw = await websocket.receive_text()
        params = json.loads(raw)
    except WebSocketDisconnect:
        return
    except (json.JSONDecodeError, Exception) as e:
        print(f"[WS] Failed to parse params: {e}")
        return

    model = params.get("model", "random")
    seed = params.get("seed", 42)
    date = params.get("date", "2025-03-06")
    max_events = params.get("max_events")
    incidents = params.get("incidents")

    # Pre-load calibrators for real-time TG (date-specific)
    cache = _get_rawdata_cache(date=date)
    calibrators = cache["calibrators"]
    stations = cache["station_list"]

    # Load train directions + compute time range for progress
    train_dirs = {}
    time_range = {"start": "", "end": ""}
    try:
        from app.config import get_schedule_path
        with open(get_schedule_path(date), encoding="utf-8") as f:
            schedules = json.load(f)
        all_times = []
        for s in schedules:
            train_dirs[s["trn_no"]] = s.get("direction", "DOWN")
            for stop in s.get("stops", []):
                for k in ("arrival", "departure"):
                    t = stop.get(k)
                    if t:
                        all_times.append(t)
        if all_times:
            time_range["start"] = min(all_times)
            time_range["end"] = max(all_times)
    except Exception:
        pass

    # Send initial metadata (stations for TG rendering)
    await websocket.send_json({
        "type": "init",
        "stations": stations,
        "train_dirs": train_dirs,
        "time_range": time_range,
    })

    # Create streaming history with queue
    event_queue: queue.Queue = queue.Queue(maxsize=50000)
    hist = StreamingHistory(event_queue)

    # Run simulation in background thread
    result_holder = [None]
    done = threading.Event()

    def _run():
        result_holder[0] = run_simulation_with_history(
            model=model, seed=seed, max_events=max_events,
            incidents=incidents, date=date, history=hist,
        )
        done.set()

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()

    # Stream progress + TG points
    batch: list[dict] = []
    total_sent = 0

    try:
        while not done.is_set():
            # Drain queue
            drained = 0
            while drained < BATCH_SIZE * 2:
                try:
                    ev = event_queue.get_nowait()
                    batch.append(ev)
                    drained += 1
                except queue.Empty:
                    break

            if len(batch) >= BATCH_SIZE:
                tg_points = _calibrate_batch(batch, calibrators, train_dirs)
                total_sent += len(batch)
                await websocket.send_json({
                    "type": "progress",
                    "processed": total_sent,
                    "sim_time": batch[-1].get("time", ""),
                    "tg_points": tg_points,
                })
                batch = []

            await asyncio.sleep(0.05)

        # Drain remaining events
        while True:
            try:
                ev = event_queue.get_nowait()
                batch.append(ev)
            except queue.Empty:
                break

        if batch:
            tg_points = _calibrate_batch(batch, calibrators, train_dirs)
            total_sent += len(batch)
            await websocket.send_json({
                "type": "progress",
                "processed": total_sent,
                "sim_time": batch[-1].get("time", ""),
                "tg_points": tg_points,
            })

        # Send completion
        result = result_holder[0]
        if result and result.status == "completed":
            await websocket.send_json({
                "type": "completed",
                "sim_id": result.id,
                "summary": result.summary,
            })
        elif result and result.error:
            await websocket.send_json({
                "type": "error",
                "message": result.error[:500],
            })
        else:
            await websocket.send_json({
                "type": "error",
                "message": "Unknown error",
            })

        await websocket.close()

    except WebSocketDisconnect:
        pass
    finally:
        # Wait for thread to finish (don't leave orphan)
        done.wait(timeout=5)
