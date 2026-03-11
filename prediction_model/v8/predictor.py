"""
열차 궤도회로 통과시간 예측 모듈.

nn.Embedding 기반 궤도회로 인코딩 + LSTM 절대 예측 모델.
set_train()으로 열차별 스케줄 초기화 후 predict()로 추론합니다.

사용법:
    from predictor import TrainPredictor

    predictor = TrainPredictor(
        model_path="weights/model_v8.pt",
        length_stats_path="weights/length_norm_stats.npz",
        length_map_path="weights/length_map.json",
        tc_metadata_path="weights/tc_metadata.json",
        schedule_dir="weights/schedule_table",
        circuit_vocab_path="weights/circuit_vocab.json",
        stop_tc_map_path="weights/stop_tc_map.json",
    )

    predictor.set_train(train_no="A0033", date_str="2025-03-06")

    history = [
        ("10:30:00", "E_T_0402",  5400.0),
        ("10:30:45", "E_T_0403A", 5355.0),
        ("10:31:20", "E_T_0403B", 5320.0),
        ("10:31:35", "E_T_0406A", 5305.0),
    ]
    pred_sec = predictor.predict(history, date_str="2025-03-06")
"""

import csv
import json
import os
import re
from datetime import datetime

import numpy as np
import torch
import torch.nn as nn


# ============================================================
# 1. 모델 정의
# ============================================================

class _EmbeddingNet(nn.Module):
    """x_dnn (9차원) 인코더."""

    def __init__(self, indim=9, obsdim=8):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(indim, 16),
            nn.PReLU(),
            nn.Linear(16, obsdim),
            nn.PReLU(),
        )
        for m in self.modules():
            if isinstance(m, nn.Linear):
                nn.init.xavier_normal_(m.weight)

    def forward(self, x):
        return self.net(x.view(len(x), -1))


class _DecoderAbsolute(nn.Module):
    """단일 출력: 절대 소요시간 (Softplus, >= 0)."""

    def __init__(self, indim=40):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(indim, 36), nn.PReLU(),
            nn.Linear(36, 12), nn.PReLU(),
            nn.Linear(12, 4), nn.PReLU(),
            nn.Linear(4, 1), nn.Softplus(),
        )
        for m in self.modules():
            if isinstance(m, nn.Linear):
                nn.init.xavier_normal_(m.weight)

    def forward(self, x):
        return self.net(x.view(len(x), -1))


class _InferenceNetV8(nn.Module):
    """nn.Embedding + LSTM 절대 예측 모델 — 출력 (B, 1).

    입력:
        x_dnn           (batch, 9)   -- 요일 one-hot(7) + 공휴일(1) + 비공휴일(1)
        x_cont          (batch, 4, 27) -- 연속 피처
        circuit_indices (batch, 4)   -- 궤도회로 vocab 인덱스
    출력:
        (batch, 1) -- 절대 소요시간 (초)
    """

    def __init__(self, vocab_size=2659, embed_dim=16,
                 cont_dim=27, lstm_hidden=32):
        super().__init__()
        self.vocab_size = vocab_size
        self.embed_dim = embed_dim
        self.cont_dim = cont_dim
        self.lstm_hidden = lstm_hidden

        self.circuit_embedding = nn.Embedding(
            vocab_size, embed_dim, padding_idx=0)
        self.encoder = _EmbeddingNet(indim=9, obsdim=8)
        self.lstm = nn.LSTM(
            input_size=cont_dim + embed_dim,
            hidden_size=lstm_hidden,
            num_layers=1,
            batch_first=True,
        )
        self.decoder = _DecoderAbsolute(indim=8 + lstm_hidden)

    def forward(self, x_dnn, x_cont, circuit_indices):
        B = len(x_dnn)
        latent = self.encoder(x_dnn)                          # (B, 8)
        emb = self.circuit_embedding(circuit_indices)          # (B, 4, embed_dim)
        lstm_in = torch.cat([x_cont, emb], dim=2)             # (B, 4, cont+emb)
        _, (h_n, _) = self.lstm(lstm_in)
        combined = torch.cat((latent, h_n[-1]), dim=1)         # (B, 8+hidden)
        return self.decoder(combined)                           # (B, 1)


# ============================================================
# 2. 전처리 함수
# ============================================================

_PREFIX_PATTERN = re.compile(r"^(?:[A-Z0-9]+_)?TK_|^E_T_")


def strip_circuit_prefix(circuit_id: str) -> str:
    """궤도회로 ID에서 접두사(E_T_, TK_, *_TK_)를 제거한 순수 ID 반환."""
    m = _PREFIX_PATTERN.match(circuit_id)
    if m:
        return circuit_id[m.end():]
    return circuit_id


def encode_time(time_str: str) -> np.ndarray:
    """시각 "HH:MM:SS" -> 6차원 sin/cos 인코딩."""
    parts = time_str.split(":")
    h, m, s = int(parts[0]), int(parts[1]), int(parts[2])
    feat = np.zeros(6, dtype=np.float32)
    feat[0] = np.sin(2 * np.pi * h / 24)
    feat[1] = np.cos(2 * np.pi * h / 24)
    feat[2] = np.sin(2 * np.pi * m / 60)
    feat[3] = np.cos(2 * np.pi * m / 60)
    feat[4] = np.sin(2 * np.pi * s / 60)
    feat[5] = np.cos(2 * np.pi * s / 60)
    return feat


def encode_station_code(circuit_id: str) -> np.ndarray:
    """궤도회로 ID에서 역코드 추출 -> 6차원 인코딩."""
    if "_TK_" in circuit_id:
        stn_cd = circuit_id.split("_TK_")[0]
    else:
        stn_cd = "000000"
    stn_cd = stn_cd.zfill(6)[:6]
    return np.array([ord(ch) / 90.0 for ch in stn_cd], dtype=np.float32)


def encode_line_type(circuit_id: str) -> float:
    """노선 타입: E_T_ 접두사 = 0.0 (본선), 그 외 = 1.0."""
    return 0.0 if circuit_id.startswith("E_T_") else 1.0


_FUZZY_MEANS = [-7200, -5400, -3600, -1800, 0, 1800, 3600, 5400, 7200]
_FUZZY_SIGMA = 900


def encode_remaining_time(remain_sec: float) -> np.ndarray:
    """잔여시간(초) -> 9차원 가우시안 퍼지 멤버십 벡터."""
    result = np.zeros(9, dtype=np.float32)
    for i, mean in enumerate(_FUZZY_MEANS):
        result[i] = np.exp(-0.5 * ((remain_sec - mean) / _FUZZY_SIGMA) ** 2)
    return result


def encode_weekday_holiday(weekday: int, is_holiday: bool) -> np.ndarray:
    """요일/공휴일 -> 9차원 벡터."""
    result = np.zeros(9, dtype=np.float32)
    result[weekday] = 1.0
    if is_holiday:
        result[7] = 1.0
    else:
        result[8] = 1.0
    return result


def encode_track_length(length_m: float, mean: float, std: float) -> float:
    """궤도회로 길이 -> z-score 정규화."""
    if length_m <= 0 or std <= 0:
        return 0.0
    return (length_m - mean) / std


def circuit_id_to_index(circuit_id: str, vocab: dict) -> int:
    """궤도회로 ID -> vocab 정수 인덱스. 미등록 시 <UNK>=1."""
    if circuit_id in vocab:
        return vocab[circuit_id]
    return vocab.get("<UNK>", 1)


# ============================================================
# 3. 궤도회로 타입/정차역 인코딩
# ============================================================

_CONT_DIM = 27


def get_station_for_circuit(circuit_id: str, tc_meta: dict) -> str:
    """궤도회로 ID에서 역명 조회. 없으면 빈 문자열."""
    meta = tc_meta.get(circuit_id, {})
    return meta.get("station", "")


def encode_circuit_type(circuit_id: str, tc_meta: dict) -> np.ndarray:
    """궤도회로 유형 -> 3차원 one-hot [PLATFORM, BOUNDARY, INTERSTATION]."""
    meta = tc_meta.get(circuit_id, {})
    ct = meta.get("type", "INTERSTATION")
    result = np.zeros(3, dtype=np.float32)
    if ct == "PLATFORM":
        result[0] = 1.0
    elif ct == "BOUNDARY":
        result[1] = 1.0
    else:
        result[2] = 1.0
    return result


def encode_is_scheduled_stop(circuit_id: str, stop_tc_map: dict,
                             stop_station_names: set) -> float:
    """정차 궤도회로이면 1.0, 아니면 0.0.

    master_tc_stop 기반: circuit_id가 stop_tc_map에 있고,
    해당 역이 이 열차의 정차역이면 1.0.
    """
    station = stop_tc_map.get(circuit_id)
    if station is None:
        return 0.0
    return 1.0 if station in stop_station_names else 0.0


# ============================================================
# 4. 스케줄 로더
# ============================================================

def _time_to_sec(time_str: str) -> int:
    parts = time_str.strip().split(":")
    return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])


def _find_schedule_dir(schedule_dir: str, date_str: str) -> str:
    """날짜에 가장 가까운(이전) 스케줄 폴더 탐색."""
    target = int(date_str.replace("-", ""))
    candidates = []
    for name in os.listdir(schedule_dir):
        if name.isdigit() and len(name) == 8:
            candidates.append(int(name))
    if not candidates:
        raise FileNotFoundError(f"스케줄 폴더 없음: {schedule_dir}")
    candidates.sort()
    best = candidates[0]
    for c in candidates:
        if c <= target:
            best = c
    return os.path.join(schedule_dir, str(best), "경부선")


def _parse_schedule_csv(path: str) -> dict:
    stations = []
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            arrival = row.get("도착", "").strip()
            departure = row.get("출발", "").strip()
            station_name = row.get("역명", "").strip()
            stations.append({
                "name": station_name,
                "arrival": arrival if arrival else None,
                "departure": departure if departure else None,
            })

    first_dep = None
    for s in stations:
        if s["departure"]:
            first_dep = _time_to_sec(s["departure"])
            break

    last_arr = None
    for s in reversed(stations):
        if s["arrival"]:
            last_arr = _time_to_sec(s["arrival"])
            break

    if first_dep is None or last_arr is None:
        raise ValueError(f"스케줄 파싱 실패: {path}")

    return {
        "first_departure_sec": first_dep,
        "last_arrival_sec": last_arr,
        "stations": stations,
    }


def _load_schedule(schedule_dir: str, train_no: str,
                   date_str: str) -> dict:
    sch_dir = _find_schedule_dir(schedule_dir, date_str)
    fname = train_no.lower() + ".csv"
    for direction in ["하행", "상행"]:
        path = os.path.join(sch_dir, direction, fname)
        if os.path.exists(path):
            sch = _parse_schedule_csv(path)
            sch["direction"] = direction
            return sch
    raise FileNotFoundError(
        f"스케줄 파일 없음: {train_no} in {sch_dir}")


def _build_train_stop_info(schedule: dict) -> tuple:
    """정차역 정보 추출. Returns (stop_station_names, dwell_map)."""
    stop_station_names = set()
    dwell_map = {}
    for s in schedule["stations"]:
        if s["arrival"] and s["departure"]:
            name = s["name"]
            arr_sec = _time_to_sec(s["arrival"])
            dep_sec = _time_to_sec(s["departure"])
            dwell = dep_sec - arr_sec
            if dwell < 0:
                dwell += 86400
            if dwell > 0:
                stop_station_names.add(name)
                dwell_map[name] = dwell
    return stop_station_names, dwell_map


# ============================================================
# 5. 모델 로드
# ============================================================

def _load_model(model_path: str, device: str = "cpu") -> tuple:
    """모델 로드. 체크포인트에서 모델 설정 자동 읽기.

    Returns:
        (model, config_dict)
    """
    ckpt = torch.load(model_path, map_location=device, weights_only=False)

    if isinstance(ckpt, dict) and "state_dict" in ckpt:
        vocab_size = ckpt.get("vocab_size", 2659)
        embed_dim = ckpt.get("embed_dim", 16)
        cont_dim = ckpt.get("cont_dim", 27)
        lstm_hidden = ckpt.get("lstm_hidden", 32)

        model = _InferenceNetV8(
            vocab_size=vocab_size,
            embed_dim=embed_dim,
            cont_dim=cont_dim,
            lstm_hidden=lstm_hidden,
        )
        model.load_state_dict(ckpt["state_dict"])
        config = {
            "vocab_size": vocab_size,
            "embed_dim": embed_dim,
            "cont_dim": cont_dim,
            "lstm_hidden": lstm_hidden,
        }
    else:
        # 순수 state_dict (fallback)
        model = _InferenceNetV8()
        model.load_state_dict(ckpt)
        config = {
            "vocab_size": 2659, "embed_dim": 16,
            "cont_dim": 27, "lstm_hidden": 32,
        }

    model.to(device)
    model.eval()
    return model, config


# ============================================================
# 6. 고수준 API
# ============================================================

class TrainPredictor:
    """열차 궤도회로 통과시간 예측기.

    Args:
        model_path: 학습된 모델 파일 경로 (.pt)
        length_stats_path: 길이 정규화 통계 파일 (.npz)
        length_map_path: 궤도회로 ID -> 길이(m) JSON 매핑
        tc_metadata_path: 궤도회로 메타데이터 JSON
        schedule_dir: 스케줄 테이블 디렉토리
        circuit_vocab_path: 궤도회로 vocab JSON
        stop_tc_map_path: 정차 궤도회로 매핑 JSON (circuit_id -> 역명)
        device: "cpu" 또는 "cuda"
    """

    def __init__(self, model_path: str, length_stats_path: str,
                 length_map_path: str, tc_metadata_path: str,
                 schedule_dir: str, circuit_vocab_path: str,
                 stop_tc_map_path: str = None,
                 device: str = "cpu"):
        self.device = device

        # 모델 로드
        self.model, self.model_config = _load_model(model_path, device)

        # 궤도회로 vocab
        with open(circuit_vocab_path, "r", encoding="utf-8") as f:
            self.vocab = json.load(f)

        # 길이 정규화 통계
        stats = np.load(length_stats_path)
        self.length_mean = float(stats["mean"])
        self.length_std = float(stats["std"])

        # 길이 매핑
        self.length_map = {}
        if length_map_path is not None:
            with open(length_map_path, "r", encoding="utf-8") as f:
                self.length_map = json.load(f)

        # 궤도회로 메타데이터
        with open(tc_metadata_path, "r", encoding="utf-8") as f:
            self.tc_meta = json.load(f)

        # 정차 궤도회로 매핑 (circuit_id -> 역명)
        self.stop_tc_map = {}
        if stop_tc_map_path is not None:
            with open(stop_tc_map_path, "r", encoding="utf-8") as f:
                self.stop_tc_map = json.load(f)

        # 스케줄 디렉토리
        self.schedule_dir = schedule_dir

        # 열차별 상태 캐시
        self._train_cache = {}
        self._active_train = None

        # 기본값 (set_train 미호출 시)
        self.stop_station_names = set()
        self.dwell_map = {}

    def _lookup_length(self, circuit_id: str) -> float:
        """궤도회로 ID로 길이(m) 조회."""
        if circuit_id in self.length_map:
            return self.length_map[circuit_id]
        suffix = strip_circuit_prefix(circuit_id)
        et_id = "E_T_" + suffix
        if et_id in self.length_map:
            return self.length_map[et_id]
        return self.length_mean

    def set_train(self, train_no: str, date_str: str):
        """열차별 초기화. 운행 시작 전 1회 호출.

        스케줄 CSV에서 정차역/정차시간을 추출합니다.
        결과는 내부 캐시에 저장되므로, 동일 열차에 대해
        반복 호출해도 CSV를 다시 파싱하지 않습니다.

        set_train()은 다음 기능에 필수입니다:
          - 모델 피처 is_scheduled_stop (정차역 여부)
          - predict()의 자동 정차시간 적용

        Args:
            train_no: 열차번호 (예: "A0033")
            date_str: 운행 날짜 "YYYY-MM-DD"
        """
        cache_key = (train_no, date_str)

        if cache_key not in self._train_cache:
            schedule = _load_schedule(self.schedule_dir, train_no, date_str)
            stop_names, dwell_map = _build_train_stop_info(schedule)

            self._train_cache[cache_key] = {
                "stop_station_names": stop_names,
                "dwell_map": dwell_map,
            }

        cached = self._train_cache[cache_key]
        self._active_train = cache_key
        self.stop_station_names = cached["stop_station_names"]
        self.dwell_map = cached["dwell_map"]

    def _build_features(self, history: list) -> tuple:
        """4개 궤도회로 이력 -> (x_cont, circuit_indices) 텐서 생성.

        Args:
            history: [(time_str, circuit_id, remain_sec), ...] 길이 4

        Returns:
            (x_cont, circuit_indices) 각각 배치 차원 포함
        """
        cont_dim = self.model_config["cont_dim"]
        feat = np.zeros((4, cont_dim), dtype=np.float32)
        ci = np.zeros(4, dtype=np.int64)

        for i, (time_str, circuit_id, remain_sec) in enumerate(history):
            feat[i, 0:6] = encode_time(time_str)
            feat[i, 6:12] = encode_station_code(circuit_id)
            feat[i, 12] = encode_line_type(circuit_id)
            feat[i, 13:22] = encode_remaining_time(remain_sec)
            raw_length = self._lookup_length(circuit_id)
            feat[i, 22] = encode_track_length(
                raw_length, self.length_mean, self.length_std)
            if cont_dim >= 27:
                feat[i, 23:26] = encode_circuit_type(
                    circuit_id, self.tc_meta)
                feat[i, 26] = encode_is_scheduled_stop(
                    circuit_id, self.stop_tc_map, self.stop_station_names)
            ci[i] = circuit_id_to_index(circuit_id, self.vocab)

        return feat.reshape(1, 4, cont_dim), ci.reshape(1, 4)

    def _build_x_dnn(self, weekday: int, is_holiday: bool) -> np.ndarray:
        """요일/공휴일 정보 -> (1, 9) 입력 생성."""
        return encode_weekday_holiday(weekday, is_holiday).reshape(1, 9)

    def _get_dwell_for_circuit(self, circuit_id: str):
        """정차 궤도회로이면 스케줄 정차시간(초), 아니면 None.

        master_tc_stop 기반: circuit_id가 stop_tc_map에 있고,
        해당 역이 이 열차의 정차역이면 dwell_map에서 정차시간 반환.
        """
        station = self.stop_tc_map.get(circuit_id)
        if station is None:
            return None
        if station in self.stop_station_names:
            return self.dwell_map.get(station)
        return None

    def _resolve_date(self, date_str, weekday, is_holiday):
        """date_str에서 weekday/is_holiday 자동 계산."""
        if weekday is None or is_holiday is None:
            date = datetime.strptime(date_str, "%Y-%m-%d")
            if weekday is None:
                weekday = date.weekday()
            if is_holiday is None:
                try:
                    from holidayskr import is_holiday as check_holiday
                    is_holiday = check_holiday(date_str)
                except ImportError:
                    is_holiday = False
        return weekday, is_holiday

    def predict(self, history: list, date_str: str,
                weekday: int = None, is_holiday: bool = None,
                dwell_override: float = None) -> float:
        """다음 궤도회로 소요시간 예측.

        정차역 처리 (history[3]의 궤도회로 기준):
          - dwell_override=None (기본): 정차역 플랫폼이면 스케줄 정차시간 자동 반환.
            정차시간은 주행시간을 포함합니다 (정차시간 = 주행 + 대기).
          - dwell_override=<float>: 해당 값을 직접 반환 (수동 주입).
          - 비정차 궤도회로: 모델 예측(주행시간) 반환.

        Args:
            history: 최근 4개 궤도회로 통과 기록
                [(time_str, circuit_id, remain_sec), ...]
            date_str: 날짜 "YYYY-MM-DD"
            weekday: 요일 (0=월~6=일). None이면 자동 계산.
            is_holiday: 공휴일 여부. None이면 자동 계산.
            dwell_override: 정차시간 수동 주입 (초). 지정 시 모델 미사용.

        Returns:
            소요시간 (초, float). 최소값 0.5초.
              - 정차역: 정차시간 (주행시간 포함)
              - 비정차: 모델 예측 주행시간
        """
        if len(history) != 4:
            raise ValueError(
                f"history는 정확히 4개여야 합니다 (현재 {len(history)}개)")

        # 수동 주입
        if dwell_override is not None:
            return max(float(dwell_override), 0.5)

        # 자동 정차 처리
        current_circuit = history[3][1]
        dwell = self._get_dwell_for_circuit(current_circuit)
        if dwell is not None:
            return float(dwell)

        # 모델 예측 (비정차 궤도회로)
        weekday, is_holiday = self._resolve_date(
            date_str, weekday, is_holiday)

        x_cont, ci = self._build_features(history)
        x_dnn = self._build_x_dnn(weekday, is_holiday)

        x_cont_t = torch.FloatTensor(x_cont).to(self.device)
        ci_t = torch.LongTensor(ci).to(self.device)
        x_dnn_t = torch.FloatTensor(x_dnn).to(self.device)

        with torch.no_grad():
            output = self.model(x_dnn_t, x_cont_t, ci_t)

        pred_sec = float(output[0, 0].item())
        return max(pred_sec, 0.5)
