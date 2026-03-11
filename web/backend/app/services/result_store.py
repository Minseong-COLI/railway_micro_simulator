"""In-memory simulation result store with full data persistence."""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from app.config import SIMULATOR_ROOT

logger = logging.getLogger(__name__)

PERSIST_PATH = Path(SIMULATOR_ROOT) / "output" / "web_history.json"
DATA_DIR = Path(SIMULATOR_ROOT) / "output" / "web_results"

# Fields to persist in per-simulation data files
_DATA_FIELDS = (
    "event_log", "stop_records", "train_end_records",
    "delay_alarms", "incident_log", "track_distances",
    "schedules", "incidents_input", "predicted_paths",
)


class SimulationResult:
    """Single simulation result container."""

    __slots__ = (
        "id", "status", "params", "created_at", "error",
        "summary", "event_log", "stop_records", "train_end_records",
        "delay_alarms", "incident_log", "track_distances", "schedules",
        "incidents_input", "predicted_paths",
    )

    def __init__(self, sim_id: str, params: dict):
        self.id = sim_id
        self.status = "running"
        self.params = params
        self.created_at = datetime.now().isoformat()
        self.error: Optional[str] = None
        self.summary: Optional[dict] = None
        self.event_log: list[dict] = []
        self.stop_records: list[dict] = []
        self.train_end_records: list[dict] = []
        self.delay_alarms: list[dict] = []
        self.incident_log: list[dict] = []
        self.track_distances: dict[str, float] = {}
        self.schedules: list[dict] = []
        self.incidents_input: list[dict] = []
        self.predicted_paths: list[dict] = []

    def has_data(self) -> bool:
        """True if full simulation data is loaded in memory."""
        return len(self.event_log) > 0


class ResultStore:
    """In-memory store for simulation results with full data persistence."""

    def __init__(self, max_results: int = 20):
        self._results: dict[str, SimulationResult] = {}
        self._order: list[str] = []
        self._max = max_results
        self._load_metadata()

    def create(self, sim_id: str, params: dict) -> SimulationResult:
        result = SimulationResult(sim_id, params)
        self._results[sim_id] = result
        self._order.append(sim_id)
        # evict oldest if over limit
        while len(self._order) > self._max:
            old_id = self._order.pop(0)
            self._results.pop(old_id, None)
            self._delete_data_file(old_id)
        self._save_metadata()
        return result

    def get(self, sim_id: str) -> Optional[SimulationResult]:
        result = self._results.get(sim_id)
        if result and not result.has_data() and result.status == "completed":
            self._load_data_file(result)
        return result

    def delete(self, sim_id: str) -> bool:
        if sim_id in self._results:
            del self._results[sim_id]
            self._order = [i for i in self._order if i != sim_id]
            self._delete_data_file(sim_id)
            self._save_metadata()
            return True
        return False

    def list_all(self) -> list[dict]:
        items = []
        for sid in reversed(self._order):
            r = self._results[sid]
            has_data = r.has_data() or self._data_file_path(sid).exists()
            items.append({
                "id": r.id,
                "status": r.status,
                "params": r.params,
                "created_at": r.created_at,
                "summary": r.summary,
                "error": r.error,
                "has_data": has_data,
            })
        return items

    def save_result_metadata(self) -> None:
        """Public method to save metadata + data (call after simulation completes)."""
        self._save_metadata()

    def save_result_data(self, sim_id: str) -> None:
        """Persist full simulation data to disk."""
        result = self._results.get(sim_id)
        if not result or not result.has_data():
            return
        self._save_data_file(result)

    # --- Data file I/O ---

    def _data_file_path(self, sim_id: str) -> Path:
        return DATA_DIR / f"{sim_id}.json"

    def _save_data_file(self, result: SimulationResult) -> None:
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            data = {}
            for field in _DATA_FIELDS:
                data[field] = getattr(result, field, [])
            path = self._data_file_path(result.id)
            path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            logger.info("Saved result data: %s (%.1f KB)", path.name, path.stat().st_size / 1024)
        except Exception as e:
            logger.warning("Failed to save result data %s: %s", result.id, e)

    def _load_data_file(self, result: SimulationResult) -> bool:
        path = self._data_file_path(result.id)
        if not path.exists():
            return False
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            for field in _DATA_FIELDS:
                if field in data:
                    setattr(result, field, data[field])
            logger.info("Loaded result data from disk: %s", result.id)
            return True
        except Exception as e:
            logger.warning("Failed to load result data %s: %s", result.id, e)
            return False

    def _delete_data_file(self, sim_id: str) -> None:
        path = self._data_file_path(sim_id)
        try:
            path.unlink(missing_ok=True)
        except Exception:
            pass

    # --- Metadata persistence ---

    def _save_metadata(self) -> None:
        """Persist metadata to JSON file."""
        try:
            PERSIST_PATH.parent.mkdir(parents=True, exist_ok=True)
            items = []
            for sid in self._order:
                r = self._results[sid]
                items.append({
                    "id": r.id,
                    "status": r.status,
                    "params": r.params,
                    "created_at": r.created_at,
                    "summary": r.summary,
                    "error": r.error,
                })
            PERSIST_PATH.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as e:
            logger.warning("Failed to save history metadata: %s", e)

    def _load_metadata(self) -> None:
        """Load metadata from JSON file on startup."""
        if not PERSIST_PATH.exists():
            return
        try:
            items = json.loads(PERSIST_PATH.read_text(encoding="utf-8"))
            for item in items:
                sid = item["id"]
                if sid in self._results:
                    continue
                result = SimulationResult(sid, item.get("params", {}))
                result.status = item.get("status", "completed")
                result.created_at = item.get("created_at", "")
                result.summary = item.get("summary")
                result.error = item.get("error")
                self._results[sid] = result
                self._order.append(sid)
            logger.info("Loaded %d historical simulation(s) from %s", len(items), PERSIST_PATH)
        except Exception as e:
            logger.warning("Failed to load history metadata: %s", e)


# singleton
store = ResultStore()
