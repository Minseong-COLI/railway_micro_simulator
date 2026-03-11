from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from src.models.route import RouteResult

if TYPE_CHECKING:
    from src.logic.track_circuit_graph import TrackCircuitGraph
    from src.models.train import Train
    from src.runtime.infra_manager import InfraManager


class RouteStrategy(ABC):
    """진로 판단 전략 인터페이스"""

    @abstractmethod
    def decide(
        self,
        train: Train,
        current_lncr: str,
        infra_mgr: InfraManager,
        track_graph: TrackCircuitGraph,
    ) -> RouteResult:
        ...


class RouteDecision:
    """진로 판단 Context (Strategy에 위임)"""

    def __init__(
        self,
        infra_manager: InfraManager,
        track_graph: TrackCircuitGraph,
        strategy: RouteStrategy,
    ):
        self.infra_mgr = infra_manager
        self.track_graph = track_graph
        self.strategy = strategy

    def set_strategy(self, strategy: RouteStrategy) -> None:
        self.strategy = strategy

    def get_route(self, train: Train, current_lncr: str) -> RouteResult:
        return self.strategy.decide(train, current_lncr, self.infra_mgr, self.track_graph)
