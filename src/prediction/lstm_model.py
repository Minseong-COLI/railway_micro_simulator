"""LSTM 기반 궤도회로 통과시간 예측 모델.

prediction_model/v8/predictor.py의 TrainPredictor를 감싸서
시뮬레이터의 PredictionModel 인터페이스에 맞춘 어댑터.
"""
from __future__ import annotations

import os
import sys
from typing import Optional

from src.models.train import Train
from src.prediction.base import PredictionModel


class LSTMModel(PredictionModel):
    """LSTM 예측 모델 (TrainPredictor 어댑터)

    Args:
        weights_dir: prediction_model/v8/weights 디렉토리
        date_str: 시뮬레이션 날짜 "YYYY-MM-DD"
        device: "cpu" 또는 "cuda"
    """

    def __init__(
        self,
        weights_dir: str,
        date_str: str = "2025-03-06",
        device: str = "cpu",
    ):
        self.date_str = date_str
        self.device = device

        # prediction_model/v8을 임포트 경로에 추가
        v8_dir = os.path.dirname(weights_dir)
        if v8_dir not in sys.path:
            sys.path.insert(0, v8_dir)

        from predictor import TrainPredictor

        self._predictor = TrainPredictor(
            model_path=os.path.join(weights_dir, "model_v8.pt"),
            length_stats_path=os.path.join(weights_dir, "length_norm_stats.npz"),
            length_map_path=os.path.join(weights_dir, "length_map.json"),
            tc_metadata_path=os.path.join(weights_dir, "tc_metadata.json"),
            schedule_dir=os.path.join(weights_dir, "schedule_table"),
            circuit_vocab_path=os.path.join(weights_dir, "circuit_vocab.json"),
            stop_tc_map_path=os.path.join(weights_dir, "stop_tc_map.json"),
            device=device,
        )

        # 열차별 상태: {trn_no: {"history": [...], "sch_arrival_sec": int, "initialized": bool}}
        self._train_state: dict[str, dict] = {}

    def _ensure_train(self, train: Train) -> dict:
        """열차별 상태 초기화 (최초 1회)"""
        trn_no = train.trn_no
        if trn_no in self._train_state:
            return self._train_state[trn_no]

        # set_train: 스케줄 CSV 로드 (정차역/정차시간 설정)
        try:
            self._predictor.set_train(train_no=trn_no, date_str=self.date_str)
        except FileNotFoundError:
            # 스케줄 CSV 없는 열차 → 빈 상태로 초기화 (모델 예측은 동작하나 정차역 미감지)
            pass

        # 스케줄 종착시각 계산 (remain_sec 산출용)
        sch_arrival_sec = self._compute_arrival_sec(train)

        # 스케줄 첫 출발시각
        sch_departure_sec = self._compute_departure_sec(train)

        state = {
            "history": [],
            "sch_arrival_sec": sch_arrival_sec,
            "sch_departure_sec": sch_departure_sec,
            "initialized": False,
        }
        self._train_state[trn_no] = state
        return state

    def _compute_arrival_sec(self, train: Train) -> float:
        """스케줄 종착역 도착시각을 초 단위로 계산"""
        if train.schedule and train.schedule.stops:
            # 마지막 정차역의 arrival 사용
            for stop in reversed(train.schedule.stops):
                if stop.arrival:
                    return self._datetime_to_sec(stop.arrival)
        # 폴백: 마지막 stop의 departure
        if train.schedule and train.schedule.stops:
            last = train.schedule.stops[-1]
            if last.departure:
                return self._datetime_to_sec(last.departure)
            if last.arrival:
                return self._datetime_to_sec(last.arrival)
        return 57480.0  # 기본값 15:58:00

    def _compute_departure_sec(self, train: Train) -> float:
        """스케줄 첫 역 출발시각을 초 단위로 계산"""
        if train.schedule and train.schedule.stops:
            first = train.schedule.stops[0]
            if first.departure:
                return self._datetime_to_sec(first.departure)
            if first.arrival:
                return self._datetime_to_sec(first.arrival)
        return 19800.0  # 기본값 05:30:00

    @staticmethod
    def _datetime_to_sec(dt) -> float:
        """datetime → 하루 내 초"""
        return dt.hour * 3600 + dt.minute * 60 + dt.second

    @staticmethod
    def _sec_to_hms(sec: float) -> str:
        """초 → "HH:MM:SS" 문자열"""
        sec = max(0, sec)
        h = int(sec // 3600)
        m = int((sec % 3600) // 60)
        s = int(sec % 60)
        return f"{h:02d}:{m:02d}:{s:02d}"

    def predict_travel_time(
        self,
        train: Train,
        target_lncr: str,
        prev_lncr: Optional[str] = None,
        is_stopping: bool = False,
        target_time: Optional[datetime] = None,
        start_time: Optional[datetime] = None,
    ) -> float:
        """궤도회로 통과 시간 예측 (초)

        시뮬레이터가 열차의 새 궤도 진입 시마다 호출한다.
        내부적으로 history buffer를 관리하고 TrainPredictor.predict()를 호출한다.
        """
        state = self._ensure_train(train)
        sch_arr = state["sch_arrival_sec"]

        # 현재 시각 (초)
        if train.last_event_time:
            current_sec = self._datetime_to_sec(train.last_event_time)
        else:
            # 첫 이벤트: 스케줄 출발시각 사용
            current_sec = state["sch_departure_sec"]

        # history entry 추가
        time_str = self._sec_to_hms(current_sec)
        remain_sec = max(sch_arr - current_sec, 0.0)
        entry = (time_str, target_lncr, remain_sec)

        if not state["initialized"]:
            # 첫 궤도: 패딩 3개 + 실제 1개
            sch_dep = state["sch_departure_sec"]
            pad_time = self._sec_to_hms(sch_dep)
            pad_remain = max(sch_arr - sch_dep, 0.0)
            pad = (pad_time, target_lncr, pad_remain)
            state["history"] = [pad, pad, pad, entry]
            state["initialized"] = True
        else:
            state["history"].append(entry)

        # 최근 4개로 예측
        history_4 = state["history"][-4:]

        try:
            pred = self._predictor.predict(history_4, self.date_str)
        except Exception:
            # 모델 추론 실패 시 폴백: 길이 기반 추정
            pred = self._fallback_predict(target_lncr)

        return max(pred, 0.5)

    def _fallback_predict(self, lncr_nm: str) -> float:
        """모델 추론 실패 시 폴백: 길이 기반 60km/h 추정"""
        length = self._predictor._lookup_length(lncr_nm)
        speed_ms = 60.0 / 3.6  # 60km/h → m/s
        if length > 0:
            return length / speed_ms
        return 1.0
