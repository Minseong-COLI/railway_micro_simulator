"""Simulator wrapper service — imports src/ and runs simulations."""

from __future__ import annotations

import time
import uuid
import json
import traceback
from datetime import datetime
from typing import Optional

from app.config import STATIC_DATA_PATH, SIMULATOR_ROOT, DEVICE, get_schedule_path
from app.services.result_store import store, SimulationResult

# Import simulator modules (sys.path set by config.py)
from src.config import SimulationConfig
from src.core.event_manager import EventManager
from src.runtime.train_manager import TrainManager
from src.runtime.infra_manager import InfraManager
from src.logic.track_circuit_graph import TrackCircuitGraph
from src.history.simulation_history import SimulationHistory
from src.core.initializer import Initializer
from src.core.simulator import Simulator
from src.prediction.random_model import RandomModel
from src.models.incident import Incident

LSTM_WEIGHTS_DIR = str(SIMULATOR_ROOT / "prediction_model" / "v8" / "weights")


def _resolve_device() -> str:
    """Resolve device string from config (auto/cpu/cuda)."""
    if DEVICE == "auto":
        import torch
        return "cuda" if torch.cuda.is_available() else "cpu"
    return DEVICE


def _load_schedules(date: str = "2025-03-06") -> list[dict]:
    """Load raw train schedule JSON for a given date."""
    path = get_schedule_path(date)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _parse_incidents(incident_params: list[dict]) -> list[Incident]:
    """Convert API incident params to Incident dataclass instances."""
    incidents = []
    for p in incident_params:
        incidents.append(Incident(
            id=p["id"],
            type=p["type"],
            trigger_time=datetime.fromisoformat(p["trigger_time"]),
            duration_seconds=p["duration_seconds"],
            description=p.get("description", ""),
            target_train=p.get("target_train"),
            target_tc=p.get("target_tc"),
            target_tcs=p.get("target_tcs", []),
            speed_factor=p.get("speed_factor", 0.5),
        ))
    return incidents


def create_simulator(
    model: str = "random",
    seed: int = 42,
    max_events: Optional[int] = None,
    date: str = "2025-03-06",
    history: Optional[SimulationHistory] = None,
    incidents: Optional[list[dict]] = None,
) -> tuple[Simulator, SimulationHistory]:
    """Create and configure a Simulator instance.

    Returns (simulator, history) tuple. Can be used by both REST and WebSocket.
    """
    config = SimulationConfig(
        static_data_path=STATIC_DATA_PATH,
        schedule_path=get_schedule_path(date),
        max_events=max_events,
    )

    em = EventManager()
    tm = TrainManager()
    im = InfraManager()
    tg = TrackCircuitGraph()
    hist = history or SimulationHistory()

    initializer = Initializer(em, tm, im, tg)
    initializer.initialize(config)

    # 1) Physics Model (Always initialize for profiling)
    from src.prediction.physics_model import PhysicsModel
    physics_model = PhysicsModel(infra_manager=im)

    # 2) Primary Model (AI/Random)
    if model == "lstm":
        from src.prediction.lstm_model import LSTMModel
        device = _resolve_device()
        primary_model = LSTMModel(
            weights_dir=LSTM_WEIGHTS_DIR,
            date_str=date,
            device=device,
        )
    elif model == "physics":
        primary_model = physics_model
    else:
        primary_model = RandomModel(infra_manager=im, seed=seed)

    # 3) Composite Model (Always include physics if not the primary model)
    if model != "physics":
        from src.prediction.composite_model import CompositePredictionModel
        prediction_model = CompositePredictionModel(primary_model, physics_model)
    else:
        prediction_model = primary_model

    # Route decision
    try:
        from src.logic.route_decision import RouteDecision
        from src.logic.route_strategies import AllPermitStrategy
        import os

        strategy = AllPermitStrategy()
        routes_path = os.path.join(STATIC_DATA_PATH, "routes.json")
        if os.path.exists(routes_path):
            strategy.load_routes(routes_path)
        route_decision = RouteDecision(im, tg, strategy)
    except Exception:
        route_decision = None

    sim = Simulator(config, em, tm, im, tg, prediction_model, hist, route_decision)

    # Register incidents
    if incidents:
        parsed = _parse_incidents(incidents)
        sim.register_incidents(parsed)

    return sim, hist


def run_simulation(
    model: str = "random",
    seed: int = 42,
    max_events: Optional[int] = None,
    incidents: Optional[list[dict]] = None,
    date: str = "2025-03-06",
) -> SimulationResult:
    """Run a simulation synchronously and store results.

    Returns:
        SimulationResult with status='completed' or 'failed'.
    """
    sim_id = uuid.uuid4().hex[:12]
    params = {
        "model": model, "seed": seed, "max_events": max_events,
        "date": date, "incident_count": len(incidents) if incidents else 0,
    }
    result = store.create(sim_id, params)

    try:
        sim, hist = create_simulator(
            model=model, seed=seed, max_events=max_events,
            date=date, incidents=incidents,
        )

        if incidents:
            result.incidents_input = incidents

        t0 = time.time()
        sim.run()
        elapsed = round(time.time() - t0, 2)

        # Store results
        result.status = "completed"
        result.summary = hist.summary()
        schedules = _load_schedules(date)
        result.summary["total_trains"] = len(schedules)
        result.summary["elapsed_seconds"] = elapsed
        result.event_log = hist.event_log
        result.stop_records = hist.stop_records
        result.train_end_records = hist.train_end_records
        result.delay_alarms = hist.delay_alarms
        result.incident_log = hist.incident_log
        result.predicted_paths = hist.predicted_paths
        result.schedules = schedules

    except Exception as e:
        result.status = "failed"
        result.error = f"{type(e).__name__}: {e}\n{traceback.format_exc()}"

    store.save_result_metadata()
    if result.status == "completed":
        store.save_result_data(result.id)
    return result


def run_simulation_with_history(
    model: str = "random",
    seed: int = 42,
    max_events: Optional[int] = None,
    incidents: Optional[list[dict]] = None,
    date: str = "2025-03-06",
    history: Optional[SimulationHistory] = None,
) -> SimulationResult:
    """Run simulation with a custom history object (for WebSocket streaming)."""
    sim_id = uuid.uuid4().hex[:12]
    params = {
        "model": model, "seed": seed, "max_events": max_events,
        "date": date, "incident_count": len(incidents) if incidents else 0,
    }
    result = store.create(sim_id, params)

    try:
        sim, hist = create_simulator(
            model=model, seed=seed, max_events=max_events,
            date=date, history=history, incidents=incidents,
        )

        if incidents:
            result.incidents_input = incidents

        t0 = time.time()
        sim.run()
        elapsed = round(time.time() - t0, 2)

        result.status = "completed"
        result.summary = hist.summary()
        schedules = _load_schedules(date)
        result.summary["total_trains"] = len(schedules)
        result.summary["elapsed_seconds"] = elapsed
        result.event_log = hist.event_log
        result.stop_records = hist.stop_records
        result.train_end_records = hist.train_end_records
        result.delay_alarms = hist.delay_alarms
        result.incident_log = hist.incident_log
        result.predicted_paths = hist.predicted_paths
        result.schedules = schedules

    except Exception as e:
        result.status = "failed"
        result.error = f"{type(e).__name__}: {e}\n{traceback.format_exc()}"

    store.save_result_metadata()
    if result.status == "completed":
        store.save_result_data(result.id)
    return result
