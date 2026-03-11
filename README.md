# 철도 TMS AI 마이크로 시뮬레이터

철도 관제 시스템(TMS)의 열차 운행을 **이산사건 시뮬레이션(DES)** 방식으로 모사하는 Python 기반 마이크로 시뮬레이터.

## 주요 기능

- **이벤트 기반 시뮬레이션** — heapq 기반 이벤트 큐로 궤도회로(Track Circuit) 단위 열차 이동 추적
- **열차 상태 머신** — READY → RUNNING → STAY/STOP → END 상태 전이
- **다중 예측 모델** — RandomModel(랜덤 속도), LSTMModel(학습된 AI 모델) 교체 가능 (Strategy 패턴)
- **진로 판단** — 사전계산 경로 + AllPermitStrategy 폴백, AI 전략 교체 가능
- **이례상황 주입** — 비상정차 / 궤도 장애 / 서행 운전 시나리오 JSON 기반 주입
- **열차운행선도(TG) 시각화** — 시간-거리 다이어그램, 정차 분리, 스케줄 오버레이, 거리 보정
- **웹 서비스** — React + FastAPI 기반 시각화 대시보드 (TG, 열차 목록, 이례상황 편집, 결과 조회)

## 시뮬레이션 범위

- 구간: **광명 ↔ 대전** (궤도회로 706개, 역 4개)
- 열차: 108대 (KTX, 상/하행)

## 빠른 시작

```bash
# 환경 설정
conda activate microsim
pip install -r requirements.txt

# 시뮬레이션 실행
python main.py

# 결과 확인
cat output/summary.json

# 열차운행선도(TG) 시각화
python utils/plot_tg.py --from-output
```

## CLI 사용법

### 시뮬레이션 실행

```bash
python main.py [옵션]
```

| 옵션              | 기본값                                | 설명                               |
| ----------------- | ------------------------------------- | ---------------------------------- |
| `--model`       | `random`                            | 예측 모델:`random` 또는 `lstm` |
| `--seed`        | `42`                                | 랜덤 시드 (재현성 보장)            |
| `--max-events`  | 제한없음                              | 최대 처리 이벤트 수                |
| `--incidents`   | None                                  | 이례상황 시나리오 JSON 경로        |
| `--date`        | `2025-03-06`                        | 시뮬레이션 날짜 (LSTM용)           |
| `--weights-dir` | `prediction_model/v8/weights`       | LSTM 가중치 디렉토리               |
| `--static-data` | `data/static`                       | 형상 정보 디렉토리                 |
| `--schedule`    | `data/schedule/train_schedule.json` | 열차 스케줄                        |
| `--output`      | `output`                            | 결과 출력 디렉토리                 |

```bash
# LSTM 예측 모델로 실행
python main.py --model lstm

# 이례상황 시나리오 적용
python main.py --incidents data/incidents/example_incidents.json

# 디버깅: 이벤트 1000개 제한
python main.py --max-events 1000
```

### 열차운행선도(TG) 시각화

```bash
python utils/plot_tg.py --from-output                          # 기존 결과로 TG 생성
python utils/plot_tg.py --from-output --trains A0001,A0005     # 특정 열차만
python utils/plot_tg.py --from-output --calibrate --split-dwell --show-schedule  # 전체 옵션
```

### 테스트

```bash
python -m pytest tests/ -v          # 전체 (89개)
python -m pytest tests/test_phase5.py -v  # 특정 모듈
```

## 출력 결과

`output/` 디렉토리에 생성:

| 파일                        | 내용                                          |
| --------------------------- | --------------------------------------------- |
| `summary.json`            | 총 이벤트 수, 완주 열차 수, 정차 횟수 등 요약 |
| `event_log.json`          | 전체 궤도 통과 이벤트 로그                    |
| `lncr_occupancy_log.json` | 궤도 점유/해제 이력                           |
| `stop_records.json`       | 역 정차 기록 (도착/출발 시각)                 |
| `train_end_records.json`  | 열차별 완주 시각                              |
| `delay_alarms.json`       | 장시간지연 알람 기록                          |
| `incident_log.json`       | 이례상황 이력 (`--incidents` 사용 시)       |
| `train_graph.png`         | 열차운행선도 (`plot_tg.py` 실행 시)         |

## 프로젝트 구조

```
80.micro_simulator/
├── main.py                  # 엔트리 포인트
├── src/                     # 시뮬레이터 소스
│   ├── models/              #   데이터 모델 (dataclass)
│   ├── core/                #   시뮬레이션 코어 (Simulator, Initializer, EventManager)
│   ├── runtime/             #   런타임 관리 (TrainManager, InfraManager)
│   ├── logic/               #   비즈니스 로직 (RouteDecision, TrackCircuitGraph)
│   ├── prediction/          #   예측 모델 (RandomModel, LSTMModel)
│   └── history/             #   시뮬레이션 이력
├── data/
│   ├── static/              # 형상 정보 (궤도, 역, PIT, 진로)
│   ├── schedule/            # 열차 스케줄
│   └── incidents/           # 이례상황 시나리오
├── tests/                   # pytest 테스트 (89개)
├── utils/                   # 유틸리티 (TG 시각화, 데이터 생성)
├── output/                  # 시뮬레이션 결과 출력
├── prediction_model/        # LSTM 예측 모델 가중치
├── web/                     # 웹 서비스 (React + FastAPI)
│   ├── backend/             #   FastAPI 서버
│   └── frontend/            #   React SPA
├── plan/                    # 시뮬레이터 설계 문서
└── doc/                     # 참고 문서
```

## 아키텍처

```
main.py
  ├── SimulationConfig          설정
  ├── Initializer               데이터 로드 + 초기 이벤트 시딩
  │     ├── InfraManager        궤도/역 관리
  │     ├── TrainManager        열차 생성/관리
  │     └── TrackCircuitGraph   PIT 연결 그래프
  ├── RandomModel / LSTMModel   통과 시간 예측 (Strategy 패턴)
  ├── RouteDecision             진로 판단 (Strategy 패턴)
  │     └── AllPermitStrategy
  └── Simulator                 이벤트 루프
        └── SimulationHistory   이력 기록 → output/
```

**설계 패턴:**

- **DES** — heapq 기반 이벤트 큐, 시간순 처리
- **Strategy 패턴** — 예측 모델(`PredictionModel`), 진로 전략(`RouteStrategy`) 교체 가능
- **의존성 주입** — Simulator가 모든 모듈을 생성자에서 주입받음

## 웹 서비스

React 18 + Vite + FastAPI 기반 시각화 대시보드. 시뮬레이션 실행부터 결과 분석까지 웹 UI로 제공한다.

### 주요 화면

| 화면                          | 설명                                                                                                                                                                                           |
| ----------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **TG (열차운행선도)**   | D3.js SVG 기반 시간-거리 다이어그램. 줌/팬, Voronoi 호버 툴팁, 방향별 필터, 이례상황 오버레이, 단일열차 상세 패널, 거리 보정(calibrate), 정차 분리(split-dwell), 스케줄 오버레이, PNG 다운로드 |
| **LS (선로현황도)**     | 관제 스타일 다크 UI. DOWN/UP 주행선 궤도 블록, 열차 위치 실시간 표시, 시간 슬라이더(자동재생 x1~x30), 이례상황 어노테이션, 정차 TC 수직 분기                                                   |
| **Results (결과 조회)** | 요약 카드(5종), 정차 기록/지연 알람/이벤트 로그/이례상황 이력 탭 테이블, CSV 다운로드(BOM UTF-8)                                                                                               |
| **SimulationControl**   | 모델(Random/LSTM) 선택, 시드/날짜 설정, 열차 필터, 이례상황 편집(3종 타입별 동적 폼), 파일 저장/불러오기                                                                                       |

### 기술 스택

| 계층       | 기술                       | 비고                                          |
| ---------- | -------------------------- | --------------------------------------------- |
| 프론트엔드 | React 18 +**Vite 6** | JavaScript (TypeScript 미사용), SPA           |
| 상태관리   | Zustand 5                  | hooks 기반 경량 스토어                        |
| 시각화     | D3.js 7 (SVG)              | TG/LS 커스텀 차트                             |
| 라우팅     | React Router 6             | TG / LS / Results 페이지                      |
| 아이콘     | Lucide React               | 중앙 관리 (`src/utils/icons.js`)            |
| 백엔드     | FastAPI + Uvicorn          | 비동기, 자동 OpenAPI 문서 (`/docs`)         |
| 실시간     | WebSocket                  | LSTM 모델 실행 시 진행률 + TG 실시간 스트리밍 |
| 저장소     | In-memory dict             | 연구 도구, DB 불필요 (최대 20건 유지)         |
| 배포       | Docker multi-stage         | Node 빌드 → Python 런타임, torch CPU-only    |

### 실행 방법

**개발 모드** (HMR 지원):

```bash
# 백엔드 (포트 8000)
cd web/backend && uvicorn app.main:app --reload --port 8000

# 프론트엔드 (포트 5173 → 백엔드 8000 프록시)
cd web/frontend && npm install && npm run dev
```

Vite 개발 서버가 `/api/*` 와 `/ws/*` 요청을 백엔드(8000)로 프록시한다.

**Docker (프로덕션)**:

```bash
cd web && docker compose up --build          # 포트 8000
PORT=8001 docker compose up -d --build       # 포트 변경
```

Multi-stage 빌드: Node 20에서 Vite 빌드 → Python 3.11 런타임에서 FastAPI가 정적 파일 + SPA fallback 서빙.

**GPU Docker** (CUDA 지원):

```bash
cd web && docker compose -f docker-compose.gpu.yml up --build
```

### API 엔드포인트

| 그룹        | 엔드포인트                                           | 설명                      |
| ----------- | ---------------------------------------------------- | ------------------------- |
| 정적 데이터 | `GET /api/static/stations`                         | 역 목록                   |
|             | `GET /api/static/track_circuits`                   | 궤도회로 706개            |
|             | `GET /api/static/track_layout`                     | 선로 배치                 |
|             | `GET /api/static/schedules`                        | 열차 스케줄               |
| 시뮬레이션  | `POST /api/simulations`                            | 시뮬레이션 실행           |
|             | `GET /api/simulations`                             | 실행 이력 목록            |
|             | `GET /api/simulations/{id}`                        | 상태 조회                 |
|             | `DELETE /api/simulations/{id}`                     | 결과 삭제                 |
| 결과        | `GET /api/simulations/{id}/results/summary`        | 요약 통계                 |
|             | `GET /api/simulations/{id}/results/tg_data`        | TG 시각화 데이터          |
|             | `GET /api/simulations/{id}/results/state_at?time=` | 특정 시각 상태           |
|             | `GET /api/simulations/{id}/results/stop_records`   | 정차 기록                 |
|             | `GET /api/simulations/{id}/results/event_log`      | 이벤트 로그               |
|             | `GET /api/simulations/{id}/results/delay_alarms`   | 지연 알람                 |
|             | `GET /api/simulations/{id}/results/incident_log`   | 이례상황 이력             |
| 이례상황    | `GET /api/incidents/files`                         | 저장된 시나리오 목록      |
|             | `POST /api/incidents/files/{name}`                 | 시나리오 저장             |
|             | `DELETE /api/incidents/files/{name}`               | 시나리오 삭제             |
| WebSocket   | `WS /ws/simulations/{id}/live`                     | LSTM 실행 실시간 스트리밍 |

API 문서: http://localhost:8000/docs (Swagger UI)

### 웹 디렉토리 구조

```
web/
├── docker-compose.yml          # 프로덕션 배포
├── docker-compose.gpu.yml      # GPU 지원 배포
├── Dockerfile                  # Multi-stage (Node 빌드 → Python 런타임)
├── backend/
│   ├── pyproject.toml          # FastAPI, Uvicorn, Pydantic
│   └── app/
│       ├── main.py             # FastAPI app, CORS, SPA fallback
│       ├── config.py           # 설정 (포트, 시뮬레이터 경로)
│       ├── routers/            # API 라우터 (simulation, results, static_data, incidents, stream)
│       ├── services/           # 비즈니스 로직 (simulator_service, tg_data_service, ls_data_service)
│       └── models/schemas.py   # Pydantic 스키마 (15+)
├── frontend/
│   ├── package.json            # React 18, D3, Zustand, Lucide, Vite 6
│   ├── vite.config.js          # 프록시 설정 (/api→8000, /ws→ws://8000)
│   └── src/
│       ├── api/                # API 클라이언트 (fetchJSON, WebSocket)
│       ├── store/              # Zustand 스토어 (simulation, toast)
│       ├── components/         # React 컴포넌트
│       │   ├── tg/             #   TG: TGCanvas, TGControls, TGTooltip, TrainDetailPanel
│       │   ├── ls/             #   LS: LSCanvas, TimeSlider, LSInfoPanel
│       │   └── results/        #   Results: SummaryCards, 테이블 4종
│       ├── pages/              # TG, LS, Results 페이지
│       └── utils/              # icons, time, color, csv
└── plan/                       # 웹 설계 문서 (5개)
```

## 확장 포인트

### 예측 모델 교체

```python
from src.prediction.base import PredictionModel

class AIModel(PredictionModel):
    def predict_travel_time(self, train, target_lncr, prev_lncr=None) -> float:
        return predicted_seconds  # AI 추론 로직
```

### 진로 전략 교체

```python
from src.logic.route_decision import RouteStrategy

class AIRouteStrategy(RouteStrategy):
    def decide(self, train, current_lncr, infra_mgr, track_graph) -> RouteResult:
        return RouteResult(permitted=True, track_list=[...])
```

## 요구사항

- Python 3.10+
- conda 환경: `microsim`
- 주요 패키지: `matplotlib`, `pytest`, `torch`, `numpy`, `holidayskr`

```bash
pip install -r requirements.txt
```

## 라이선스

내부 사용, 비공개
