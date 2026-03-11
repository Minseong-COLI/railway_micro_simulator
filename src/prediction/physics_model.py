from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Optional, List, Dict

from src.prediction.base import PredictionModel

if TYPE_CHECKING:
    from src.models.train import Train
    from src.runtime.infra_manager import InfraManager


@dataclass
class PhysicsPoint:
    time: str  # ISO8601
    rel_dist: float  # m (cumulative distance within current TC)
    speed: float  # km/h
    mode: str  # powering, cruising, braking, dwell


class PhysicsModel(PredictionModel):
    """
    물리 기반 예측 모델 (Physics Engine)
    ETRI TMS 물리 기반 예측 가이드라인(DOC_05) 준수.
    """

    def __init__(
        self,
        infra_manager: InfraManager,
        max_speed_kmh: float = 300.0,
        a_trac: float = 3.5,  # km/h/s
        a_decel: float = 2.5,  # km/h/s
        weight_ton: float = 500.0,
        davis_a: float = 190.0,
        davis_b: float = 1.0,
        davis_c: float = 0.05,
    ):
        self.infra_mgr = infra_manager
        self.max_speed_kmh = max_speed_kmh
        self.a_trac = a_trac  # 최대 가속도 (km/h/s)
        self.a_decel = a_decel  # 최대 감속도 (km/h/s)
        self.weight_ton = weight_ton
        self.davis_a = davis_a
        self.davis_b = davis_b
        self.davis_c = davis_c

        # 열차별 상태 추적 {trn_no: (current_speed_kmh, last_points)}
        self._train_states: Dict[str, float] = {}
        # 시뮬레이션 중 생성된 물리 경로 저장소
        self.predicted_paths: Dict[str, List[PhysicsPoint]] = {}

    def predict_travel_time(
        self,
        train: Train,
        target_lncr: str,
        prev_lncr: Optional[str] = None,
        is_stopping: bool = False,
        target_time: Optional[datetime] = None,
        start_time: Optional[datetime] = None,
    ) -> float:
        """
        궤도회로 통과 시간 예측 및 물리 프로파일 생성.
        """
        tc = self.infra_mgr.get_track_circuit(target_lncr)
        if tc is None or tc.length <= 0:
            return 1.0

        current_v = self._train_states.get(train.trn_no, 0.0)
        base_time = start_time if start_time else (train.last_event_time or datetime.now())
        
        # 1Hz Forward Integration
        dt = 1.0  # seconds
        remaining_s = tc.length  # meters
        elapsed_t = 0.0
        cum_dist_in_tc = 0.0
        
        # 궤도별 속도 제한 (기본값 또는 궤도 설정값)
        v_limit_kmh = getattr(tc, "speed_limit", self.max_speed_kmh)
        
        # 보간용 포인트 리스트
        path_points: List[PhysicsPoint] = []
        
        # 초기 통과 거리는 이전의 누적 거리를 알아야 하지만, 
        # 여기서는 궤도 내 상대 거리(0 ~ tc.length)를 계산하고 나중에 Simulator에서 절대 거리로 변환함.
        # 라고 생각했으나 DOC_05는 절대 누적 거리를 요구함.
        # 시뮬레이터에서 절대 거리를 관리하므로 여기서는 경과 시간과 속도 프로파일을 생성하는 데 집중.

        v_ms = current_v / 3.6
        
        while remaining_s > 0:
            # 1. 저항 계산 (Davis)
            # R = A + Bv + Cv^2 (daN)
            v_kmh = v_ms * 3.6
            r_force = self.davis_a + self.davis_b * v_kmh + self.davis_c * (v_kmh**2)
            # a_resist = (R * 10) / m (m/s^2)
            a_resist = (r_force * 10.0) / (self.weight_ton * 1000.0)
            
            # 2. 가속도 결정
            mode = "cruising"
            a_set = 0.0
            
            # 목표 속도 계산 (Time constraint 고려)
            if target_time and (target_time - elapsed_t) > 0:
                v_req_ms = remaining_s / (target_time - elapsed_t)
            else:
                v_req_ms = v_limit_kmh / 3.6

            # 제동 거리 계산 (감속도 a_decel 사용, 단위 km/h/s -> m/s^2 conversion 필요)
            # a_decel_ms2 = (a_decel * 1000) / 3600
            a_decel_ms2 = self.a_decel / 3.6
            d_stop = (v_ms**2) / (2 * a_decel_ms2)
            
            if is_stopping and remaining_s <= d_stop:
                mode = "braking"
                a_set = -a_decel_ms2
            elif v_ms < v_req_ms and v_ms < (v_limit_kmh / 3.6):
                mode = "powering"
                # 가속도 제한 (정토크/정출력 특성 간략화)
                a_max_ms2 = self.a_trac / 3.6
                a_set = a_max_ms2 - a_resist
            else:
                mode = "cruising"
                a_set = -a_resist # 저항만큼 감속하거나 등속 유지

            # 3. 상태 업데이트 (Euler Integration)
            # s = v*dt + 0.5*a*dt^2
            ds = v_ms * dt + 0.5 * a_set * (dt**2)
            # v = v + a*dt
            v_ms_next = v_ms + a_set * dt
            
            if v_ms_next < 0:
                v_ms_next = 0
                ds = 0.5 * (v_ms**2) / abs(a_set) if a_set < 0 else 0
                # 정지 상태에서 ds가 남았다면 dt 조정 필요하지만 1Hz이므로 근사
            
            if ds > remaining_s:
                # 궤도 끝 도달
                fraction = remaining_s / ds
                actual_dt = dt * fraction
                v_ms_next = v_ms + a_set * actual_dt
                ds = remaining_s
                dt = actual_dt

            remaining_s -= ds
            cum_dist_in_tc += ds
            elapsed_t += dt
            v_ms = v_ms_next
            
            path_points.append(PhysicsPoint(
                time=(base_time + timedelta(seconds=elapsed_t)).isoformat(),
                rel_dist=cum_dist_in_tc,
                speed=v_ms * 3.6,
                mode=mode if ds > 0 else "dwell"
            ))
            
            if ds == 0 and v_ms == 0 and is_stopping:
                break

        # 최종 속도 저장
        self._train_states[train.trn_no] = v_ms * 3.6
        
        # 생성된 포인트들을 임시 저장 (Simulator가 가져가서 History에 기록할 수 있게 함)
        # PredictionModel 인터페이스는 float만 반환하므로, 객체 내부 상태에 side-effect로 저장하거나
        # 별도의 getter를 제공해야 함.
        self.last_profile = path_points
        
        return elapsed_t
