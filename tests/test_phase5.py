"""Phase 5 검증: STAY 깨우기 + 다중 궤도 점유 + 다중 열차 통합"""

import os
from collections import deque
from datetime import datetime, timedelta

from src.config import SimulationConfig
from src.core.event_manager import EventManager
from src.core.initializer import Initializer
from src.core.simulator import Simulator
from src.history.simulation_history import SimulationHistory
from src.logic.route_decision import RouteDecision
from src.logic.route_strategies import AllPermitStrategy
from src.logic.track_circuit_graph import TrackCircuitGraph
from src.models.event import Event
from src.models.infra import TrackCircuit
from src.models.train import Train, TrainSchedule
from src.prediction.random_model import RandomModel
from src.runtime.infra_manager import InfraManager
from src.runtime.train_manager import TrainManager

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC_PATH = os.path.join(BASE_DIR, "data", "static")
SCHEDULE_PATH = os.path.join(BASE_DIR, "data", "schedule", "train_schedule.json")
ROUTES_PATH = os.path.join(BASE_DIR, "data", "static", "routes.json")


def _full_setup(max_events=None):
    """통합 시뮬레이션 셋업 (진로판단 포함)"""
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
    strat = AllPermitStrategy()
    strat.load_routes(ROUTES_PATH)
    rd = RouteDecision(im, tg, strat)

    sim = Simulator(
        config=cfg, event_manager=em, train_manager=tm,
        infra_manager=im, track_graph=tg, prediction_model=model,
        history=hist, route_decision=rd,
    )
    return sim, em, tm, im, tg, hist


class TestStayWakeUp:
    """STAY 깨우기 메커니즘 검증"""

    def test_wake_on_track_release(self):
        """궤도 해제 시 뒤쪽 STAY 열차가 깨어나는지"""
        sim, em, tm, im, tg, hist = _full_setup()

        # 수동 시나리오: A→B→C 직선 궤도
        # train1은 B에 있고, train2는 A에서 STAY (B가 점유)
        t = datetime(2026, 3, 6, 6, 0, 0)

        train1 = Train(
            trn_no="T1", state="RUNNING", lncr_nm="E_T_0417J",
            occupied_lncrs=["E_T_0417J"],
            schedule=TrainSchedule(trn_no="T1", direction="DOWN"),
        )
        # train1이 B 점유
        im.occupy_track("E_T_0417J", "T1")

        # train2는 바로 앞 궤도에서 STAY
        prev_lncrs = tg.get_prev_lncrs("E_T_0417J", "DOWN")
        assert len(prev_lncrs) > 0
        prev_lncr = prev_lncrs[0]

        train2 = Train(
            trn_no="T2", state="STAY", lncr_nm=prev_lncr,
            occupied_lncrs=[prev_lncr],
            schedule=TrainSchedule(trn_no="T2", direction="DOWN"),
        )
        im.occupy_track(prev_lncr, "T2")

        # _peek_next_lncr 확인: train2의 다음은 E_T_0417J
        next_for_t2 = sim._peek_next_lncr(train2, prev_lncr)
        assert next_for_t2 == "E_T_0417J"

        # wake 호출 - E_T_0417J가 해제되면 T2를 깨워야
        tm._trains["T1"] = train1
        tm._trains["T2"] = train2
        initial_queue_size = em.size

        sim._wake_stay_trains(["E_T_0417J"], t)

        # 이벤트가 추가되었는지 확인
        assert em.size > initial_queue_size

    def test_stale_event_ignored(self):
        """이미 이동한 열차의 stale 이벤트가 무시되는지"""
        sim, em, tm, im, tg, hist = _full_setup(max_events=0)

        train = Train(
            trn_no="T_STALE", state="RUNNING", lncr_nm="E_T_0621J",
            schedule=TrainSchedule(trn_no="T_STALE", direction="DOWN"),
        )
        tm._trains["T_STALE"] = train

        # 이전 궤도에 대한 이벤트 (stale)
        stale_event = Event(
            time=datetime(2026, 3, 6, 6, 0, 0),
            knd="LNCR_END",
            trn_no="T_STALE",
            lncr_nm="E_T_0417J",  # 현재 lncr_nm과 다름
        )

        initial_log_len = len(hist.event_log)
        sim.handle_lncr_end(stale_event)

        # stale이므로 아무것도 기록되지 않아야
        assert len(hist.event_log) == initial_log_len

    def test_stay_retry_on_wake(self):
        """STAY 열차가 wake 이벤트로 성공적으로 재시도하는지"""
        sim, em, tm, im, tg, hist = _full_setup(max_events=0)

        # A→B 궤도, train은 A에서 STAY (B가 점유 해제됨)
        lncr_a = "E_T_0417J"
        next_lncr = tg.get_next_lncr(lncr_a, "DOWN")
        assert next_lncr is not None

        train = Train(
            trn_no="T_RETRY", state="STAY", lncr_nm=lncr_a,
            occupied_lncrs=[lncr_a],
            schedule=TrainSchedule(trn_no="T_RETRY", direction="DOWN"),
        )
        im.occupy_track(lncr_a, "T_RETRY")
        tm._trains["T_RETRY"] = train

        # 다음 궤도는 비어있음 (RELEASE)
        next_tc = im.get_track_circuit(next_lncr)
        assert next_tc is not None
        assert next_tc.state == "RELEASE"

        # STAY retry 이벤트
        retry_event = Event(
            time=datetime(2026, 3, 6, 6, 0, 0),
            knd="LNCR_END",
            trn_no="T_RETRY",
            lncr_nm=lncr_a,
        )

        sim.handle_lncr_end(retry_event)

        # STAY가 해소되어 RUNNING 또는 STOP이어야
        assert train.state in ("RUNNING", "STOP", "END")
        assert train.lncr_nm == next_lncr

    def test_initial_stay_gets_lncr_nm(self):
        """초기 진입 시 차단되면 lncr_nm이 설정되어야 (wake-up 대상)"""
        sim, em, tm, im, tg, hist = _full_setup(max_events=0)

        # start_lncr의 다음 궤도를 점유시켜 차단
        start_lncr = "E_T_0417J"
        next_lncr = tg.get_next_lncr(start_lncr, "DOWN")
        im.occupy_track(next_lncr, "BLOCKER")

        train = Train(
            trn_no="T_INIT", state="READY",
            schedule=TrainSchedule(trn_no="T_INIT", direction="DOWN"),
        )
        tm._trains["T_INIT"] = train

        event = Event(
            time=datetime(2026, 3, 6, 6, 0, 0),
            knd="LNCR_END",
            trn_no="T_INIT",
            lncr_nm=start_lncr,
        )

        sim.handle_lncr_end(event)

        assert train.state == "STAY"
        assert train.lncr_nm == start_lncr  # lncr_nm이 설정됨


class TestMultiTrackOccupancy:
    """열차 길이 기반 다중 궤도 점유 검증"""

    def test_release_tail_tracks_keeps_train_length(self):
        """열차 길이만큼 궤도를 유지하는지"""
        sim, em, tm, im, tg, hist = _full_setup(max_events=0)

        # E_T_0417J(446m) → E_T_0439(150m) → E_T_0437B(161m)
        # train_length=200m: 선두 E_T_0437B(161m) < 200 → E_T_0439 유지
        # E_T_0439(150)+E_T_0437B(161)=311m >= 200 → E_T_0417J 해제
        lncr_tail = "E_T_0417J"
        lncr_mid = "E_T_0439"
        lncr_head = "E_T_0437B"

        train = Train(
            trn_no="T_MULTI", train_length=200.0,
            occupied_lncrs=[lncr_tail, lncr_mid, lncr_head],
            schedule=TrainSchedule(trn_no="T_MULTI", direction="DOWN"),
        )
        im.occupy_track(lncr_tail, "T_MULTI")
        im.occupy_track(lncr_mid, "T_MULTI")
        im.occupy_track(lncr_head, "T_MULTI")

        t = datetime(2026, 3, 6, 6, 0, 0)
        released = sim._release_tail_tracks(train, t)

        # E_T_0437B(161)+E_T_0439(150)=311 >= 200 → E_T_0417J 해제
        assert lncr_tail in released
        assert lncr_mid in train.occupied_lncrs
        assert lncr_head in train.occupied_lncrs

    def test_release_tail_keeps_all_if_short(self):
        """전체 길이가 열차 길이 미만이면 모두 유지"""
        sim, em, tm, im, tg, hist = _full_setup(max_events=0)

        # 길이 0인 궤도들 (일반선)
        train = Train(
            trn_no="T_SHORT", train_length=200.0,
            occupied_lncrs=["011621_TK_010T"],  # 길이 0
            schedule=TrainSchedule(trn_no="T_SHORT", direction="DOWN"),
        )
        im.occupy_track("011621_TK_010T", "T_SHORT")

        t = datetime(2026, 3, 6, 6, 0, 0)
        released = sim._release_tail_tracks(train, t)

        assert released == []
        assert len(train.occupied_lncrs) == 1

    def test_release_tail_returns_empty_for_no_tracks(self):
        """빈 점유 리스트에서 빈 결과 반환"""
        sim, em, tm, im, tg, hist = _full_setup(max_events=0)

        train = Train(
            trn_no="T_EMPTY", train_length=200.0,
            occupied_lncrs=[],
            schedule=TrainSchedule(trn_no="T_EMPTY", direction="DOWN"),
        )

        t = datetime(2026, 3, 6, 6, 0, 0)
        released = sim._release_tail_tracks(train, t)
        assert released == []


class TestPeekConsume:
    """peek + consume 패턴 검증"""

    def test_peek_does_not_consume_queue(self):
        """peek은 큐를 소비하지 않음"""
        sim, em, tm, im, tg, hist = _full_setup(max_events=0)

        train = Train(
            trn_no="T_PEEK",
            next_lncr_queue=deque(["TRACK_A", "TRACK_B"]),
            schedule=TrainSchedule(trn_no="T_PEEK", direction="DOWN"),
        )

        result = sim._peek_next_lncr(train, "DUMMY")
        assert result == "TRACK_A"
        assert len(train.next_lncr_queue) == 2  # 소비 안 됨

    def test_consume_pops_from_queue(self):
        """consume은 큐에서 하나 제거"""
        sim, em, tm, im, tg, hist = _full_setup(max_events=0)

        train = Train(
            trn_no="T_CONSUME",
            next_lncr_queue=deque(["TRACK_A", "TRACK_B"]),
            schedule=TrainSchedule(trn_no="T_CONSUME", direction="DOWN"),
        )

        sim._consume_next_lncr(train)
        assert len(train.next_lncr_queue) == 1
        assert train.next_lncr_queue[0] == "TRACK_B"

    def test_peek_fallback_to_pit(self):
        """큐 비어있으면 PIT에서 다음 궤도 조회"""
        sim, em, tm, im, tg, hist = _full_setup(max_events=0)

        train = Train(
            trn_no="T_PIT",
            schedule=TrainSchedule(trn_no="T_PIT", direction="DOWN"),
        )

        # PIT에 존재하는 궤도로 조회
        result = sim._peek_next_lncr(train, "E_T_0417J")
        expected = tg.get_next_lncr("E_T_0417J", "DOWN")
        assert result == expected

    def test_consume_noop_when_queue_empty(self):
        """빈 큐에서 consume은 에러 없이 무시"""
        sim, em, tm, im, tg, hist = _full_setup(max_events=0)

        train = Train(
            trn_no="T_NOOP",
            schedule=TrainSchedule(trn_no="T_NOOP", direction="DOWN"),
        )

        sim._consume_next_lncr(train)  # 에러 없어야
        assert len(train.next_lncr_queue) == 0


class TestFullSimulation:
    """68대 열차 통합 시뮬레이션 검증"""

    def test_all_trains_complete(self):
        """68대 열차 전원 완주"""
        sim, em, tm, im, tg, hist = _full_setup()
        sim.run()

        summary = hist.summary()
        assert summary["total_trains_completed"] == 68

    def test_no_occupied_tracks_after_completion(self):
        """시뮬레이션 종료 후 점유 궤도 없음"""
        sim, em, tm, im, tg, hist = _full_setup()
        sim.run()

        for train in tm.get_all_trains():
            assert train.state == "END"
            assert train.occupied_lncrs == []

    def test_stop_count_reasonable(self):
        """정차 횟수가 합리적 범위"""
        sim, em, tm, im, tg, hist = _full_setup()
        sim.run()

        summary = hist.summary()
        # 68대 열차, 역당 1회만 정차 (stopped_stations 체크)
        # 하행 33대 + 상행 35대, 4개 역 ≈ 20~100회 범위
        assert summary["total_stops"] >= 20

    def test_event_count_reasonable(self):
        """이벤트 수가 합리적 범위 (비정상 루프 없음)"""
        sim, em, tm, im, tg, hist = _full_setup()
        sim.run()

        # Phase 4에서 2,306이었으나 wake-up으로 증가 (8,000+)
        # 비정상 루프면 수만 이상일 것
        assert 3000 < sim.event_count < 50000

    def test_deterministic_with_same_seed(self):
        """같은 시드로 동일 결과"""
        sim1, _, _, _, _, hist1 = _full_setup()
        sim1.run()

        sim2, _, _, _, _, hist2 = _full_setup()
        sim2.run()

        assert hist1.summary() == hist2.summary()
        assert sim1.event_count == sim2.event_count
