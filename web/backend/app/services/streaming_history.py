"""StreamingHistory — SimulationHistory subclass that pushes events to a queue.

Used by the WebSocket streaming endpoint. Does NOT modify src/core at all.
"""
from __future__ import annotations

import queue
from src.history.simulation_history import SimulationHistory


class StreamingHistory(SimulationHistory):
    """SimulationHistory that also pushes LNCR_PASS events to a thread-safe queue."""

    def __init__(self, event_queue: queue.Queue):
        super().__init__()
        self._queue = event_queue

    def record_lncr_pass(self, event) -> None:
        super().record_lncr_pass(event)
        # Push the last recorded event dict to the queue (non-blocking)
        try:
            self._queue.put_nowait(self.event_log[-1])
        except queue.Full:
            pass  # drop if queue is full (shouldn't happen)
