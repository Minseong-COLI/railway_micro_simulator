from __future__ import annotations

import json
from typing import TYPE_CHECKING

from src.logic.route_decision import RouteStrategy
from src.models.route import Route, RouteResult

if TYPE_CHECKING:
    from src.logic.track_circuit_graph import TrackCircuitGraph
    from src.models.train import Train
    from src.runtime.infra_manager import InfraManager


class AllPermitStrategy(RouteStrategy):
    """모든 진로 무조건 허가"""

    def __init__(self):
        # entry_lncr → list[Route] (동일 진입점에 여러 진로 가능)
        self._routes_by_entry: dict[str, list[Route]] = {}

    def load_routes(self, filepath: str) -> None:
        """진로 데이터 로드"""
        with open(filepath, encoding="utf-8") as f:
            data = json.load(f)
        for item in data:
            route = Route(
                route_id=item["route_id"],
                entry_lncr=item["entry_lncr"],
                exit_lncr=item["exit_lncr"],
                direction=item.get("direction", ""),
                track_circuits=item.get("track_circuits", []),
            )
            self._routes_by_entry.setdefault(route.entry_lncr, []).append(route)

    def decide(
        self,
        train: Train,
        current_lncr: str,
        infra_mgr: InfraManager,
        track_graph: TrackCircuitGraph,
    ) -> RouteResult:
        routes = self._routes_by_entry.get(current_lncr, [])
        if not routes:
            # 진로 데이터 없음 → PIT 기본 경로 사용
            return RouteResult(permitted=True, track_list=[])

        # 방향 일치하는 진로만 선택 (반대 방향 진로는 사용 안 함)
        direction = train.schedule.direction if train.schedule else ""
        matched = [r for r in routes if r.direction == direction]
        if not matched:
            # 해당 방향 진로 없음 → PIT 기본 경로 사용
            return RouteResult(permitted=True, track_list=[])

        route = matched[0]
        return RouteResult(
            permitted=True,
            route=route,
            track_list=route.track_circuits,
        )

    @property
    def route_count(self) -> int:
        return sum(len(v) for v in self._routes_by_entry.values())
