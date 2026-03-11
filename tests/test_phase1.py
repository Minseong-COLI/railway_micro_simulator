"""Phase 1 검증: 데이터 모델 + EventManager"""

from datetime import datetime, timedelta

from src.models.event import Event
from src.models.train import Train, TrainSchedule, ScheduleStop
from src.models.infra import TrackCircuit, Station
from src.models.route import Route, RouteResult
from src.models.pit import PITEntry
from src.config import SimulationConfig
from src.core.event_manager import EventManager


class TestEventModel:
    def test_event_ordering_by_time(self):
        e1 = Event(time=datetime(2026, 3, 6, 6, 0, 0), knd="LNCR_END", trn_no="A0001", lncr_nm="TK1")
        e2 = Event(time=datetime(2026, 3, 6, 5, 0, 0), knd="LNCR_END", trn_no="A0002", lncr_nm="TK2")
        assert e2 < e1

    def test_event_same_time_fifo(self):
        t = datetime(2026, 3, 6, 6, 0, 0)
        e1 = Event(time=t, _seq=1, knd="LNCR_END", trn_no="A0001", lncr_nm="TK1")
        e2 = Event(time=t, _seq=2, knd="LNCR_END", trn_no="A0002", lncr_nm="TK2")
        assert e1 < e2


class TestTrainModel:
    def test_train_initial_state(self):
        t = Train(trn_no="A0001")
        assert t.state == "READY"
        assert t.lncr_nm is None
        assert t.occupied_lncrs == []

    def test_schedule_stop_lookup(self):
        sched = TrainSchedule(
            trn_no="A0001",
            start_lncr="E_T_0417J",
            end_stn_cd="014445",
            direction="DOWN",
            stops=[
                ScheduleStop(stn_cd="04", dwell_time=90.0),
                ScheduleStop(stn_cd="014445", dwell_time=0.0),
            ],
        )
        assert sched.is_stop_station("04") is True
        assert sched.is_stop_station("014445") is False
        assert sched.get_stop("99") is None


class TestInfraModel:
    def test_track_circuit_defaults(self):
        tc = TrackCircuit(lncr_nm="E_T_0403A", length=253.34, stn_cd="04")
        assert tc.state == "RELEASE"
        assert tc.occupied_by is None
        assert tc.is_rt_trigger is False

    def test_station(self):
        s = Station(stn_cd="04", stn_nm="광명", track_circuits=["E_T_0417J", "E_T_0417G"])
        assert len(s.track_circuits) == 2


class TestRouteModel:
    def test_route_result_permitted(self):
        r = Route(route_id="RT001", entry_lncr="TK1", exit_lncr="TK5", track_circuits=["TK2", "TK3", "TK4"])
        result = RouteResult(permitted=True, route=r, track_list=r.track_circuits)
        assert result.permitted
        assert len(result.track_list) == 3

    def test_route_result_denied(self):
        result = RouteResult(permitted=False, reason="전방 열차 존재")
        assert not result.permitted


class TestPITEntry:
    def test_pit_entry(self):
        entry = PITEntry(lncr_nm="E_T_0403A", next_up=["E_T_0157"], next_down=["E_T_0403B"])
        assert len(entry.next_up) == 1
        assert len(entry.next_down) == 1

    def test_pit_entry_divergence(self):
        entry = PITEntry(lncr_nm="E_T_0403B", next_down=["E_T_0415A", "E_T_0430C"])
        assert len(entry.next_down) == 2


class TestEventManager:
    def test_push_pop_ordering(self):
        em = EventManager()
        t1 = datetime(2026, 3, 6, 6, 0, 0)
        t2 = datetime(2026, 3, 6, 5, 30, 0)
        t3 = datetime(2026, 3, 6, 7, 0, 0)

        em.create_lncr_end(t1, "A0001", "TK1")
        em.create_lncr_end(t2, "A0002", "TK2")
        em.create_lncr_end(t3, "A0003", "TK3")

        assert em.size == 3
        e = em.pop()
        assert e.trn_no == "A0002"  # 가장 이른 시각
        e = em.pop()
        assert e.trn_no == "A0001"
        e = em.pop()
        assert e.trn_no == "A0003"
        assert em.is_empty()

    def test_same_time_fifo(self):
        em = EventManager()
        t = datetime(2026, 3, 6, 6, 0, 0)
        em.create_lncr_end(t, "A0001", "TK1")
        em.create_lncr_end(t, "A0002", "TK2")
        em.create_lncr_end(t, "A0003", "TK3")

        assert em.pop().trn_no == "A0001"
        assert em.pop().trn_no == "A0002"
        assert em.pop().trn_no == "A0003"

    def test_long_delay_check(self):
        em = EventManager()
        t = datetime(2026, 3, 6, 6, 0, 0)
        e = em.create_long_delay_check(t, "A0001", "TK1")
        assert e.knd == "LONG_DELAY_CHECK"
        assert em.size == 1

    def test_empty_pop_returns_none(self):
        em = EventManager()
        assert em.pop() is None


class TestSimulationConfig:
    def test_config_defaults(self):
        cfg = SimulationConfig(
            static_data_path="data/static",
            schedule_path="data/schedule/train_schedule.json",
        )
        assert cfg.long_delay_threshold == 300
        assert cfg.end_time is None
