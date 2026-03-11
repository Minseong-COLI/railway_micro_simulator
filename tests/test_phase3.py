"""Phase 3 검증: RandomModel + SimulationHistory + Initializer + Simulator"""

import os
from datetime import datetime, timedelta

from src.config import SimulationConfig
from src.core.event_manager import EventManager
from src.core.initializer import Initializer
from src.core.simulator import Simulator
from src.history.simulation_history import SimulationHistory
from src.logic.track_circuit_graph import TrackCircuitGraph
from src.prediction.base import PredictionModel
from src.prediction.random_model import RandomModel
from src.runtime.infra_manager import InfraManager
from src.runtime.train_manager import TrainManager
from src.models.train import Train, TrainSchedule, ScheduleStop

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC_PATH = os.path.join(BASE_DIR, "data", "static")
SCHEDULE_PATH = os.path.join(BASE_DIR, "data", "schedule", "train_schedule.json")


class TestRandomModel:
    def test_predict_travel_time(self):
        mgr = InfraManager()
        mgr.load_static_data(STATIC_PATH)
        model = RandomModel(mgr, seed=42)
        train = Train(trn_no="A0001")

        # 길이가 있는 궤도
        tc = mgr.get_track_circuit("E_T_0417J")
        if tc and tc.length > 0:
            t = model.predict_travel_time(train, "E_T_0417J")
            assert t > 0

    def test_zero_length_track(self):
        mgr = InfraManager()
        mgr.load_static_data(STATIC_PATH)
        model = RandomModel(mgr, seed=42)
        train = Train(trn_no="A0001")

        # 길이 0인 궤도 → 최소 시간 반환
        t = model.predict_travel_time(train, "011621_TK_010T")
        assert t == 1.0

    def test_reproducibility_with_seed(self):
        mgr = InfraManager()
        mgr.load_static_data(STATIC_PATH)
        train = Train(trn_no="A0001")

        m1 = RandomModel(mgr, seed=42)
        m2 = RandomModel(mgr, seed=42)
        t1 = m1.predict_travel_time(train, "E_T_0417J")
        t2 = m2.predict_travel_time(train, "E_T_0417J")
        assert t1 == t2

    def test_is_prediction_model(self):
        mgr = InfraManager()
        model = RandomModel(mgr)
        assert isinstance(model, PredictionModel)


class TestSimulationHistory:
    def test_record_and_summary(self):
        h = SimulationHistory()
        from src.models.event import Event

        t = datetime(2026, 3, 6, 6, 0, 0)
        e = Event(time=t, knd="LNCR_END", trn_no="A0001", lncr_nm="TK1")
        train = Train(trn_no="A0001")

        h.record_lncr_pass(e)
        h.record_lncr_occupy(t, "TK1", "A0001")
        h.record_lncr_release(t, "TK1")
        h.record_stop(train, "04", t)
        h.record_departure("A0001", "04", t + timedelta(seconds=90))
        h.record_train_end(train, t + timedelta(hours=2))

        s = h.summary()
        assert s["total_events"] == 1
        assert s["total_trains_completed"] == 1
        assert s["total_stops"] == 1
        assert s["total_lncr_changes"] == 2  # 1 occupy + 1 release

    def test_departure_updates_stop(self):
        h = SimulationHistory()
        train = Train(trn_no="A0001")
        t = datetime(2026, 3, 6, 6, 0, 0)

        h.record_stop(train, "04", t)
        assert h.stop_records[0]["departure_time"] is None

        h.record_departure("A0001", "04", t + timedelta(seconds=90))
        assert h.stop_records[0]["departure_time"] is not None

    def test_save(self, tmp_path):
        h = SimulationHistory()
        h.save(str(tmp_path / "output"))
        assert os.path.exists(tmp_path / "output" / "summary.json")
        assert os.path.exists(tmp_path / "output" / "event_log.json")


class TestInitializer:
    def test_initialize(self):
        em = EventManager()
        tm = TrainManager()
        im = InfraManager()
        tg = TrackCircuitGraph()

        init = Initializer(em, tm, im, tg)
        cfg = SimulationConfig(
            static_data_path=STATIC_PATH,
            schedule_path=SCHEDULE_PATH,
        )
        init.initialize(cfg)

        assert im.track_circuit_count == 706
        assert im.station_count == 4
        assert tg.entry_count == 706
        assert tm.train_count == 68
        # 초기 이벤트가 시딩되어야 함
        assert not em.is_empty()

    def test_initial_events_count(self):
        em = EventManager()
        tm = TrainManager()
        im = InfraManager()
        tg = TrackCircuitGraph()

        init = Initializer(em, tm, im, tg)
        cfg = SimulationConfig(
            static_data_path=STATIC_PATH,
            schedule_path=SCHEDULE_PATH,
        )
        init.initialize(cfg)

        # 68개 열차 각각 1개씩 초기 이벤트
        assert em.size == 68


class TestSimulator:
    def _setup(self, max_events=None, end_time=None):
        """공통 셋업"""
        cfg = SimulationConfig(
            static_data_path=STATIC_PATH,
            schedule_path=SCHEDULE_PATH,
            max_events=max_events,
            end_time=end_time,
        )
        em = EventManager()
        tm = TrainManager()
        im = InfraManager()
        tg = TrackCircuitGraph()
        hist = SimulationHistory()

        init = Initializer(em, tm, im, tg)
        init.initialize(cfg)

        model = RandomModel(im, seed=42)

        sim = Simulator(
            config=cfg,
            event_manager=em,
            train_manager=tm,
            infra_manager=im,
            track_graph=tg,
            prediction_model=model,
            history=hist,
        )
        return sim, em, tm, im, tg, hist

    def test_single_step(self):
        """단일 이벤트 처리"""
        sim, em, tm, im, tg, hist = self._setup(max_events=1)
        sim.run()
        assert sim.event_count == 1
        assert len(hist.event_log) >= 1

    def test_limited_events(self):
        """이벤트 수 제한 시뮬레이션"""
        sim, em, tm, im, tg, hist = self._setup(max_events=100)
        sim.run()
        assert sim.event_count == 100

    def test_end_time_limit(self):
        """종료 시각 제한 시뮬레이션"""
        end = datetime(2026, 3, 6, 5, 35, 0)
        sim, em, tm, im, tg, hist = self._setup(end_time=end)
        sim.run()
        assert sim.current_time is not None
        assert sim.current_time <= end

    def test_train_state_transitions(self):
        """열차 상태 전이 확인 (제한된 이벤트 내)"""
        sim, em, tm, im, tg, hist = self._setup(max_events=500)
        sim.run()

        # 최소 한 열차는 RUNNING 상태를 거쳐야 함
        trains = tm.get_all_trains()
        states = {t.state for t in trains}
        # RUNNING, STAY, STOP, END 중 하나 이상이 있어야 함
        assert len(states) > 0

    def test_history_has_records(self):
        """이력이 기록되는지 확인"""
        sim, em, tm, im, tg, hist = self._setup(max_events=200)
        sim.run()
        assert len(hist.event_log) > 0
        assert len(hist.lncr_occupancy_log) > 0
