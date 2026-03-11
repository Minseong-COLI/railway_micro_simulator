"""Phase 4 검증: RouteStrategy + AllPermitStrategy + RouteDecision + Simulator 통합"""

import os

from src.config import SimulationConfig
from src.core.event_manager import EventManager
from src.core.initializer import Initializer
from src.core.simulator import Simulator
from src.history.simulation_history import SimulationHistory
from src.logic.route_decision import RouteDecision, RouteStrategy
from src.logic.route_strategies import AllPermitStrategy
from src.logic.track_circuit_graph import TrackCircuitGraph
from src.models.route import RouteResult
from src.models.train import Train, TrainSchedule
from src.prediction.random_model import RandomModel
from src.runtime.infra_manager import InfraManager
from src.runtime.train_manager import TrainManager

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC_PATH = os.path.join(BASE_DIR, "data", "static")
SCHEDULE_PATH = os.path.join(BASE_DIR, "data", "schedule", "train_schedule.json")
ROUTES_PATH = os.path.join(BASE_DIR, "data", "static", "routes.json")


class TestRouteStrategy:
    def test_is_abstract(self):
        assert hasattr(RouteStrategy, "decide")
        # Can't instantiate abstract class
        try:
            RouteStrategy()
            assert False, "Should not be instantiable"
        except TypeError:
            pass


class TestAllPermitStrategy:
    def test_load_routes(self):
        strat = AllPermitStrategy()
        strat.load_routes(ROUTES_PATH)
        assert strat.route_count == 433

    def test_decide_with_route(self):
        strat = AllPermitStrategy()
        strat.load_routes(ROUTES_PATH)

        im = InfraManager()
        im.load_static_data(STATIC_PATH)
        tg = TrackCircuitGraph()
        tg.load(os.path.join(STATIC_PATH, "pit_table.json"))

        # 방향 일치하는 진로 진입점 찾기
        entry_lncr = None
        test_direction = None
        for key, routes in strat._routes_by_entry.items():
            if routes:
                test_direction = routes[0].direction
                entry_lncr = key
                break

        if entry_lncr:
            train = Train(trn_no="A0001", schedule=TrainSchedule(trn_no="A0001", direction=test_direction))
            result = strat.decide(train, entry_lncr, im, tg)
            assert result.permitted is True
            assert result.route is not None
            assert len(result.track_list) > 0

    def test_decide_no_route(self):
        strat = AllPermitStrategy()
        strat.load_routes(ROUTES_PATH)

        im = InfraManager()
        tg = TrackCircuitGraph()

        train = Train(trn_no="A0001", schedule=TrainSchedule(trn_no="A0001"))
        result = strat.decide(train, "NONEXISTENT_LNCR", im, tg)
        assert result.permitted is True
        assert len(result.track_list) == 0


class TestRouteDecision:
    def test_get_route(self):
        strat = AllPermitStrategy()
        strat.load_routes(ROUTES_PATH)

        im = InfraManager()
        im.load_static_data(STATIC_PATH)
        tg = TrackCircuitGraph()
        tg.load(os.path.join(STATIC_PATH, "pit_table.json"))

        rd = RouteDecision(im, tg, strat)
        train = Train(trn_no="A0001", schedule=TrainSchedule(trn_no="A0001", direction="DOWN"))

        # 존재하지 않는 궤도 → 허가 (빈 트랙리스트)
        result = rd.get_route(train, "NONEXISTENT")
        assert result.permitted is True

    def test_set_strategy(self):
        strat1 = AllPermitStrategy()
        strat2 = AllPermitStrategy()

        im = InfraManager()
        tg = TrackCircuitGraph()

        rd = RouteDecision(im, tg, strat1)
        assert rd.strategy is strat1

        rd.set_strategy(strat2)
        assert rd.strategy is strat2


class TestSimulatorWithRouteDecision:
    def _setup(self, max_events=None):
        cfg = SimulationConfig(
            static_data_path=STATIC_PATH,
            schedule_path=SCHEDULE_PATH,
            max_events=max_events,
        )
        em = EventManager()
        tm = TrainManager()
        im = InfraManager()
        tg = TrackCircuitGraph()
        hist = SimulationHistory()

        init = Initializer(em, tm, im, tg)
        init.initialize(cfg)

        model = RandomModel(im, seed=42)

        # Route Decision 설정
        strat = AllPermitStrategy()
        strat.load_routes(ROUTES_PATH)
        rd = RouteDecision(im, tg, strat)

        sim = Simulator(
            config=cfg,
            event_manager=em,
            train_manager=tm,
            infra_manager=im,
            track_graph=tg,
            prediction_model=model,
            history=hist,
            route_decision=rd,
        )
        return sim, hist, tm

    def test_run_with_route_decision(self):
        """진로판단이 통합된 시뮬레이션 실행"""
        sim, hist, tm = self._setup(max_events=500)
        sim.run()
        assert sim.event_count == 500
        assert len(hist.event_log) > 0

    def test_compared_with_no_route_decision(self):
        """진로판단 있는 것과 없는 것 모두 정상 동작"""
        # With route decision
        sim1, hist1, _ = self._setup(max_events=100)
        sim1.run()

        # Without route decision (Phase 3 style)
        cfg = SimulationConfig(
            static_data_path=STATIC_PATH,
            schedule_path=SCHEDULE_PATH,
            max_events=100,
        )
        em2 = EventManager()
        tm2 = TrainManager()
        im2 = InfraManager()
        tg2 = TrackCircuitGraph()
        hist2 = SimulationHistory()
        init2 = Initializer(em2, tm2, im2, tg2)
        init2.initialize(cfg)
        model2 = RandomModel(im2, seed=42)
        sim2 = Simulator(
            config=cfg, event_manager=em2, train_manager=tm2,
            infra_manager=im2, track_graph=tg2,
            prediction_model=model2, history=hist2,
        )
        sim2.run()

        # 둘 다 같은 이벤트 수 처리
        assert sim1.event_count == 100
        assert sim2.event_count == 100
