from __future__ import annotations

import random
from typing import Optional

from src.models.train import Train
from src.prediction.base import PredictionModel
from src.runtime.infra_manager import InfraManager


class RandomModel(PredictionModel):
    """궤도 길이 기반 랜덤 통과 시간 예측"""

    def __init__(
        self,
        infra_manager: InfraManager,
        min_speed_kmh: float = 30.0,
        max_speed_kmh: float = 120.0,
        seed: Optional[int] = None,
    ):
        self.infra_mgr = infra_manager
        self.min_speed = min_speed_kmh
        self.max_speed = max_speed_kmh
        self._rng = random.Random(seed)

    def predict_travel_time(
        self,
        train: Train,
        target_lncr: str,
        prev_lncr: Optional[str] = None,
        is_stopping: bool = False,
        target_time: Optional[datetime] = None,
        start_time: Optional[datetime] = None,
    ) -> float:
        tc = self.infra_mgr.get_track_circuit(target_lncr)
        if tc is None or tc.length <= 0:
            # 길이 정보 없는 궤도는 최소 시간 반환
            return 1.0

        speed_kmh = self._rng.uniform(self.min_speed, self.max_speed)
        speed_ms = speed_kmh / 3.6
        return tc.length / speed_ms
