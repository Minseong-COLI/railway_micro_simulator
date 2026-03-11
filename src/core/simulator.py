from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from src.config import SimulationConfig
from src.core.event_manager import EventManager
from src.history.simulation_history import SimulationHistory
from src.logic.track_circuit_graph import TrackCircuitGraph
from src.models.event import Event
from src.models.incident import Incident
from src.models.train import Train
from src.prediction.base import PredictionModel
from src.logic.schedule_follower import ScheduleFollower
from src.runtime.infra_manager import InfraManager
from src.runtime.train_manager import TrainManager


class Simulator:
    """이산사건 시뮬레이션 메인 루프"""

    def __init__(
        self,
        config: SimulationConfig,
        event_manager: EventManager,
        train_manager: TrainManager,
        infra_manager: InfraManager,
        track_graph: TrackCircuitGraph,
        prediction_model: PredictionModel,
        history: SimulationHistory,
        route_decision=None,
    ):
        self.config = config
        self.event_mgr = event_manager
        self.train_mgr = train_manager
        self.infra_mgr = infra_manager
        self.track_graph = track_graph
        self.pred_model = prediction_model
        self.history = history
        self.route_dec = route_decision
        self.sch_follower = ScheduleFollower(self.infra_mgr)
        self.current_time: Optional[datetime] = None
        self._event_count: int = 0
        # 이례상황 관리
        self._incidents: dict[str, Incident] = {}  # id → Incident
        self._active_speed_restricts: dict[str, float] = {}  # lncr_nm → speed_factor

    def register_incidents(self, incidents: list[Incident]) -> None:
        """이례상황 등록 및 이벤트 시딩"""
        for inc in incidents:
            self._incidents[inc.id] = inc
            self.event_mgr.create_incident_start(inc.trigger_time, inc.id)
            self.event_mgr.create_incident_end(inc.end_time, inc.id)

    def run(self) -> None:
        """시뮬레이션 메인 루프"""
        while not self.event_mgr.is_empty():
            event = self.event_mgr.pop()

            if self.config.end_time and event.time > self.config.end_time:
                break
            if self.config.max_events and self._event_count >= self.config.max_events:
                break

            self.current_time = event.time
            self.evt_step(event)
            self._event_count += 1

    def evt_step(self, event: Event) -> None:
        """단일 이벤트 처리 디스패치"""
        if event.knd == "LNCR_END":
            self.handle_lncr_end(event)
        elif event.knd == "LONG_DELAY_CHECK":
            self.handle_long_delay_check(event)
        elif event.knd == "INCIDENT_START":
            self.handle_incident_start(event)
        elif event.knd == "INCIDENT_END":
            self.handle_incident_end(event)

    def handle_lncr_end(self, event: Event) -> None:
        """궤도회로종단도달 이벤트 처리"""
        train = self.train_mgr.get_train(event.trn_no)
        if train is None or train.state == "END":
            return

        current_lncr = event.lncr_nm

        # 비상정차 중인 열차 → 이벤트 무시 (INCIDENT_END에서 재개)
        if train.incident_until and event.time < train.incident_until:
            return

        # stale 이벤트 무시 (이미 다른 궤도로 이동한 경우)
        if train.lncr_nm is not None and train.lncr_nm != current_lncr:
            return

        # STAY 재시도 (기록/진로판단 건너뜀)
        if train.state == "STAY":
            self._handle_stay_retry(train, event)
            return

        # 0) STOP 출발 기록 (정차 후 다시 출발하는 시점)
        is_terminal_stop = False
        if train.state == "STOP":
            tc_obj = self.infra_mgr.get_track_circuit(current_lncr)
            if tc_obj:
                self.history.record_departure(
                    train.trn_no, tc_obj.stn_cd, event.time)
                self.history.record_stop_event(
                    train.trn_no, current_lncr, event.time, "END")
                if tc_obj.stn_cd == train.schedule.end_stn_cd:
                    is_terminal_stop = True

        # 1) 이력 기록
        self.history.record_lncr_pass(event)

        # 1.5) 종착역 정차 후 → END (이력 기록 후, 역 구내 진행 없이 즉시)
        if is_terminal_stop:
            self._transition_to_end(train, event, current_lncr)
            return

        # 2) 진로판단 (큐가 비어있을 때만 — 사전계산 경로가 있으면 스킵)
        if self.route_dec and self.infra_mgr.is_route_trigger(current_lncr):
            if not train.next_lncr_queue:
                route_result = self.route_dec.get_route(train, current_lncr)
                if not route_result.permitted:
                    self._transition_to_stay(train, event)
                    return
                if route_result.track_list:
                    train.next_lncr_queue.extend(route_result.track_list)

        # 3) 다음 궤도 (peek - 큐 소비 없이)
        next_lncr = self._peek_next_lncr(train, current_lncr)

        if next_lncr is None:
            # PIT 종단 도달 → END (시뮬레이션 영역 끝)
            self._transition_to_end(train, event, current_lncr)
            return

        # 4) 전방 궤도 존재/점유 체크
        next_tc = self.infra_mgr.get_track_circuit(next_lncr)
        if next_tc is None:
            # 시뮬레이션 영역 밖 → STAY
            self._transition_to_stay(train, event)
            return
        if next_tc.state == "OCCUPIED":
            self._transition_to_stay(train, event)
            return

        # 5) 큐 소비 (진행 확정)
        self._consume_next_lncr(train)

        # 6) 역 정차 판단 (종착역도 동일하게 정차 처리 → 큐 소진 후 자연 END)
        stn_cd = next_tc.stn_cd if next_tc else None

        if stn_cd and self._should_stop_at(train, stn_cd, next_lncr):
            self._transition_to_stop(train, event, next_lncr, stn_cd)
        else:
            self._transition_to_running(train, event, next_lncr)

    def _handle_stay_retry(self, train: Train, event: Event) -> None:
        """STAY 열차의 재시도 처리 (전방 궤도 해제 후)"""
        current_lncr = event.lncr_nm

        # 진로 트리거에서 STAY된 경우 진로판단 재시도 (큐가 비어있을 때만)
        if self.route_dec and self.infra_mgr.is_route_trigger(current_lncr):
            if not train.next_lncr_queue:
                route_result = self.route_dec.get_route(train, current_lncr)
                if not route_result.permitted:
                    return  # 여전히 불가
                if route_result.track_list:
                    train.next_lncr_queue.extend(route_result.track_list)

        next_lncr = self._peek_next_lncr(train, current_lncr)
        if next_lncr is None:
            return  # 종단 - 변화 없음

        next_tc = self.infra_mgr.get_track_circuit(next_lncr)
        if next_tc is None or next_tc.state == "OCCUPIED":
            return  # 여전히 차단

        # STAY 종료 기록 (TG 수평선용)
        self.history.record_stay(
            train.trn_no, train.lncr_nm or current_lncr, event.time, "END"
        )

        # 진행 가능 → 큐 소비
        self._consume_next_lncr(train)

        stn_cd = next_tc.stn_cd
        if stn_cd and self._should_stop_at(train, stn_cd, next_lncr):
            self._transition_to_stop(train, event, next_lncr, stn_cd)
        else:
            self._transition_to_running(train, event, next_lncr)

    def handle_long_delay_check(self, event: Event) -> None:
        """장시간지연검사 이벤트 처리"""
        train = self.train_mgr.get_train(event.trn_no)
        if train is None:
            return
        if train.state in ("STAY", "STOP") and train.lncr_nm == event.lncr_nm:
            self.history.record_long_delay_alarm(event, train)

    # --- 이례상황 핸들러 ---

    def handle_incident_start(self, event: Event) -> None:
        """이례상황 시작 처리"""
        inc_id = event.attrs.get("incident_id")
        inc = self._incidents.get(inc_id)
        if not inc:
            return

        if inc.type == "EMERGENCY_STOP":
            self._start_emergency_stop(inc, event.time)
        elif inc.type == "TC_FAULT":
            self._start_tc_fault(inc, event.time)
        elif inc.type == "SPEED_RESTRICT":
            self._start_speed_restrict(inc, event.time)

        self.history.record_incident(
            event.time, inc.id, inc.type, "START", inc.description,
        )

    def handle_incident_end(self, event: Event) -> None:
        """이례상황 종료 처리"""
        inc_id = event.attrs.get("incident_id")
        inc = self._incidents.get(inc_id)
        if not inc:
            return

        if inc.type == "EMERGENCY_STOP":
            self._end_emergency_stop(inc, event.time)
        elif inc.type == "TC_FAULT":
            self._end_tc_fault(inc, event.time)
        elif inc.type == "SPEED_RESTRICT":
            self._end_speed_restrict(inc, event.time)

        self.history.record_incident(
            event.time, inc.id, inc.type, "END", inc.description,
        )

    def _start_emergency_stop(self, inc: Incident, time: datetime) -> None:
        """비상정차 시작: 열차를 현재 위치에서 강제 정지"""
        train = self.train_mgr.get_train(inc.target_train)
        if not train or train.state == "END":
            return
        train.incident_until = inc.end_time
        train.state = "STAY"
        train.stay_since = time

        # STAY 시작 기록 (TG 수평선용)
        if train.lncr_nm:
            self.history.record_stay(train.trn_no, train.lncr_nm, time, "START")

    def _end_emergency_stop(self, inc: Incident, time: datetime) -> None:
        """비상정차 종료: 열차 운행 재개"""
        train = self.train_mgr.get_train(inc.target_train)
        if not train or train.state == "END":
            return
        train.incident_until = None
        # 현재 위치에서 LNCR_END 이벤트 재예약 → 정상 흐름 복귀
        if train.lncr_nm:
            self.event_mgr.create_lncr_end(
                time=time,
                trn_no=train.trn_no,
                lncr_nm=train.lncr_nm,
            )

    def _start_tc_fault(self, inc: Incident, time: datetime) -> None:
        """궤도회로 장애 시작: TC를 FAULT 상태로 차단"""
        if inc.target_tc:
            self.infra_mgr.fault_track(inc.target_tc)

    def _end_tc_fault(self, inc: Incident, time: datetime) -> None:
        """궤도회로 장애 종료: TC 해제 + STAY 열차 깨우기"""
        if inc.target_tc:
            self.infra_mgr.clear_fault(inc.target_tc)
            self._wake_stay_trains([inc.target_tc], time)

    def _start_speed_restrict(self, inc: Incident, time: datetime) -> None:
        """서행 시작: 영향 TC에 속도 배율 적용"""
        for tc_name in inc.target_tcs:
            self._active_speed_restricts[tc_name] = inc.speed_factor

    def _end_speed_restrict(self, inc: Incident, time: datetime) -> None:
        """서행 종료: 속도 배율 해제"""
        for tc_name in inc.target_tcs:
            self._active_speed_restricts.pop(tc_name, None)

    # --- 다음 궤도 결정 ---

    def _peek_next_lncr(self, train: Train, current_lncr: str) -> Optional[str]:
        """다음 궤도 미리보기 (큐 소비 없이)"""
        if train.next_lncr_queue:
            return train.next_lncr_queue[0]

        direction = train.schedule.direction if train.schedule else "DOWN"
        next_lncr = self.track_graph.get_next_lncr(current_lncr, direction)
        if next_lncr is not None:
            return next_lncr

        # 분기점: 첫 번째 후보 사용 (폴백)
        candidates = self.track_graph.get_next_candidates(current_lncr, direction)
        return candidates[0] if candidates else None

    def _consume_next_lncr(self, train: Train) -> None:
        """큐에서 다음 궤도 소비 (진행 확정 후 호출)"""
        if train.next_lncr_queue:
            train.next_lncr_queue.popleft()

    # --- 상태 전이 ---

    def _transition_to_running(self, train: Train, event: Event, next_lncr: str) -> None:
        train.state = "RUNNING"
        train.stay_since = None

        # 후미 궤도 해제 (열차 길이 기반)
        released = self._release_tail_tracks(train, event.time)

        # 다음 궤도 점유
        self.infra_mgr.occupy_track(next_lncr, train.trn_no)
        self.history.record_lncr_occupy(event.time, next_lncr, train.trn_no)
        train.occupied_lncrs.append(next_lncr)
        train.lncr_nm = next_lncr

        # 해제된 궤도 뒤쪽 STAY 열차 깨우기
        self._wake_stay_trains(released, event.time)

        # 통과 시간 예측 + 다음 이벤트 예약
        target_time = self.sch_follower.get_target_time(train, next_lncr, event.time)
        travel_time = self.pred_model.predict_travel_time(train, next_lncr, event.lncr_nm, target_time=target_time, start_time=event.time)

        # 물리 프로파일 기록
        if hasattr(self.pred_model, "last_profile"):
            profile_pts = []
            for pt in self.pred_model.last_profile:
                profile_pts.append({
                    "time": pt.time,
                    "lncr_nm": next_lncr,
                    "rel_dist": pt.rel_dist,
                    "speed": pt.speed,
                    "mode": pt.mode
                })
            self.history.record_predicted_path(train.trn_no, profile_pts)

        # 서행 제한 적용
        if next_lncr in self._active_speed_restricts:
            factor = self._active_speed_restricts[next_lncr]
            travel_time = travel_time / factor  # factor=0.5 → 2배 시간

        # 궤도 단위 스케줄 제약 적용
        arrival_time = event.time + timedelta(seconds=travel_time)
        if target_time is not None:
            scheduled_time = event.time + timedelta(seconds=target_time)
            if arrival_time < scheduled_time:
                arrival_time = scheduled_time
        self.event_mgr.create_lncr_end(
            time=arrival_time,
            trn_no=train.trn_no,
            lncr_nm=next_lncr,
        )
        train.last_event_time = event.time

    def _transition_to_stop(self, train: Train, event: Event, next_lncr: str, stn_cd: str) -> None:
        train.state = "STOP"
        train.stopped_stations.add(stn_cd)

        # 후미 궤도 해제 (진입 시점)
        released = self._release_tail_tracks(train, event.time)

        # 다음 궤도 점유 (진입 시점)
        self.infra_mgr.occupy_track(next_lncr, train.trn_no)
        self.history.record_lncr_occupy(event.time, next_lncr, train.trn_no)
        train.occupied_lncrs.append(next_lncr)
        train.lncr_nm = next_lncr

        # 해제된 궤도 뒤쪽 STAY 열차 깨우기
        self._wake_stay_trains(released, event.time)

        # 1) 물리 모델을 이용한 궤도 통과(진입~정차) 시간 계산
        target_time = self.sch_follower.get_target_time(train, next_lncr, event.time)
        travel_time = self.pred_model.predict_travel_time(train, next_lncr, event.lncr_nm, is_stopping=True, target_time=target_time, start_time=event.time)
        
        # 물리 프로파일 기록
        if hasattr(self.pred_model, "last_profile"):
            profile_pts = []
            for pt in self.pred_model.last_profile:
                profile_pts.append({
                    "time": pt.time,
                    "lncr_nm": next_lncr,
                    "rel_dist": pt.rel_dist,
                    "speed": pt.speed,
                    "mode": pt.mode
                })
            self.history.record_predicted_path(train.trn_no, profile_pts)

        sim_arrival_time = event.time + timedelta(seconds=travel_time)

        # 2) 도착 시각 제약 (조기 도착 방지 - DOC_03 확장 적용)
        arrival_time = sim_arrival_time
        if target_time is not None:
            scheduled_time = event.time + timedelta(seconds=target_time)
            if arrival_time < scheduled_time:
                arrival_time = scheduled_time
        stop = train.schedule.get_stop(stn_cd) if train.schedule else None
        if stop and stop.arrival and arrival_time < stop.arrival:
            arrival_time = stop.arrival

        # 정차 기록 (보정된 도착 시각으로 기록)
        self.history.record_stop(train, stn_cd, arrival_time)
        self.history.record_stop_event(train.trn_no, next_lncr, arrival_time, "START")
        train.stay_since = arrival_time

        # 3) 출발 시각 제약 (DOC_03)
        dwell = self._get_dwell_time(train, stn_cd)
        departure_time = arrival_time + timedelta(seconds=dwell)

        if stop and stop.departure and departure_time < stop.departure:
            departure_time = stop.departure

        # 정차 후 출발 이벤트 예약
        self.event_mgr.create_lncr_end(
            time=departure_time,
            trn_no=train.trn_no,
            lncr_nm=next_lncr,
        )

        # 장시간지연검사 예약 (도착 시점부터 기준 시간 측정)
        self.event_mgr.create_long_delay_check(
            time=arrival_time + timedelta(seconds=self.config.long_delay_threshold),
            trn_no=train.trn_no,
            lncr_nm=next_lncr,
        )
        train.last_event_time = event.time

    def _transition_to_stay(self, train: Train, event: Event) -> None:
        train.state = "STAY"
        train.stay_since = event.time

        # 초기 진입 전 차단 시 lncr_nm 설정 (wake-up 대상이 되도록)
        if train.lncr_nm is None:
            train.lncr_nm = event.lncr_nm

        # STAY 시작 기록 (TG 수평선용)
        self.history.record_stay(
            train.trn_no, train.lncr_nm or event.lncr_nm, event.time, "START"
        )

        # 장시간지연검사 예약
        self.event_mgr.create_long_delay_check(
            time=event.time + timedelta(seconds=self.config.long_delay_threshold),
            trn_no=train.trn_no,
            lncr_nm=train.lncr_nm or event.lncr_nm,
        )

    def _transition_to_end(self, train: Train, event: Event, next_lncr: str) -> None:
        train.state = "END"

        # 모든 점유 궤도 해제
        released = list(train.occupied_lncrs)
        for lncr in train.occupied_lncrs:
            self.infra_mgr.release_track(lncr)
            self.history.record_lncr_release(event.time, lncr)
        train.occupied_lncrs.clear()

        self.history.record_train_end(train, event.time)

        # 해제된 궤도 뒤쪽 STAY 열차 깨우기
        self._wake_stay_trains(released, event.time)

    # --- 궤도 해제 ---

    def _release_tail_tracks(self, train: Train, time: datetime) -> list[str]:
        """열차 길이 기반 후미 궤도 해제

        선두(리스트 끝)부터 역순으로 누적 길이 계산,
        열차 길이 이상 확보되면 그 앞쪽 궤도를 해제한다.
        """
        if not train.occupied_lncrs:
            return []

        cum_length = 0.0
        keep_idx = 0

        for i in range(len(train.occupied_lncrs) - 1, -1, -1):
            tc = self.infra_mgr.get_track_circuit(train.occupied_lncrs[i])
            cum_length += tc.length if tc else 0.0
            if cum_length >= train.train_length:
                keep_idx = i
                break
        else:
            # 전체 길이 < 열차 길이 → 모두 유지
            return []

        to_release = train.occupied_lncrs[:keep_idx]
        train.occupied_lncrs = train.occupied_lncrs[keep_idx:]

        for lncr in to_release:
            self.infra_mgr.release_track(lncr)
            self.history.record_lncr_release(time, lncr)

        return to_release

    # --- STAY 깨우기 ---

    def _wake_stay_trains(self, released_lncrs: list[str], time: datetime) -> None:
        """해제된 궤도들 뒤쪽의 STAY 열차 깨우기"""
        if not released_lncrs:
            return

        released_set = set(released_lncrs)

        for train in self.train_mgr.get_all_trains():
            if train.state != "STAY" or train.lncr_nm is None:
                continue

            next_lncr = self._peek_next_lncr(train, train.lncr_nm)
            if next_lncr and next_lncr in released_set:
                self.event_mgr.create_lncr_end(
                    time=time,
                    trn_no=train.trn_no,
                    lncr_nm=train.lncr_nm,
                )

    # --- 헬퍼 ---

    def _should_stop_at(self, train: Train, stn_cd: str,
                         next_lncr: str = None) -> bool:
        """해당 역에서 정차해야 하는지 (역당 1회, stop TC에서만)"""
        if train.schedule is None:
            return False
        if stn_cd in train.stopped_stations:
            return False
        if not train.schedule.is_stop_station(stn_cd):
            return False
        # stop TC 데이터가 없으면 stn_cd만으로 판단 (기존 동작)
        if not self.infra_mgr.has_stop_tc_data:
            return True
        # stop TC 데이터가 있으면 해당 TC가 stop TC일 때만 정차
        if next_lncr:
            tc = self.infra_mgr.get_track_circuit(next_lncr)
            if tc:
                return tc.is_stop_tc
        return True

    def _get_dwell_time(self, train: Train, stn_cd: str) -> float:
        """역 정차 시간 (초)"""
        if train.schedule:
            stop = train.schedule.get_stop(stn_cd)
            if stop is not None:
                return stop.dwell_time
        return 60.0  # 기본 1분

    @property
    def event_count(self) -> int:
        return self._event_count
