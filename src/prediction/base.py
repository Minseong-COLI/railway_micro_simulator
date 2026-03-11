from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from src.models.train import Train


class PredictionModel(ABC):
    """궤도회로 통과 시간 예측 모델 인터페이스"""

    @abstractmethod
    def predict_travel_time(
        self,
        train: Train,
        target_lncr: str,
        prev_lncr: Optional[str] = None,
        is_stopping: bool = False,
        target_time: Optional[datetime] = None,
        start_time: Optional[datetime] = None,
    ) -> float:
        """궤도회로 통과 시간 예측 (초 단위 반환)"""
        ...
