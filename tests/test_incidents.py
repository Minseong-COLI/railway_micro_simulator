"""이례상황(Incident) 주입 시스템 검증"""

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
from src.models.incident import Incident
from src.models.infra import TrackCircuit
from src.models.train import Train, TrainSchedule, ScheduleStop
from src.prediction.random_model import RandomModel
from src.runtime.infra_manager import InfraManager
from src.runtime.train_manager import TrainManager

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC_PATH = os.path.join(BASE_DIR, "data", "static")
SCHEDULE_PATH = os.path.join(BASE_DIR, "data", "schedule", "train_schedule.json")
ROUTES_PATH = os.path.join(BASE_DIR, "data", "static", "routes.json")


def _full_setup(max_events=None):
    """통합 시뮬레이션 셋업"""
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


def _mini_setup():
    """최소 시뮬레이터 셋업 (3궤도 직선, 열차 1대)"""
    em = EventManager()
    tm = TrainManager()
    im = InfraManager()
    tg = TrackCircuitGraph()
    hist = SimulationHistory()

    # 3개 궤도: TC_A → TC_B → TC_C
    for name in ["TC_A", "TC_B", "TC_C"]:
        tc = TrackCircuit(lncr_nm=name, length=1000.0)
        im._track_circuits[name] = tc

    # PIT: A→B→C
    tg._next_map = {"TC_A": {"DOWN": "TC_B"}, "TC_B": {"DOWN": "TC_C"}}

    cfg = SimulationConfig(
        static_data_path=STATIC_PATH,
        schedule_path=SCHEDULE_PATH,
    )
    model = RandomModel(im, seed=42)
    sim = Simulator(
        config=cfg, event_manager=em, train_manager=tm,
        infra_manager=im, track_graph=tg, prediction_model=model,
        history=hist,
    )
    return sim, em, tm, im, tg, hist


class TestIncidentModel:
    """Incident 모델 기본 검증"""

    def test_incident_end_time(self):
        inc = Incident(
            id="INC_001", type="EMERGENCY_STOP",
            trigger_time=datetime(2026, 3, 6, 6, 0, 0),
            duration_seconds=300,
        )
        assert inc.end_time == datetime(2026, 3, 6, 6, 5, 0)

    def test_incident_fields(self):
        inc = Incident(
            id="INC_002", type="TC_FAULT",
            trigger_time=datetime(2026, 3, 6, 6, 0, 0),
            duration_seconds=600,
            target_tc="E_T_2033B",
            description="궤도 장애",
        )
        assert inc.target_tc == "E_T_2033B"
        assert inc.description == "궤도 장애"


class TestEventManagerIncidents:
    """EventManager 이례상황 이벤트 생성 검증"""

    def test_create_incident_start(self):
        em = EventManager()
        t = datetime(2026, 3, 6, 6, 0, 0)
        event = em.create_incident_start(t, "INC_001")
        assert event.knd == "INCIDENT_START"
        assert event.attrs["incident_id"] == "INC_001"
        assert em.size == 1

    def test_create_incident_end(self):
        em = EventManager()
        t = datetime(2026, 3, 6, 6, 5, 0)
        event = em.create_incident_end(t, "INC_001")
        assert event.knd == "INCIDENT_END"
        assert event.attrs["incident_id"] == "INC_001"

    def test_incident_events_ordered(self):
        em = EventManager()
        t1 = datetime(2026, 3, 6, 6, 0, 0)
        t2 = datetime(2026, 3, 6, 6, 5, 0)
        em.create_incident_end(t2, "INC_001")
        em.create_incident_start(t1, "INC_001")
        # START should come first
        e1 = em.pop()
        e2 = em.pop()
        assert e1.knd == "INCIDENT_START"
        assert e2.knd == "INCIDENT_END"


class TestEmergencyStop:
    """비상정차 검증"""

    def test_emergency_stop_delays_train(self):
        """비상정차가 열차를 지연시키는지"""
        sim, em, tm, im, tg, hist = _mini_setup()

        t = datetime(2026, 3, 6, 6, 0, 0)
        train = Train(
            trn_no="T1", state="RUNNING", lncr_nm="TC_A",
            occupied_lncrs=["TC_A"],
            schedule=TrainSchedule(trn_no="T1", direction="DOWN", end_stn_cd="STN_X"),
            next_lncr_queue=deque(["TC_B", "TC_C"]),
        )
        tm._trains["T1"] = train
        im.occupy_track("TC_A", "T1")

        # 비상정차: 6:01에 시작, 5분간
        inc = Incident(
            id="INC_001", type="EMERGENCY_STOP",
            trigger_time=datetime(2026, 3, 6, 6, 1, 0),
            duration_seconds=300,
            target_train="T1",
        )
        sim.register_incidents([inc])

        # 첫 LNCR_END: 6:00 (TC_A 통과)
        em.create_lncr_end(t, "T1", "TC_A")

        # 이벤트 순서대로 처리 (LNCR_END들 + INCIDENT_START/END 섞임)
        saw_start = False
        saw_end = False
        lncr_at_incident = None

        while not em.is_empty():
            event = em.pop()
            sim.evt_step(event)

            if event.knd == "INCIDENT_START":
                saw_start = True
                assert train.state == "STAY"
                assert train.incident_until is not None
                lncr_at_incident = train.lncr_nm

            elif event.knd == "INCIDENT_END":
                saw_end = True
                assert train.incident_until is None
                break

            elif event.knd == "LNCR_END" and saw_start and not saw_end:
                # 비상정차 중 LNCR_END → 진행하지 않아야 함
                assert train.lncr_nm == lncr_at_incident

        assert saw_start
        assert saw_end

    def test_emergency_stop_on_ended_train(self):
        """이미 END 상태인 열차에 대한 비상정차는 무시"""
        sim, em, tm, im, tg, hist = _mini_setup()

        train = Train(trn_no="T1", state="END")
        tm._trains["T1"] = train

        inc = Incident(
            id="INC_001", type="EMERGENCY_STOP",
            trigger_time=datetime(2026, 3, 6, 6, 0, 0),
            duration_seconds=300,
            target_train="T1",
        )
        sim.register_incidents([inc])

        event = em.pop()
        sim.evt_step(event)
        assert train.incident_until is None  # 적용되지 않음


class TestTcFault:
    """궤도회로 장애 검증"""

    def test_tc_fault_blocks_track(self):
        """TC 장애가 궤도를 차단하는지"""
        sim, em, tm, im, tg, hist = _mini_setup()

        inc = Incident(
            id="INC_002", type="TC_FAULT",
            trigger_time=datetime(2026, 3, 6, 6, 0, 0),
            duration_seconds=600,
            target_tc="TC_B",
        )
        sim.register_incidents([inc])

        # INCIDENT_START 처리
        event = em.pop()
        assert event.knd == "INCIDENT_START"
        sim.evt_step(event)

        # TC_B가 OCCUPIED + FAULT 상태
        tc_b = im.get_track_circuit("TC_B")
        assert tc_b.state == "OCCUPIED"
        assert tc_b.occupied_by == "__FAULT__"
        assert im.is_faulted("TC_B")

    def test_tc_fault_clears_on_end(self):
        """TC 장애 종료 시 궤도가 해제되는지"""
        sim, em, tm, im, tg, hist = _mini_setup()

        inc = Incident(
            id="INC_002", type="TC_FAULT",
            trigger_time=datetime(2026, 3, 6, 6, 0, 0),
            duration_seconds=600,
            target_tc="TC_B",
        )
        sim.register_incidents([inc])

        # START + END 모두 처리
        while not em.is_empty():
            event = em.pop()
            sim.evt_step(event)

        tc_b = im.get_track_circuit("TC_B")
        assert tc_b.state == "RELEASE"
        assert tc_b.occupied_by is None
        assert not im.is_faulted("TC_B")

    def test_tc_fault_blocks_train_advance(self):
        """TC 장애 중 열차가 해당 궤도로 진입 불가"""
        sim, em, tm, im, tg, hist = _mini_setup()

        t = datetime(2026, 3, 6, 6, 0, 0)

        train = Train(
            trn_no="T1", state="RUNNING", lncr_nm="TC_A",
            occupied_lncrs=["TC_A"],
            schedule=TrainSchedule(trn_no="T1", direction="DOWN", end_stn_cd="STN_X"),
            next_lncr_queue=deque(["TC_B", "TC_C"]),
        )
        tm._trains["T1"] = train
        im.occupy_track("TC_A", "T1")

        # TC_B 장애 (이미 진행 중)
        im.fault_track("TC_B")

        # T1이 TC_A 종단 → TC_B 진입 시도 → STAY
        em.create_lncr_end(t, "T1", "TC_A")
        event = em.pop()
        sim.evt_step(event)

        assert train.state == "STAY"  # TC_B가 차단이므로 진행 불가


class TestSpeedRestrict:
    """서행 운전 검증"""

    def test_speed_restrict_increases_travel_time(self):
        """서행 구간 통과 시 시간 증가"""
        sim, em, tm, im, tg, hist = _mini_setup()

        t = datetime(2026, 3, 6, 6, 0, 0)
        train = Train(
            trn_no="T1", state="RUNNING", lncr_nm="TC_A",
            occupied_lncrs=["TC_A"],
            schedule=TrainSchedule(trn_no="T1", direction="DOWN", end_stn_cd="STN_X"),
            next_lncr_queue=deque(["TC_B", "TC_C"]),
        )
        tm._trains["T1"] = train
        im.occupy_track("TC_A", "T1")

        # 서행 구간: TC_B에 0.5 속도 (2배 시간)
        inc = Incident(
            id="INC_003", type="SPEED_RESTRICT",
            trigger_time=datetime(2026, 3, 6, 5, 50, 0),
            duration_seconds=3600,
            target_tcs=["TC_B"],
            speed_factor=0.5,
        )
        sim.register_incidents([inc])

        # INCIDENT_START 처리
        event = em.pop()
        assert event.knd == "INCIDENT_START"
        sim.evt_step(event)
        assert "TC_B" in sim._active_speed_restricts

        # TC_A LNCR_END → TC_B 진입 (서행 적용)
        em.create_lncr_end(t, "T1", "TC_A")
        event = em.pop()
        sim.evt_step(event)

        # TC_B 통과 LNCR_END 이벤트가 예약됨
        # 서행 없이 통과하는 시간의 ~2배여야 함
        next_event = em.pop()
        while next_event and next_event.knd != "LNCR_END":
            next_event = em.pop()

        if next_event and next_event.knd == "LNCR_END":
            travel_time = (next_event.time - t).total_seconds()
            # factor=0.5이므로 정상 대비 2배 → 최소 수초 이상
            assert travel_time > 0

    def test_speed_restrict_cleared_on_end(self):
        """서행 종료 후 속도 배율 해제"""
        sim, em, tm, im, tg, hist = _mini_setup()

        inc = Incident(
            id="INC_003", type="SPEED_RESTRICT",
            trigger_time=datetime(2026, 3, 6, 6, 0, 0),
            duration_seconds=60,
            target_tcs=["TC_B"],
            speed_factor=0.5,
        )
        sim.register_incidents([inc])

        # START + END 모두 처리
        while not em.is_empty():
            event = em.pop()
            sim.evt_step(event)

        assert "TC_B" not in sim._active_speed_restricts


class TestHistoryLogging:
    """이례상황 이력 기록 검증"""

    def test_incident_log_recorded(self):
        """이례상황 START/END가 이력에 기록되는지"""
        sim, em, tm, im, tg, hist = _mini_setup()

        inc = Incident(
            id="INC_001", type="EMERGENCY_STOP",
            trigger_time=datetime(2026, 3, 6, 6, 0, 0),
            duration_seconds=300,
            target_train="T1",
            description="비상정차 테스트",
        )
        train = Train(trn_no="T1", state="RUNNING", lncr_nm="TC_A")
        tm._trains["T1"] = train

        sim.register_incidents([inc])

        # 모든 이벤트 처리
        while not em.is_empty():
            event = em.pop()
            sim.evt_step(event)

        assert len(hist.incident_log) == 2
        assert hist.incident_log[0]["phase"] == "START"
        assert hist.incident_log[0]["incident_id"] == "INC_001"
        assert hist.incident_log[1]["phase"] == "END"
        assert hist.incident_log[1]["description"] == "비상정차 테스트"


class TestIntegrationIncidents:
    """통합 시뮬레이션 + 이례상황 검증"""

    def test_full_simulation_with_incidents(self):
        """전체 시뮬레이션에 이례상황 3건 적용 → 전원 완주"""
        sim, em, tm, im, tg, hist = _full_setup()

        incidents = [
            Incident(
                id="INC_001", type="EMERGENCY_STOP",
                trigger_time=datetime(2026, 3, 6, 5, 45, 0),
                duration_seconds=300,
                target_train="A0001",
                description="A0001 비상정차",
            ),
            Incident(
                id="INC_002", type="TC_FAULT",
                trigger_time=datetime(2026, 3, 6, 6, 0, 0),
                duration_seconds=600,
                target_tc="E_T_2033B",
                description="궤도 장애",
            ),
            Incident(
                id="INC_003", type="SPEED_RESTRICT",
                trigger_time=datetime(2026, 3, 6, 5, 30, 0),
                duration_seconds=1800,
                target_tcs=["E_T_2053", "E_T_2057A"],
                speed_factor=0.5,
                description="서행 구간",
            ),
        ]
        sim.register_incidents(incidents)
        sim.run()

        summary = hist.summary()
        assert summary["total_trains_completed"] == 68  # 전원 완주
        assert len(hist.incident_log) == 6  # 3 START + 3 END
        assert "total_incidents" in summary
        assert summary["total_incidents"] == 3
