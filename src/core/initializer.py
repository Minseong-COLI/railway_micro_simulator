from __future__ import annotations

from collections import deque

from src.config import SimulationConfig
from src.core.event_manager import EventManager
from src.logic.track_circuit_graph import TrackCircuitGraph
from src.runtime.infra_manager import InfraManager
from src.runtime.train_manager import TrainManager


class Initializer:
    """시뮬레이션 초기화: 데이터 로드 + 초기 이벤트 시딩"""

    def __init__(
        self,
        event_manager: EventManager,
        train_manager: TrainManager,
        infra_manager: InfraManager,
        track_graph: TrackCircuitGraph,
    ):
        self.event_mgr = event_manager
        self.train_mgr = train_manager
        self.infra_mgr = infra_manager
        self.track_graph = track_graph

    def initialize(self, config: SimulationConfig) -> None:
        """전체 초기화 수행"""
        # 1) 형상 정보 로드
        self.infra_mgr.load_static_data(config.static_data_path)

        # 2) PIT 로드
        self.track_graph.load(f"{config.static_data_path}/pit_table.json")

        # 3) 스케줄 로드 + 열차 생성
        schedules = self.train_mgr.load_schedules(config.schedule_path)
        for schedule in schedules:
            train = self.train_mgr.create_train(schedule)
            self._seed_initial_event(train)

    def _seed_initial_event(self, train) -> None:
        """열차의 초기 이벤트 생성"""
        if train.state == "READY" and train.schedule and train.schedule.stops:
            # 사전계산 경로가 있으면 next_lncr_queue에 로드
            if train.schedule.route_track_list:
                train.next_lncr_queue = deque(train.schedule.route_track_list[1:])

            # 첫 번째 정차역의 출발 시각에 LNCR_END 이벤트
            first_stop = train.schedule.stops[0]
            departure = first_stop.departure or first_stop.arrival
            if departure:
                self.event_mgr.create_lncr_end(
                    time=departure,
                    trn_no=train.trn_no,
                    lncr_nm=train.schedule.start_lncr,
                )
