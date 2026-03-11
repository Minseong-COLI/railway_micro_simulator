"""
TrainPredictor v8 사용 예시.

4가지 시나리오:
  1. 일반 추론 -- set_train + predict
  2. 첫 궤도회로 -- 이력 버퍼 초기화 (패딩 3개 + 실제 1개)
  3. 연속 추론 루프 -- 정차역 포함 경로에서 예측 -> 다음 예측 입력
  4. 시뮬레이터 콜백 함수 패턴

실행:
    cd inference/v8
    python example.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from predictor import TrainPredictor


def to_hms(sec):
    """초 -> HH:MM:SS 문자열."""
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    weights_dir = os.path.join(base_dir, "weights")

    # --- 모델 로드 ---
    predictor = TrainPredictor(
        model_path=os.path.join(weights_dir, "model_v8.pt"),
        length_stats_path=os.path.join(weights_dir, "length_norm_stats.npz"),
        length_map_path=os.path.join(weights_dir, "length_map.json"),
        tc_metadata_path=os.path.join(weights_dir, "tc_metadata.json"),
        schedule_dir=os.path.join(weights_dir, "schedule_table"),
        circuit_vocab_path=os.path.join(weights_dir, "circuit_vocab.json"),
        stop_tc_map_path=os.path.join(weights_dir, "stop_tc_map.json"),
    )
    print("모델 로드 완료")
    print(f"  vocab_size: {predictor.model_config['vocab_size']}")
    print(f"  embed_dim:  {predictor.model_config['embed_dim']}")
    print(f"  cont_dim:   {predictor.model_config['cont_dim']}")
    print(f"  LSTM hidden: {predictor.model_config['lstm_hidden']}")
    print()

    # -- v8: 열차별 초기화 --
    train_no = "A0033"
    date_str = "2025-03-06"
    predictor.set_train(train_no=train_no, date_str=date_str)
    print(f"열차 초기화: {train_no} ({date_str})")
    print(f"  정차역: {sorted(predictor.stop_station_names)}")
    print(f"  정차시간: {predictor.dwell_map}")
    print()

    # ==========================================================
    # 시나리오 1: 일반 추론 (4개 이력 -> 다음 소요시간)
    # ==========================================================
    print("=" * 60)
    print("시나리오 1: 일반 추론")
    print("=" * 60)

    history = [
        ("10:30:00", "E_T_0402",  5400.0),
        ("10:30:45", "E_T_0403A", 5355.0),
        ("10:31:20", "E_T_0403B", 5320.0),
        ("10:31:35", "E_T_0406A", 5305.0),
    ]

    pred = predictor.predict(history=history, date_str=date_str)
    print(f"  예측 소요시간: {pred:.2f}초")
    print()

    # ==========================================================
    # 시나리오 2: 첫 궤도회로 (이력 버퍼 초기화)
    # ==========================================================
    print("=" * 60)
    print("시나리오 2: 첫 궤도회로 (패딩 3개 + 실제 1개)")
    print("=" * 60)

    sch_fst_time = "10:30:00"
    actual_time = "10:29:30"
    sch_arrival_sec = 43200

    sch_fst_sec = 10 * 3600 + 30 * 60
    actual_sec = 10 * 3600 + 29 * 60 + 30

    pad = (sch_fst_time, "E_T_0402", sch_arrival_sec - sch_fst_sec)
    real = (actual_time, "E_T_0402", sch_arrival_sec - actual_sec)

    history_buffer = [pad, pad, pad, real]

    pred = predictor.predict(history_buffer[-4:], date_str=date_str)
    print(f"  스케줄 출발: {sch_fst_time}, 실제 출발: {actual_time}")
    print(f"  패딩 remain: {sch_arrival_sec - sch_fst_sec}초, "
          f"실제 remain: {sch_arrival_sec - actual_sec}초")
    print(f"  예측 소요시간: {pred:.2f}초")
    print()

    # ==========================================================
    # 시나리오 3: 연속 추론 루프 (정차역 포함)
    #
    # 핵심 패턴:
    #   ① pred = predictor.predict(history_buffer[-4:], date_str)
    #   ② current_sec += pred           ← 항상 동일 (정차/비정차 무관)
    #   ③ entry = (to_hms(current_sec), next_circuit, sch_arrival_sec - current_sec)
    #   ④ history_buffer.append(entry)
    # ==========================================================
    print("=" * 60)
    print("시나리오 3: 연속 추론 루프 (정차역 포함)")
    print("=" * 60)
    print()
    print("  A0033 열차가 오송역 부근을 지나는 구간 시뮬레이션.")
    print("  E_T_2415H는 오송역 정차 궤도회로 → predict()가 자동으로")
    print("  스케줄 정차시간(주행 포함)을 반환합니다.")
    print()

    # 경로: 역간(본선) → 오송역 플랫폼(정차) → 역간(본선)
    route = [
        "E_T_2415D",   # INTERSTATION
        "E_T_2415E",   # INTERSTATION
        "E_T_2415F",   # INTERSTATION
        "E_T_2415H",   # 오송역 정차TC (stop_tc_map) ← 자동 정차시간
        "E_T_2415J",   # INTERSTATION
        "E_T_2415M",   # INTERSTATION
    ]

    # A0033 종착역 = 부산 15:58:00 = 57480초
    sch_arrival_sec = 57480

    # 현재 시각: 14:08:00, E_T_2415D 진입
    current_sec = 50880.0

    # 이전 이력 3개 + 현재 1개로 history_buffer 초기화
    history_buffer = [
        ("14:07:00", "E_T_2415A", sch_arrival_sec - 50820.0),
        ("14:07:25", "E_T_2415B", sch_arrival_sec - 50845.0),
        ("14:07:50", "E_T_2415C", sch_arrival_sec - 50870.0),
        ("14:08:00", "E_T_2415D", sch_arrival_sec - 50880.0),
    ]

    print(f"  경로: {' -> '.join(route)}")
    print(f"  종착역 스케줄: {to_hms(sch_arrival_sec)} ({sch_arrival_sec}초)")
    print()

    for step, circuit_id in enumerate(route):
        # 1. 예측: predict()는 정차역이면 스케줄상의 정차시간을 자동으로 반환, 정차역이 아니면 모델 예측값 반환
        pred = predictor.predict(history_buffer[-4:], date_str)

        # 출력용: 정차역 여부 확인
        dwell = predictor._get_dwell_for_circuit(circuit_id)
        if dwell is not None:
            method = f"정차시간 자동 ({dwell:.0f}초), 정차시간에 주행시간도 포함된다고 가정"
        else:
            method = "모델 예측"

        print(f"  [{step+1}] {circuit_id:14s} | "
              f"진입: {to_hms(current_sec)} | "
              f"잔여: {sch_arrival_sec - current_sec:7.0f}초 | "
              f"예측: {pred:6.1f}초 | {method}")

        # 2. 시각 갱신: 정차/비정차 구분 없이 항상 동일
        current_sec += pred

        # 3. 다음 궤도회로 이력 생성 → history_buffer에 추가
        if step + 1 < len(route):
            next_circuit = route[step + 1]
            remain = sch_arrival_sec - current_sec
            entry = (to_hms(current_sec), next_circuit, remain)
            history_buffer.append(entry)
            # entry = ("14:08:25", "E_T_2415E", 6575.0) 형태
            #   time_str:   predict()로 갱신된 진입시각
            #   circuit_id: 다음 궤도회로 ID
            #   remain_sec: 스케줄 종착시각 - 현재시각

    print()
    print(f"  시뮬레이션 종료: {to_hms(current_sec)}")
    print()

    # ==========================================================
    # 시나리오 4: 시뮬레이터 콜백 함수 패턴
    # ==========================================================
    print("=" * 60)
    print("시나리오 4: 시뮬레이터 콜백 함수 패턴")
    print("=" * 60)
    print()
    print("아래 코드를 참고하세요:")
    print()
    print("""
    # 열차별 이력 관리
    train_histories = {}
    train_sch_departure = {}   # {train_id: 스케줄 출발시각(초)}
    train_sch_arrival   = {}   # {train_id: 스케줄 종착시각(초)}

    def on_train_depart(train_id, circuit_id, actual_sec, date_str):
        \"\"\"열차 출발 시 호출. 이력 버퍼 초기화 (패딩 3개 + 실제 1개).\"\"\"
        predictor.set_train(train_no=train_id, date_str=date_str)

        sch_fst_sec = train_sch_departure[train_id]
        sch_arr_sec = train_sch_arrival[train_id]

        pad  = (to_hms(sch_fst_sec), circuit_id, sch_arr_sec - sch_fst_sec)
        real = (to_hms(actual_sec),  circuit_id, sch_arr_sec - actual_sec)
        train_histories[train_id] = [pad, pad, pad, real]

        pred = predictor.predict(train_histories[train_id][-4:], date_str)
        # 다음 이벤트 시각 = actual_sec + pred
        return pred

    def on_train_enter_circuit(train_id, circuit_id, current_sec, date_str,
                               dwell_override=None):
        \"\"\"새 궤도회로 진입 시 호출.

        ① history_buffer에 새 이력 추가:
            time_str   = to_hms(current_sec)         <- 진입시각
            circuit_id = 진입한 궤도회로 ID
            remain_sec = sch_arrival_sec - current_sec  <- 잔여시간

        ② predict() 호출:
            - 정차역 PLATFORM -> 스케줄 정차시간 (주행시간 포함된다고 가정, 자동으로 반환)
            - 비정차 궤도회로  -> 모델 예측 (주행시간)
            - dwell_override  -> 수동 정차시간 (직접 반환)

        ③ 다음 이벤트 시각 = current_sec + pred
        \"\"\"
        sch_arr_sec = train_sch_arrival[train_id]
        remain_sec = sch_arr_sec - current_sec

        train_histories[train_id].append(
            (to_hms(current_sec), circuit_id, remain_sec)
        )

        pred = predictor.predict(
            train_histories[train_id][-4:], date_str,
            dwell_override=dwell_override,
        )
        # 다음 이벤트 시각 = current_sec + pred
        return pred
    """)


if __name__ == "__main__":
    main()
