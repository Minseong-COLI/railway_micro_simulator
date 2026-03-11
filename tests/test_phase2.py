"""Phase 2 검증: InfraManager + TrainManager + TrackCircuitGraph"""

import os

from src.runtime.infra_manager import InfraManager
from src.runtime.train_manager import TrainManager
from src.logic.track_circuit_graph import TrackCircuitGraph
from src.models.train import TrainSchedule, ScheduleStop

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC_PATH = os.path.join(BASE_DIR, "data", "static")
SCHEDULE_PATH = os.path.join(BASE_DIR, "data", "schedule", "train_schedule.json")


class TestInfraManager:
    def test_load_static_data(self):
        mgr = InfraManager()
        mgr.load_static_data(STATIC_PATH)
        assert mgr.track_circuit_count == 706
        assert mgr.station_count == 4

    def test_get_track_circuit(self):
        mgr = InfraManager()
        mgr.load_static_data(STATIC_PATH)
        tc = mgr.get_track_circuit("E_T_0417J")
        assert tc is not None
        assert tc.lncr_nm == "E_T_0417J"

    def test_get_nonexistent_track(self):
        mgr = InfraManager()
        mgr.load_static_data(STATIC_PATH)
        assert mgr.get_track_circuit("NONEXISTENT") is None

    def test_occupy_and_release_track(self):
        mgr = InfraManager()
        mgr.load_static_data(STATIC_PATH)
        lncr = "E_T_0417J"

        # 초기 상태
        tc = mgr.get_track_circuit(lncr)
        assert tc.state == "RELEASE"
        assert tc.occupied_by is None

        # 점유
        mgr.occupy_track(lncr, "A0001")
        assert tc.state == "OCCUPIED"
        assert tc.occupied_by == "A0001"

        # 해제
        mgr.release_track(lncr)
        assert tc.state == "RELEASE"
        assert tc.occupied_by is None

    def test_lock_and_unlock_track(self):
        mgr = InfraManager()
        mgr.load_static_data(STATIC_PATH)
        lncr = "E_T_0417J"
        tc = mgr.get_track_circuit(lncr)

        mgr.lock_track(lncr, "A0001")
        assert tc.locked_by == "A0001"

        mgr.unlock_track(lncr)
        assert tc.locked_by is None

    def test_get_station(self):
        mgr = InfraManager()
        mgr.load_static_data(STATIC_PATH)
        stn = mgr.get_station("04")
        assert stn is not None
        assert stn.stn_nm == "광명"

    def test_get_station_by_lncr(self):
        mgr = InfraManager()
        mgr.load_static_data(STATIC_PATH)
        # 고속선 역 궤도
        stn = mgr.get_station_by_lncr("E_T_0417J")
        assert stn is not None
        assert stn.stn_cd == "04"

    def test_is_route_trigger(self):
        mgr = InfraManager()
        mgr.load_static_data(STATIC_PATH)
        # 대부분 False, is_rt_trigger=True인 궤도가 있다면 확인
        assert isinstance(mgr.is_route_trigger("E_T_0417J"), bool)


class TestTrainManager:
    def test_create_train(self):
        tm = TrainManager()
        sched = TrainSchedule(trn_no="A0001", direction="DOWN")
        train = tm.create_train(sched)
        assert train.trn_no == "A0001"
        assert train.state == "READY"
        assert train.schedule is sched
        assert tm.train_count == 1

    def test_get_train(self):
        tm = TrainManager()
        sched = TrainSchedule(trn_no="A0001")
        tm.create_train(sched)
        t = tm.get_train("A0001")
        assert t is not None
        assert t.trn_no == "A0001"

    def test_get_nonexistent_train(self):
        tm = TrainManager()
        assert tm.get_train("NOEXIST") is None

    def test_get_all_trains(self):
        tm = TrainManager()
        for i in range(3):
            sched = TrainSchedule(trn_no=f"A000{i+1}")
            tm.create_train(sched)
        assert len(tm.get_all_trains()) == 3

    def test_get_trains_on_track(self):
        tm = TrainManager()
        sched = TrainSchedule(trn_no="A0001")
        train = tm.create_train(sched)
        train.occupied_lncrs = ["TK1", "TK2"]

        assert len(tm.get_trains_on_track("TK1")) == 1
        assert len(tm.get_trains_on_track("TK3")) == 0

    def test_load_schedules(self):
        tm = TrainManager()
        schedules = tm.load_schedules(SCHEDULE_PATH)
        assert len(schedules) == 68
        # 첫 번째 스케줄 검증
        s0 = schedules[0]
        assert s0.trn_no == "A0001"
        assert s0.direction == "DOWN"
        assert s0.start_lncr == "E_T_0417D"
        assert s0.end_stn_cd == "011668"
        assert len(s0.stops) > 0
        # 정차역 확인
        assert s0.is_stop_station("04") is True  # 광명 정차 (dwell_time > 0)

    def test_load_and_create_all(self):
        tm = TrainManager()
        schedules = tm.load_schedules(SCHEDULE_PATH)
        for s in schedules:
            tm.create_train(s)
        assert tm.train_count == 68


class TestTrackCircuitGraph:
    def test_load_pit(self):
        g = TrackCircuitGraph()
        g.load(os.path.join(STATIC_PATH, "pit_table.json"))
        assert g.entry_count == 706

    def test_get_next_single(self):
        """직선 구간에서 다음 궤도 조회"""
        g = TrackCircuitGraph()
        g.load(os.path.join(STATIC_PATH, "pit_table.json"))
        # E_T_0417J는 광명역 궤도, 다음 궤도가 있어야 함
        entry = g.get_entry("E_T_0417J")
        assert entry is not None
        # 하행 또는 상행 중 하나는 후보가 있어야 함
        has_next = len(entry.next_down) > 0 or len(entry.next_up) > 0
        assert has_next

    def test_divergence_detection(self):
        """분기점 감지"""
        g = TrackCircuitGraph()
        g.load(os.path.join(STATIC_PATH, "pit_table.json"))
        # 분기점이 하나 이상 존재하는지 확인
        divergence_count = 0
        for lncr_nm in list(g._pit.keys())[:200]:
            if g.is_divergence(lncr_nm, "DOWN") or g.is_divergence(lncr_nm, "UP"):
                divergence_count += 1
        assert divergence_count > 0

    def test_terminal_detection(self):
        """종단점 감지"""
        g = TrackCircuitGraph()
        g.load(os.path.join(STATIC_PATH, "pit_table.json"))
        # 종단점은 next_down/next_up이 비어있는 궤도
        terminal_count = sum(
            1 for lncr_nm in g._pit
            if g.is_terminal(lncr_nm, "DOWN") and g.is_terminal(lncr_nm, "UP")
        )
        # 완전 고립 종단은 적을 수 있지만, 한 방향만 종단인 궤도는 있어야 함
        one_dir_terminal = sum(
            1 for lncr_nm in g._pit
            if g.is_terminal(lncr_nm, "DOWN") or g.is_terminal(lncr_nm, "UP")
        )
        assert one_dir_terminal > 0

    def test_get_prev_lncrs(self):
        """역방향 조회"""
        g = TrackCircuitGraph()
        g.load(os.path.join(STATIC_PATH, "pit_table.json"))
        # E_T_0417J의 하행 next가 있다면, 그 궤도의 prev에 E_T_0417J가 있어야 함
        entry = g.get_entry("E_T_0417J")
        if entry and entry.next_down:
            next_lncr = entry.next_down[0]
            prevs = g.get_prev_lncrs(next_lncr, "DOWN")
            assert "E_T_0417J" in prevs

    def test_route_track_list_straight(self):
        """직선 구간 경로 탐색"""
        g = TrackCircuitGraph()
        g.load(os.path.join(STATIC_PATH, "pit_table.json"))
        # 직선 구간에서 연속 궤도 3개 이상 탐색 가능한지 확인
        # E_T_0417J부터 하행으로 따라가기
        entry = g.get_entry("E_T_0417J")
        if entry and len(entry.next_down) == 1:
            next1 = entry.next_down[0]
            path = g.get_route_track_list("E_T_0417J", next1, "DOWN")
            assert len(path) == 2
            assert path[0] == "E_T_0417J"
            assert path[1] == next1

    def test_get_next_returns_none_for_divergence(self):
        """분기점에서 get_next_lncr은 None 반환"""
        g = TrackCircuitGraph()
        g.load(os.path.join(STATIC_PATH, "pit_table.json"))
        for lncr_nm, entry in g._pit.items():
            if len(entry.next_down) >= 2:
                assert g.get_next_lncr(lncr_nm, "DOWN") is None
                break
