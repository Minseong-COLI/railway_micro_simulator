"""철도 TMS AI 마이크로 시뮬레이터 엔트리 포인트"""

import argparse
import json
import os
import time
from datetime import datetime

from src.config import SimulationConfig
from src.core.event_manager import EventManager
from src.core.initializer import Initializer
from src.core.simulator import Simulator
from src.history.simulation_history import SimulationHistory
from src.logic.route_decision import RouteDecision
from src.logic.route_strategies import AllPermitStrategy
from src.logic.track_circuit_graph import TrackCircuitGraph
from src.prediction.random_model import RandomModel
from src.runtime.infra_manager import InfraManager
from src.runtime.train_manager import TrainManager


def main():
    parser = argparse.ArgumentParser(description="철도 TMS AI 마이크로 시뮬레이터")
    parser.add_argument("--static-data", default="data/static", help="형상 정보 디렉토리")
    parser.add_argument("--schedule", default="data/schedule/train_schedule.json", help="열차 스케줄 파일")
    parser.add_argument("--output", default="output", help="결과 출력 디렉토리")
    parser.add_argument("--max-events", type=int, default=None, help="최대 이벤트 수")
    parser.add_argument("--seed", type=int, default=42, help="랜덤 시드")
    parser.add_argument(
        "--model", choices=["random", "lstm", "physics"], default="random",
        help="예측 모델 선택 (random: 랜덤 속도, lstm: LSTM 예측모델, physics: 물리 엔진 모델)",
    )
    parser.add_argument("--date", default="2025-03-06", help="시뮬레이션 날짜 YYYY-MM-DD (LSTM 모델용)")
    parser.add_argument(
        "--weights-dir", default="prediction_model/v8/weights",
        help="LSTM 모델 가중치 디렉토리",
    )
    parser.add_argument(
        "--incidents", default=None,
        help="이례상황 시나리오 JSON 파일 경로",
    )
    parser.add_argument(
        "--device", default="auto", choices=["auto", "cpu", "cuda"],
        help="LSTM 모델 실행 디바이스 (auto: GPU 가능하면 사용, 기본: auto)",
    )
    args = parser.parse_args()

    config = SimulationConfig(
        static_data_path=args.static_data,
        schedule_path=args.schedule,
        max_events=args.max_events,
    )

    # 모듈 생성
    em = EventManager()
    tm = TrainManager()
    im = InfraManager()
    tg = TrackCircuitGraph()
    hist = SimulationHistory()

    # 초기화
    init = Initializer(em, tm, im, tg)
    init.initialize(config)

    # 예측 모델 및 디바이스 결정
    if args.model == "lstm":
        if args.device == "auto":
            try:
                import torch
                device = "cuda" if torch.cuda.is_available() else "cpu"
            except ImportError:
                device = "cpu"
        else:
            device = args.device
            
        from src.prediction.lstm_model import LSTMModel
        model = LSTMModel(
            weights_dir=args.weights_dir,
            date_str=args.date,
            device=device,
        )
        print(f"예측 모델: LSTM (weights={args.weights_dir}, date={args.date}, device={device})")
    elif args.model == "physics":
        from src.prediction.physics_model import PhysicsModel
        model = PhysicsModel(im)
        print(f"예측 모델: Physics")
    else:
        model = RandomModel(im, seed=args.seed)
        print(f"예측 모델: Random (seed={args.seed})")

    # 진로 판단
    strat = AllPermitStrategy()
    routes_path = os.path.join(args.static_data, "routes.json")
    if os.path.exists(routes_path):
        strat.load_routes(routes_path)
    rd = RouteDecision(im, tg, strat)

    precomputed_count = sum(
        1 for t in tm.get_all_trains()
        if t.schedule and t.schedule.route_track_list
    )
    if precomputed_count:
        print(f"진로 판단: 사전계산 경로 {precomputed_count}대 + AllPermitStrategy 폴백")
    else:
        print("진로 판단: AllPermitStrategy")

    # 시뮬레이터
    sim = Simulator(
        config=config,
        event_manager=em,
        train_manager=tm,
        infra_manager=im,
        track_graph=tg,
        prediction_model=model,
        history=hist,
        route_decision=rd,
    )

    # 이례상황 로드
    if args.incidents:
        from src.models.incident import Incident
        with open(args.incidents, encoding="utf-8") as f:
            inc_data = json.load(f)
        incidents = []
        for item in inc_data.get("incidents", []):
            incidents.append(Incident(
                id=item["id"],
                type=item["type"],
                trigger_time=datetime.fromisoformat(item["trigger_time"]),
                duration_seconds=item["duration_seconds"],
                description=item.get("description", ""),
                target_train=item.get("target_train"),
                target_tc=item.get("target_tc"),
                target_tcs=item.get("target_tcs", []),
                speed_factor=item.get("speed_factor", 0.5),
            ))
        sim.register_incidents(incidents)
        print(f"이례상황: {len(incidents)}건 로드")
        for inc in incidents:
            print(f"  [{inc.id}] {inc.type}: {inc.description} @ {inc.trigger_time.strftime('%H:%M:%S')} ({inc.duration_seconds}초)")

    # 실행
    print(f"시뮬레이션 시작: 열차 {tm.train_count}대, 궤도 {im.track_circuit_count}개, 역 {im.station_count}개")
    start = time.time()
    sim.run()
    elapsed = time.time() - start

    # 결과 저장
    hist.save(args.output)
    summary = hist.summary()

    print(f"시뮬레이션 완료: {elapsed:.2f}초")
    print(f"  처리 이벤트: {sim.event_count}")
    print(f"  완주 열차: {summary['total_trains_completed']}/{tm.train_count}")
    print(f"  역 정차: {summary['total_stops']}회")
    print(f"  지연 알람: {summary['total_delay_alarms']}회")
    print(f"  궤도 상태변화: {summary['total_lncr_changes']}회")
    if "total_incidents" in summary:
        print(f"  이례상황: {summary['total_incidents']}건")
    print(f"  결과 저장: {args.output}/")


if __name__ == "__main__":
    main()
