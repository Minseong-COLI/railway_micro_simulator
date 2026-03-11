"""
v8 평가 스크립트 — 출발시각 제약(Departure Constraint) 적용 버전.

evaluate_v8.py 기반, 정차역에서 계획 출발시각 전 출발을 금지하는 제약 추가.
모델 예측이 과소예측일 때 비현실적 조기출발을 방지.

제약 로직:
  정차역 PLATFORM TC에서:
  실제_출발시각 = max(시뮬레이션_출발시각, 계획_출발시각)

사용법:
    python v8/evaluate_v8_dc.py --date 2025-03-06 --train A0033
    python v8/evaluate_v8_dc.py --date 2025-03-06 --train A0033 A0063
    python v8/evaluate_v8_dc.py --date 2025-03-06 --train A0033 --use-schedule-dwell
    python v8/evaluate_v8_dc.py --date 2025-03-06 --train A0033 --split-dwell
"""
import argparse
import io
import json
import os
import random
import re
import sys

import csv
import numpy as np
import torch
import torch.nn as nn
from datetime import datetime, timedelta

V8_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, V8_DIR)

import mysql.connector

from commons import (
    HSTRY_DB_CONFIG,
    query_train_history,
    query_available_trains,
    load_schedule,
    load_length_map,
    load_tc_metadata,
    load_dwell_norm_stats,
    load_circuit_vocab,
    circuit_id_to_index,
    lookup_length,
    encode_time,
    encode_station_code,
    encode_line_type,
    encode_remaining_time,
    encode_weekday_holiday,
    encode_track_length,
    encode_circuit_type,
    encode_is_scheduled_stop,
    load_stop_tc_map,
    build_train_stop_info,
    c_event_node,
    micro_simulator,
    resolve_device,
    _time_to_sec,
    parse_time_with_overflow,
)

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

for _font in ("AppleGothic", "NanumGothic", "Malgun Gothic"):
    try:
        plt.rcParams["font.family"] = _font
        plt.rcParams["axes.unicode_minus"] = False
        break
    except Exception:
        continue

DEFAULT_OUTPUT = os.path.join(V8_DIR, "output_v8")
DEFAULT_MODEL = os.path.join(DEFAULT_OUTPUT, "best_v8.pt")
FEAT_DIM = 27
CONT_DIM = 27


# ============================================================
# 모델 (인라인 — evaluate 전용)
# ============================================================

class EmbeddingNet(nn.Module):
    def __init__(self, indim=9, obsdim=8):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(indim, 16), nn.PReLU(),
            nn.Linear(16, obsdim), nn.PReLU(),
        )
        for m in self.modules():
            if isinstance(m, nn.Linear):
                nn.init.xavier_normal_(m.weight)

    def forward(self, x):
        return self.net(x.view(len(x), -1))


class DecoderAbsolute(nn.Module):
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


class InferenceNet_v8(nn.Module):
    def __init__(self, vocab_size=2659, embed_dim=16,
                 cont_dim=27, lstm_hidden=32):
        super().__init__()
        self.vocab_size = vocab_size
        self.embed_dim = embed_dim
        self.cont_dim = cont_dim
        self.lstm_hidden = lstm_hidden

        self.circuit_embedding = nn.Embedding(
            vocab_size, embed_dim, padding_idx=0)
        self.encoder = EmbeddingNet(indim=9, obsdim=8)
        self.lstm = nn.LSTM(
            input_size=cont_dim + embed_dim,
            hidden_size=lstm_hidden,
            num_layers=1, batch_first=True)
        self.decoder = DecoderAbsolute(indim=8 + lstm_hidden)

    def forward(self, x_dnn, x_cont, circuit_indices):
        B = len(x_dnn)
        latent = self.encoder(x_dnn)
        emb = self.circuit_embedding(circuit_indices)
        lstm_in = torch.cat([x_cont, emb], dim=2)
        _, (h_n, _) = self.lstm(lstm_in)
        combined = torch.cat((latent, h_n[-1]), dim=1)
        return self.decoder(combined)


def load_checkpoint(path, device="cpu"):
    ckpt = torch.load(path, map_location=device, weights_only=False)
    if isinstance(ckpt, dict) and "state_dict" in ckpt:
        model = InferenceNet_v8(
            vocab_size=ckpt["vocab_size"],
            embed_dim=ckpt["embed_dim"],
            cont_dim=ckpt["cont_dim"],
            lstm_hidden=ckpt["lstm_hidden"],
        )
        model.load_state_dict(ckpt["state_dict"])
        return model, ckpt
    raise ValueError(f"Unknown checkpoint format: {path}")


# ============================================================
# V8SimulatorDC — 출발시각 제약(Departure Constraint) 적용
# ============================================================

def build_departure_map(schedule):
    """스케줄에서 {역명: 출발시각(초)} 딕셔너리 생성."""
    dep_map = {}
    for s in schedule["stations"]:
        if s["departure"]:
            dep_map[s["name"]] = _time_to_sec(s["departure"])
    return dep_map


def _sec_to_hms(sec):
    h, rem = divmod(int(sec), 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


class V8SimulatorDC(micro_simulator):
    """v8 모델용 시뮬레이터 + 출발시각 제약.

    정차역 PLATFORM TC에서 계획 출발시각 전 출발을 금지.
    실제_출발시각 = max(시뮬레이션_출발시각, 계획_출발시각)
    """

    def __init__(self, model, datetime_str, dict_route,
                 length_map, length_mean, length_std,
                 tc_meta, dwell_mean, dwell_std,
                 vocab, stop_tc_map=None,
                 stop_station_names=None, dwell_map=None,
                 departure_map=None,
                 use_schedule_dwell=False,
                 delay_map=None):
        super().__init__(model, datetime_str, dict_route)
        self.length_map = length_map
        self.length_mean = length_mean
        self.length_std = length_std
        self.tc_meta = tc_meta or {}
        self.dwell_mean = dwell_mean
        self.dwell_std = dwell_std
        self.vocab = vocab
        self.stop_tc_map = stop_tc_map or {}
        self.stop_station_names = stop_station_names or set()
        self.dwell_map = dwell_map or {}
        self.departure_map = departure_map or {}
        self.device = next(model.parameters()).device
        self.use_schedule_dwell = use_schedule_dwell
        self.dwell_override_count = 0
        self.dwell_override_log = []
        self._dwell_applied_stations = set()
        # 출발시각 제약 관련
        self._depart_applied_stations = set()
        self.depart_constraint_count = 0
        self.depart_constraint_log = []
        # 지연 주입 관련
        self.delay_map = dict(delay_map) if delay_map else {}
        self.delay_inject_count = 0
        self.delay_inject_log = []

    def generate_single_sample(self, history):
        """히스토리 → (x_cont_27, circuit_indices, x_dnn)."""
        date_str = history[0][0]
        date = datetime.strptime(date_str, "%Y/%m/%d")

        # 27-dim 피처 + circuit_indices 생성
        x_cont = np.zeros((len(history), FEAT_DIM), dtype=np.float32)
        ci = np.zeros(len(history), dtype=np.int64)

        for index in range(len(history)):
            node = history[index]
            train_datetime = node[2][11:]
            train_circuit = node[4]
            train_remain = node[6]

            x_cont[index, 0:6] = encode_time(train_datetime)
            x_cont[index, 6:12] = encode_station_code(train_circuit)
            x_cont[index, 12] = encode_line_type(train_circuit)
            x_cont[index, 13:22] = encode_remaining_time(train_remain)
            raw_len = lookup_length(
                train_circuit, self.length_map, self.length_mean)
            x_cont[index, 22] = encode_track_length(
                raw_len, self.length_mean, self.length_std)
            x_cont[index, 23:26] = encode_circuit_type(
                train_circuit, self.tc_meta)
            x_cont[index, 26] = encode_is_scheduled_stop(
                train_circuit, self.stop_tc_map, self.stop_station_names)

            ci[index] = circuit_id_to_index(train_circuit, self.vocab)

        weekday = date.weekday()
        date_fmt = date.strftime("%Y-%m-%d")
        try:
            from holidayskr import is_holiday
            holiday = is_holiday(date_fmt)
        except ImportError:
            holiday = False
        x_dnn = encode_weekday_holiday(weekday, holiday)

        return x_cont, ci, x_dnn

    def step(self):
        node = self.event_manager.get_evt_node()
        if node is None:
            return None

        history = self.train_history_manager.get_data_for_inference_with_train_id(
            train_id=node.train_id)
        x_cont, ci, x_dnn = self.generate_single_sample(history)

        # v8 모델 호출: (x_dnn, x_cont, circuit_indices)
        pred_y = self.model(
            torch.Tensor(x_dnn).view(-1, 9).to(self.device),
            torch.Tensor(x_cont).view(-1, 4, CONT_DIM).to(self.device),
            torch.LongTensor(ci).view(-1, 4).to(self.device),
        ).detach().cpu().numpy()
        pred_y = int(round(pred_y.item()))

        # 지연 주입 (모델 예측 직후, 스케줄 dwell/출발제약 전)
        if (node.next_circuit_id in self.delay_map):
            delay_sec = self.delay_map.pop(node.next_circuit_id)
            original_pred = pred_y
            pred_y += delay_sec
            self.delay_inject_count += 1
            self.delay_inject_log.append(
                (node.next_circuit_id, delay_sec, original_pred))

        # 스케줄 정차시간 오버라이드 (역당 1회만)
        if (self.use_schedule_dwell
                and node.next_circuit_id != "운행종료"):
            info = self.tc_meta.get(node.next_circuit_id, {})
            station = info.get("station")
            tc_type = info.get("type")
            if (station and station in self.stop_station_names
                    and tc_type == "PLATFORM"
                    and station not in self._dwell_applied_stations):
                self._dwell_applied_stations.add(station)
                original_pred = pred_y
                pred_y = int(self.dwell_map[station])
                self.dwell_override_count += 1
                self.dwell_override_log.append(
                    (node.next_circuit_id, station,
                     original_pred, pred_y))

        # 출발시각 제약: 정차역에서 계획 출발시각 전 출발 금지 (역당 1회)
        if (self.departure_map
                and node.next_circuit_id != "운행종료"):
            info = self.tc_meta.get(node.next_circuit_id, {})
            station = info.get("station")
            if (station and station in self.stop_station_names
                    and station in self.departure_map
                    and station not in self._depart_applied_stations):
                self._depart_applied_stations.add(station)
                # 시뮬레이션 출발시각 = 현재 이벤트 시작 + 예측 소요시간
                node.event_duration = pred_y
                simulated_dep_dt = (node.event_start_datetime
                                    + timedelta(seconds=pred_y))
                scheduled_dep_dt = parse_time_with_overflow(
                    node.event_ymd + ' '
                    + _sec_to_hms(self.departure_map[station]))
                if simulated_dep_dt < scheduled_dep_dt:
                    wait_sec = int(
                        (scheduled_dep_dt - simulated_dep_dt).total_seconds())
                    pred_y += wait_sec
                    self.depart_constraint_count += 1
                    self.depart_constraint_log.append(
                        (node.next_circuit_id, station, wait_sec))

        node.event_duration = pred_y

        train_route = self.dict_route[node.train_id]
        if node.next_circuit_id == "운행종료":
            return True

        next_circuit_id = train_route[node.next_circuit_id]
        next_ymd = node.event_end_datetime.strftime("%Y/%m/%d")

        event = c_event_node(
            train_id=node.train_id,
            curt_circuit_id=node.next_circuit_id,
            next_circuit_id=next_circuit_id,
            event_duration=pred_y,
            event_start=(node.event_end_datetime).strftime("%H:%M:%S"),
            event_ymd=next_ymd,
            first_station=None,
            sch_last_datetime_str=node.sch_last_datetime_str,
            sch_fst_datetime_str=node.sch_fst_datetime_str,
        )

        self.event_manager.insert(event)
        self.train_history_manager.add_history_with_train_id(
            train_id=node.train_id, event=event)
        return True


# ============================================================
# 유틸 함수
# ============================================================

def get_station_code(event):
    cid = event["circuit_id"]
    if cid.startswith("E_T_"):
        digits = re.findall(r"\d", cid[4:])
        if len(digits) >= 2:
            return digits[0] + digits[1]
        return None
    return event["stn_cd"]


def build_route_from_events(events):
    route = {}
    for i in range(len(events) - 1):
        route[events[i]["circuit_id"]] = events[i + 1]["circuit_id"]
    if events:
        route[events[-1]["circuit_id"]] = "운행종료"
    return route


def create_initial_event(train_no, events, schedule, date_str):
    first_ev = events[0]
    event_ymd = date_str.replace("-", "/")

    if schedule:
        fst_sec = schedule["first_departure_sec"]
        last_sec = schedule["last_arrival_sec"]
    else:
        fst_sec = first_ev["entry_sec"]
        last_sec = events[-1]["entry_sec"]

    def _sec_to_hms(sec):
        h, rem = divmod(sec, 3600)
        m, s = divmod(rem, 60)
        return f"{h:02d}:{m:02d}:{s:02d}"

    sch_fst_str = _sec_to_hms(fst_sec)
    sch_last_str = _sec_to_hms(last_sec)

    if len(events) >= 2:
        duration = events[1]["entry_sec"] - events[0]["entry_sec"]
        if duration < 0:
            duration += 86400
    else:
        duration = 0

    next_cid = events[1]["circuit_id"] if len(events) >= 2 else "운행종료"
    return c_event_node(
        train_id=train_no,
        curt_circuit_id=first_ev["circuit_id"],
        next_circuit_id=next_cid,
        event_ymd=event_ymd,
        event_duration=duration,
        event_start=first_ev["entry_time"],
        sch_last_datetime_str=sch_last_str,
        sch_fst_datetime_str=sch_fst_str,
        first_station=True,
    )


def simulate_train(model, train_no, events, schedule, date_str,
                    length_map, length_mean, length_std,
                    tc_meta, dwell_mean, dwell_std,
                    vocab, stop_tc_map=None,
                    use_schedule_dwell=False,
                    delay_map=None):
    """V8SimulatorDC로 시뮬레이션 (출발시각 제약 적용)."""
    route = build_route_from_events(events)
    dict_route = {train_no: route}

    event_ymd = date_str.replace("-", "/")
    datetime_str = f"{event_ymd} {events[0]['entry_time']}"

    stop_station_names, dwell_map = set(), {}
    departure_map = {}
    if schedule:
        stop_station_names, dwell_map = build_train_stop_info(schedule)
        departure_map = build_departure_map(schedule)

    env = V8SimulatorDC(
        model=model,
        datetime_str=datetime_str,
        dict_route=dict_route,
        length_map=length_map,
        length_mean=length_mean,
        length_std=length_std,
        tc_meta=tc_meta or {},
        dwell_mean=dwell_mean,
        dwell_std=dwell_std,
        vocab=vocab,
        stop_tc_map=stop_tc_map or {},
        stop_station_names=stop_station_names,
        dwell_map=dwell_map,
        departure_map=departure_map,
        use_schedule_dwell=use_schedule_dwell,
        delay_map=delay_map,
    )

    init_evt = create_initial_event(train_no, events, schedule, date_str)
    env.add_event(init_evt)

    max_steps = len(events) * 2
    step_count = 0
    while step_count < max_steps:
        old_stdout = sys.stdout
        sys.stdout = io.StringIO()
        try:
            ret = env.step()
        finally:
            sys.stdout = old_stdout
        if ret is None:
            break
        step_count += 1

    return env, step_count


def find_station_entries(events):
    entries = []
    prev_code = None
    for i, ev in enumerate(events):
        code = get_station_code(ev)
        if code is None:
            continue
        if code != prev_code:
            entries.append((i, code, ev["entry_time"], ev["entry_sec"]))
        prev_code = code
    return entries


def compute_total_distance(events, length_map, length_mean):
    total = 0.0
    for ev in events:
        total += lookup_length(ev["circuit_id"], length_map, length_mean)
    return total


def compare_train(train_no, env, events, date_str,
                  length_map, length_mean):
    """역별 ATE(초) + 종착 ATEpM."""
    data = env.get_state_with_train_id(train_no)
    if data is None:
        print(f"  [WARN] {train_no}: 시뮬레이션 결과 없음")
        return {"station_ates": [], "last_ate": None,
                "atepm": None, "total_dist_m": 0}

    station_entries = find_station_entries(events)
    event_ymd = date_str.replace("-", "/")

    print(f"\n  [{train_no}] 역별 비교")
    print(f"    {'역코드':<12} {'실적도착':<12} {'모델도착':<12} {'ATE(초)':>10}")
    print(f"    {'─' * 48}")

    station_ates = []
    for ev_idx, stn_code, db_time_str, db_sec in station_entries:
        hist_idx = 3 + ev_idx
        if hist_idx >= len(data):
            continue
        db_dt = datetime.strptime(
            f"{event_ymd} {db_time_str}", "%Y/%m/%d %H:%M:%S")
        sim_dt = datetime.strptime(data[hist_idx][2], "%Y/%m/%d %H:%M:%S")
        ate_sec = (sim_dt - db_dt).total_seconds()
        sign = "+" if ate_sec >= 0 else ""
        print(f"    {stn_code:<12} {db_time_str:<12} "
              f"{sim_dt.strftime('%H:%M:%S'):<12} "
              f"{sign}{ate_sec:>6.0f}초")
        station_ates.append((stn_code, ate_sec))

    last_ate = None
    last_hist_idx = 3 + len(events) - 1
    if last_hist_idx < len(data):
        last_ev = events[-1]
        db_last_dt = datetime.strptime(
            f"{event_ymd} {last_ev['entry_time']}", "%Y/%m/%d %H:%M:%S")
        sim_last_dt = datetime.strptime(
            data[last_hist_idx][2], "%Y/%m/%d %H:%M:%S")
        last_ate = (sim_last_dt - db_last_dt).total_seconds()
        sign = "+" if last_ate >= 0 else ""
        print(f"    {'── 종착 ──':<12} {last_ev['entry_time']:<12} "
              f"{sim_last_dt.strftime('%H:%M:%S'):<12} "
              f"{sign}{last_ate:>6.0f}초")

    total_dist_m = compute_total_distance(events, length_map, length_mean)
    atepm = None
    if last_ate is not None and total_dist_m > 0:
        atepm = last_ate / total_dist_m
        print(f"    ATEpM = {atepm:.6f}  "
              f"(ATE {last_ate:.0f}초 / {total_dist_m:.0f}m)")

    return {"station_ates": station_ates, "last_ate": last_ate,
            "atepm": atepm, "total_dist_m": total_dist_m}


def load_avg_dwell_tables():
    """avg_dwell CSV 로드 → (by_train_station, by_station) 딕셔너리 반환.

    Returns:
        by_train_station: {(열차번호, 역명): 평균정차시간(초)}
        by_station: {역명: 평균정차시간(초)}
    """
    data_dir = os.path.join(V8_DIR, "DATA")
    by_train_station = {}
    by_station = {}

    ts_path = os.path.join(data_dir, "avg_dwell_by_train_station.csv")
    if os.path.exists(ts_path):
        with open(ts_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                key = (row["열차번호"], row["역명"])
                by_train_station[key] = float(row["평균정차시간(초)"])

    s_path = os.path.join(data_dir, "avg_dwell_by_station.csv")
    if os.path.exists(s_path):
        with open(s_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                by_station[row["역명"]] = float(row["평균정차시간(초)"])

    return by_train_station, by_station


def lookup_avg_dwell(train_no, station_name, by_train_station, by_station):
    """열차별+역별 → 역별 순서로 fallback 조회."""
    if (train_no, station_name) in by_train_station:
        return by_train_station[(train_no, station_name)]
    if station_name in by_station:
        return by_station[station_name]
    return None


def _build_station_tc_index(events, stop_tc_map):
    """events에서 역명 → 첫 TC 인덱스 매핑 구축.

    Returns:
        {역명: event_index}  (역의 첫 등장 TC 인덱스)
    """
    station_idx = {}
    for i, ev in enumerate(events):
        circuit_id = ev["circuit_id"]
        station = stop_tc_map.get(circuit_id)
        if station and station not in station_idx:
            station_idx[station] = i
    return station_idx


def plot_tg_diagram(all_results, save_path, title_suffix="",
                    split_dwell=False,
                    avg_dwell_by_train_station=None,
                    avg_dwell_by_station=None,
                    show_schedule=False,
                    direction_aware=False):
    """TG 다이어그램."""
    colors_list = ["#1f77b4", "#9467bd", "#2ca02c", "#d62728",
                   "#ff7f0e", "#8c564b", "#e377c2", "#7f7f7f"]

    earliest_dt = None
    for r in all_results:
        ev0 = r["events"][0]
        event_ymd = r["date_str"].replace("-", "/")
        dt = datetime.strptime(
            f"{event_ymd} {ev0['entry_time']}", "%Y/%m/%d %H:%M:%S")
        if earliest_dt is None or dt < earliest_dt:
            earliest_dt = dt
    if earliest_dt is None:
        return
    dt_base = earliest_dt

    plt.figure(figsize=(15, 10))
    for idx, r in enumerate(all_results):
        color = colors_list[idx % len(colors_list)]
        train_no = r["train_no"]
        events = r["events"]
        data = r["sim_data"]
        event_ymd = r["date_str"].replace("-", "/")

        # 하행 y축 반전: y → max_y - y
        max_y = len(events) - 1
        schedule_r = r.get("schedule")
        is_down = (direction_aware and schedule_r
                   and schedule_r.get("direction") == "하행")
        def _y(val):
            return max_y - val if is_down else val

        for ev_idx, stn_code, _, _ in find_station_entries(events):
            y_pos = _y(ev_idx)
            plt.axhline(y=y_pos, color="gray", linestyle="--", alpha=0.2)
            plt.text(-1, y_pos, stn_code, ha="right", va="center",
                     fontsize=6)

        db_x, db_y = [], []
        for i, ev in enumerate(events):
            dt = datetime.strptime(
                f"{event_ymd} {ev['entry_time']}", "%Y/%m/%d %H:%M:%S")
            db_x.append((dt - dt_base).total_seconds() / 60)
            db_y.append(_y(i))
        if db_x:
            plt.plot(db_x, db_y, color=color, linestyle="--",
                     linewidth=1, alpha=0.7, label=f"{train_no} (DB)")

        sim_x, sim_y = [], []
        sim_circuits = []
        if data is not None:
            for i in range(len(events)):
                hist_idx = 3 + i
                if hist_idx >= len(data):
                    break
                sim_dt = datetime.strptime(
                    data[hist_idx][2], "%Y/%m/%d %H:%M:%S")
                sim_x.append((sim_dt - dt_base).total_seconds() / 60)
                sim_y.append(_y(i))
                sim_circuits.append(data[hist_idx][4])

        stop_tc_map_r = r.get("stop_tc_map", {})
        stop_station_names_r = r.get("stop_station_names", set())

        if (sim_x and split_dwell and stop_tc_map_r
                and stop_station_names_r
                and avg_dwell_by_train_station is not None
                and avg_dwell_by_station is not None):
            path_x, path_y = [sim_x[0]], [sim_y[0]]
            split_applied = set()
            for j in range(len(sim_x) - 1):
                circuit_id = sim_circuits[j]
                station = stop_tc_map_r.get(circuit_id)
                if (station and station in stop_station_names_r
                        and station not in split_applied):
                    avg_dwell = lookup_avg_dwell(
                        train_no, station,
                        avg_dwell_by_train_station, avg_dwell_by_station)
                    if avg_dwell and avg_dwell > 0:
                        split_applied.add(station)
                        total_min = sim_x[j+1] - sim_x[j]
                        dwell_min = avg_dwell / 60.0
                        travel_min = max(total_min - dwell_min, 0)
                        path_x.append(sim_x[j] + travel_min)
                        path_y.append(sim_y[j+1])  # already _y applied
                        path_x.append(sim_x[j+1])
                        path_y.append(sim_y[j+1])
                        continue
                path_x.append(sim_x[j+1])
                path_y.append(sim_y[j+1])
            plt.plot(path_x, path_y, color=color, linestyle="-",
                     linewidth=1.5, label=f"{train_no} (Model)")
        elif sim_x:
            plt.plot(sim_x, sim_y, color=color, linestyle="-",
                     linewidth=1.5, label=f"{train_no} (Model)")

        # 스케줄 라인
        schedule = schedule_r
        if show_schedule and schedule and stop_tc_map_r:
            station_tc_idx = _build_station_tc_index(events, stop_tc_map_r)
            # 시작역/종착역 보정
            sch_stations = schedule["stations"]
            if sch_stations:
                first_name = sch_stations[0]["name"]
                if first_name not in station_tc_idx:
                    station_tc_idx[first_name] = 0
                last_name = sch_stations[-1]["name"]
                if last_name not in station_tc_idx:
                    station_tc_idx[last_name] = len(events) - 1
            sch_x, sch_y = [], []
            n_sch = len(sch_stations)
            for si, s in enumerate(sch_stations):
                sname = s["name"]
                if sname not in station_tc_idx:
                    continue
                y_val = _y(station_tc_idx[sname])
                arr = s["arrival"]
                dep = s["departure"]
                # 시작역은 출발만, 종착역은 도착만
                if arr and si > 0:
                    arr_dt = datetime.strptime(
                        f"{event_ymd} {arr}", "%Y/%m/%d %H:%M:%S")
                    sch_x.append(
                        (arr_dt - dt_base).total_seconds() / 60)
                    sch_y.append(y_val)
                if dep and si < n_sch - 1:
                    dep_dt = datetime.strptime(
                        f"{event_ymd} {dep}", "%Y/%m/%d %H:%M:%S")
                    sch_x.append(
                        (dep_dt - dt_base).total_seconds() / 60)
                    sch_y.append(y_val)
            if sch_x:
                plt.plot(sch_x, sch_y, color=color, linestyle="-.",
                         linewidth=2, alpha=0.85,
                         marker="s", markersize=4,
                         label=f"{train_no} (Schedule)")

    plt.legend(loc="upper left", framealpha=0.9)
    plt.grid(alpha=0.3)
    plt.xlabel("Time (min)")
    plt.ylabel("Event index (track circuit #)")
    plt.title(f"TG Diagram: v8 + DC (Departure Constraint) vs DB{title_suffix}")

    os.makedirs(os.path.dirname(save_path), exist_ok=True)
    plt.savefig(save_path, dpi=300, bbox_inches="tight")
    print(f"[INFO] TG 다이어그램: {save_path}")
    plt.close()


# ============================================================
# main
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        description="v8 평가: 출발시각 제약(DC) 적용 시뮬레이션")
    parser.add_argument("--date", type=str, required=True,
                        help="평가 날짜 (YYYY-MM-DD)")
    parser.add_argument("--train", nargs="*", default=None,
                        help="열차번호")
    parser.add_argument("--model-path", type=str, default=None,
                        help=f"모델 경로 (기본: {DEFAULT_MODEL})")
    parser.add_argument("--device", type=str, default="auto")
    parser.add_argument("--no-tg", action="store_true",
                        help="TG 다이어그램 미생성")
    parser.add_argument("--output-dir", type=str, default=None)
    parser.add_argument("--use-schedule-dwell", action="store_true",
                        help="정차역 PLATFORM TC에서 스케줄 정차시간 사용")
    parser.add_argument("--split-dwell", action="store_true",
                        help="TG 다이어그램에서 정차시간 분리 시각화")
    parser.add_argument("--show-schedule", action="store_true",
                        help="TG 다이어그램에 스케줄 라인 표시")
    parser.add_argument("--direction-aware", action="store_true",
                        help="하행은 위→아래, 상행은 아래→위로 TG 방향 구분")
    parser.add_argument("--inject-delay", nargs="*", default=None,
                        help="지연 주입할 궤도회로 ID (예: E_T_2415H E_T_0403A)")
    parser.add_argument("--inject-delay-sec", type=int, default=120,
                        help="주입할 지연시간 (초, 기본 120)")
    parser.add_argument("--inject-delay-random", type=int, default=None,
                        help="경로에서 랜덤 N개 TC 선택하여 지연 주입")
    args = parser.parse_args()

    model_path = args.model_path or DEFAULT_MODEL
    if not os.path.exists(model_path):
        print(f"[ERROR] 모델 없음: {model_path}")
        sys.exit(1)

    if args.output_dir:
        out_base = (args.output_dir if os.path.isabs(args.output_dir)
                    else os.path.join(V8_DIR, args.output_dir))
    else:
        out_base = DEFAULT_OUTPUT
    result_dir = os.path.join(out_base, "Result")
    os.makedirs(result_dir, exist_ok=True)

    date_str = args.date
    device = resolve_device(args.device)
    use_sched_dwell = args.use_schedule_dwell

    # ── [1] 모델 로드 ──
    print("=" * 60)
    print("v8 평가: 출발시각 제약(DC) 적용 시뮬레이션")
    print("=" * 60)

    model, ckpt = load_checkpoint(model_path, device)
    model.to(device).eval()

    total_params = sum(p.numel() for p in model.parameters())
    embed_params = model.circuit_embedding.weight.numel()
    print(f"  모델: {model_path}")
    print(f"  파라미터: {total_params:,}개 (임베딩 {embed_params:,})")
    print(f"  vocab={ckpt['vocab_size']}, embed={ckpt['embed_dim']}, "
          f"cont={ckpt['cont_dim']}, hidden={ckpt['lstm_hidden']}")
    print(f"  날짜: {date_str}")
    if use_sched_dwell:
        print("  모드: 스케줄 정차시간 사용")

    avg_dwell_ts, avg_dwell_s = {}, {}
    if args.split_dwell:
        avg_dwell_ts, avg_dwell_s = load_avg_dwell_tables()
        print(f"  정차시간 분리: 열차별+역별 {len(avg_dwell_ts)}개, "
              f"역별 {len(avg_dwell_s)}개")

    # ── [2] 메타데이터 로드 ──
    print("\n[2] 메타데이터 로드")
    length_map, length_mean, length_std = load_length_map()
    print(f"  길이 매핑: {len(length_map)}개")

    tc_meta = load_tc_metadata()
    dwell_mean, dwell_std = load_dwell_norm_stats()
    print(f"  궤도회로 메타: {len(tc_meta)}개")
    print(f"  dwell 통계: mean={dwell_mean:.1f}s, std={dwell_std:.1f}s")

    vocab = load_circuit_vocab()
    print(f"  circuit vocab: {len(vocab)}개")

    stop_tc_map = load_stop_tc_map()
    print(f"  정차 궤도회로: {len(stop_tc_map)}개")

    # ── [3] DB 연결 ──
    print("\n[3] DB 연결")
    conn = mysql.connector.connect(**HSTRY_DB_CONFIG)
    print(f"  {HSTRY_DB_CONFIG['host']}:{HSTRY_DB_CONFIG['port']}")

    if args.train:
        train_list = args.train
    else:
        train_list = query_available_trains(conn, date_str)
        print(f"  {len(train_list)}개 열차 발견")
    print(f"  대상: {', '.join(train_list)}")

    # ── [4] 열차별 평가 ──
    print(f"\n[4] 열차별 시뮬레이션")
    all_results = []
    train_summary = []

    for train_no in train_list:
        print(f"\n  {'─' * 40}")
        print(f"  {train_no}")

        events = query_train_history(conn, train_no, date_str)
        if len(events) < 5:
            print(f"  [SKIP] 이벤트 {len(events)}개")
            continue

        try:
            schedule = load_schedule(train_no, date_str)
        except FileNotFoundError:
            print(f"  [SKIP] 스케줄 없음")
            continue

        # 지연 주입 delay_map 생성
        delay_map = {}
        if args.inject_delay is not None:
            delay_map = {tc: args.inject_delay_sec
                         for tc in args.inject_delay}
        elif args.inject_delay_random:
            candidates = [ev["circuit_id"] for ev in events[1:-1]]
            n = min(args.inject_delay_random, len(candidates))
            chosen = random.sample(candidates, n)
            delay_map = {tc: args.inject_delay_sec for tc in chosen}

        if delay_map:
            print(f"  지연 주입 대상: {list(delay_map.keys())} "
                  f"(각 {args.inject_delay_sec}초)")

        env, step_count = simulate_train(
            model, train_no, events, schedule, date_str,
            length_map, length_mean, length_std,
            tc_meta, dwell_mean, dwell_std,
            vocab, stop_tc_map=stop_tc_map,
            use_schedule_dwell=use_sched_dwell,
            delay_map=delay_map)
        print(f"  시뮬레이션: {step_count} 스텝 (DB {len(events)}개)")
        if use_sched_dwell and env.dwell_override_count > 0:
            print(f"  정차시간 오버라이드: {env.dwell_override_count}개 TC")
            for tc_id, stn, orig, sched in env.dwell_override_log:
                print(f"    {tc_id} ({stn}): "
                      f"모델 {orig}초 → 스케줄 {sched}초")
        if env.delay_inject_count > 0:
            print(f"  지연 주입: {env.delay_inject_count}개 TC")
            for tc_id, delay, orig in env.delay_inject_log:
                print(f"    {tc_id}: 모델 {orig}초 + 지연 {delay}초 "
                      f"= {orig + delay}초")
        if env.depart_constraint_count > 0:
            print(f"  출발시각 제약: {env.depart_constraint_count}개 역")
            for tc_id, stn, wait in env.depart_constraint_log:
                print(f"    {tc_id} ({stn}): "
                      f"+{wait:.0f}초 대기 (계획 출발시각까지)")

        result = compare_train(
            train_no, env, events, date_str,
            length_map, length_mean)

        all_results.append({
            "train_no": train_no,
            "events": events,
            "date_str": date_str,
            "sim_data": env.get_state_with_train_id(train_no),
            "stop_tc_map": env.stop_tc_map,
            "stop_station_names": env.stop_station_names,
            "schedule": schedule,
        })
        if result["atepm"] is not None:
            train_summary.append((
                train_no, result["last_ate"],
                result["atepm"], result["total_dist_m"]))

    conn.close()

    # ── [5] 결과 요약 ──
    print(f"\n{'=' * 60}")
    print(f"[5] 결과 요약 (v8 + Departure Constraint)")
    print(f"    {'열차':<10} {'종착ATE(초)':>12} "
          f"{'거리(km)':>10} {'ATEpM':>12}")
    print(f"    {'─' * 50}")

    atepm_list = []
    for train_no, last_ate, atepm, dist_m in train_summary:
        sign = "+" if last_ate >= 0 else ""
        print(f"    {train_no:<10} {sign}{last_ate:>9.0f}초 "
              f"{dist_m / 1000:>9.1f} {atepm:>12.6f}")
        atepm_list.append(atepm)

    if atepm_list:
        mean_atepm = float(np.mean(np.abs(atepm_list)))
        print(f"\n    평균 |ATEpM|: {mean_atepm:.6f}")
    else:
        print("\n    [WARN] 비교 가능한 열차 없음")

    # ── [6] TG 다이어그램 ──
    if not args.no_tg and all_results:
        suffix = "_sched_dwell" if use_sched_dwell else ""
        if args.split_dwell:
            suffix += "_split"
        if args.show_schedule:
            suffix += "_sched"
        if args.inject_delay is not None or args.inject_delay_random:
            suffix += "_delay"
        train_tag = "_".join(r["train_no"] for r in all_results)
        tg_path = os.path.join(
            result_dir, f"TG_v8_dc_{date_str}_{train_tag}{suffix}.png")
        title_sfx = " (schedule dwell)" if use_sched_dwell else ""
        plot_tg_diagram(all_results, tg_path, title_sfx,
                        split_dwell=args.split_dwell,
                        avg_dwell_by_train_station=avg_dwell_ts,
                        avg_dwell_by_station=avg_dwell_s,
                        show_schedule=args.show_schedule,
                        direction_aware=args.direction_aware)

    print(f"\n{'=' * 60}")
    print(f"[DONE] v8 평가 완료 (출발시각 제약 적용)")


if __name__ == "__main__":
    main()
