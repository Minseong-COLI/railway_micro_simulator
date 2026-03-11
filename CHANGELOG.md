# 변경 이력 (Changelog)

> 코드 수정 시 반드시 이 파일에 항목을 추가할 것.
> 최신 항목이 아래에 위치 (시간순 append).

---

## 2026-03-05

### 초기 설계 문서 작성
- **작업**: `plan/` 디렉토리에 14개 설계 문서 작성
- **파일**: `plan/00_overview.md` ~ `plan/13_data_requirements.md`
- **내용**: 프로젝트 목적, 아키텍처, 데이터 모델, 이벤트 시스템, 시뮬레이션 코어, 인프라, 열차, 진로, PIT 그래프, 예측 모델, 히스토리, 디렉토리 구조, 구현 단계, 데이터 요구사항

### 설계 변경: 초기 제약 반영
- **작업**: 신호기/선로전환기 제외, 물리모델→RandomModel, 진로판단→Strategy 패턴으로 설계 변경
- **파일**: `plan/00_overview.md`, `plan/07_route_decision.md`, `plan/09_prediction_model.md`
- **이유**: 초기 데이터에 신호기/전환기 정보 없음, 물리 모델 대신 예측 모델 사용

---

## 2026-03-06

### 데이터 생성 계획 + 스크립트 구현
- **작업**: 원시 데이터(SQL, CSV, SH)에서 시뮬레이터 입력 JSON 생성
- **파일 (신규)**:
  - `plan/14_data_generation.md` — 데이터 생성 계획서
  - `utils/data_generator/gen_track_circuits.py` — 궤도회로 정보 생성
  - `utils/data_generator/gen_stations.py` — 역 정보 생성
  - `utils/data_generator/gen_pit_table.py` — PIT 테이블 생성
  - `utils/data_generator/gen_routes.py` — 진로 정보 생성
  - `utils/data_generator/gen_schedule.py` — 열차 스케줄 생성
- **파일 (생성된 데이터)**:
  - `data/static/track_circuits.json` — 706개 궤도회로
  - `data/static/stations.json` — 4개 역 (광명, 대전조차장, 대전, 서대전)
  - `data/static/pit_table.json` — 433개 PIT 엔트리
  - `data/static/routes.json` — 자동 생성 진로
  - `data/schedule/train_schedule.json` — 열차 스케줄

### Phase 1 완료: 기반 구조
- **작업**: 데이터 모델 7개 + EventManager 구현
- **파일 (신규)**:
  - `src/models/event.py` — Event dataclass (type, time, trn_no, lncr_nm)
  - `src/models/train.py` — Train, TrainSchedule, TrainState dataclass
  - `src/models/infra.py` — TrackCircuit, Station dataclass
  - `src/models/route.py` — Route, RouteResult dataclass
  - `src/models/pit.py` — PITEntry dataclass
  - `src/core/event_manager.py` — heapq 기반 이벤트 큐
  - `src/config.py` — SimulationConfig
  - `tests/test_phase1.py` — 15개 테스트

### Phase 2 완료: 인프라 + 열차 관리
- **작업**: InfraManager, TrainManager, TrackCircuitGraph 구현
- **파일 (신규)**:
  - `src/runtime/infra_manager.py` — JSON 로드, 궤도 점유/해제/잠금
  - `src/runtime/train_manager.py` — 스케줄 로드, 열차 생성/조회
  - `src/logic/track_circuit_graph.py` — PIT 로드, 다음 궤도/분기점/종단 판단
  - `tests/test_phase2.py` — 22개 테스트 (누적)

### Phase 3 완료: 시뮬레이션 코어
- **작업**: PredictionModel, RandomModel, SimulationHistory, Initializer, Simulator 구현
- **파일 (신규)**:
  - `src/prediction/base.py` — PredictionModel ABC
  - `src/prediction/random_model.py` — 궤도 길이 기반 랜덤 속도, seed 지원
  - `src/history/simulation_history.py` — 이벤트/정차/완료/지연 기록, 6종 JSON 출력
  - `src/core/initializer.py` — 형상 로드 + 스케줄 로드 + 초기 이벤트 시딩
  - `src/core/simulator.py` — evt_step, handle_lncr_end, handle_long_delay_check
  - `tests/test_phase3.py` — 14개 테스트

### Phase 4 완료: 진로 판단
- **작업**: RouteStrategy ABC, AllPermitStrategy, RouteDecision, Simulator 진로판단 통합
- **파일 (신규)**:
  - `src/logic/route_strategies.py` — AllPermitStrategy (모든 진로 허가)
  - `src/logic/route_decision.py` — Strategy 패턴 Context 클래스
  - `tests/test_phase4.py` — 8개 테스트
- **파일 (수정)**:
  - `src/core/simulator.py` — 진로 트리거 궤도 체크, 분기 구간 처리 추가

### 통합 시뮬레이션 + 버그 수정
- **작업**: main.py 작성, 통합 실행 시 발견된 버그 수정
- **파일 (신규)**: `main.py`
- **파일 (수정)**: `src/core/simulator.py`
- **버그 수정**:
  - 역방향 진로 선택 오류: DOWN 열차가 UP 방향 진로를 선택하는 문제
  - PIT 종단 END 전이: 다음 궤도가 없으면 열차를 END 상태로 전이

### Phase 5 완료: 고도화
- **작업**: STAY 깨우기, 다중 궤도 점유, peek/consume 패턴, stale 이벤트 가드
- **파일 (수정)**:
  - `src/core/simulator.py`:
    - `_wake_stay_trains()`: 전방 열차 통과 후 STAY 열차 재개
    - `_release_tail_tracks()`: 200m 기반 꼬리 궤도 해제
    - peek/consume 패턴: `next_lncr_queue` 큐 소실 버그 수정. 큐에서 꺼내기 전에 peek하고, 진행 가능할 때만 consume
    - stale 이벤트 가드: 이벤트의 lncr_nm과 열차의 현재 lncr_nm 불일치 시 무시
- **파일 (신규)**: `tests/test_phase5.py` — 16개 테스트
- **결과**: 80/80 전원 완주 (당시 데이터 기준)

### LSTM 예측 모델 연동
- **작업**: LSTMModel 어댑터 구현, CLI 모델 선택 옵션 추가
- **파일 (신규)**:
  - `src/prediction/lstm_model.py` — TrainPredictor 래핑, history buffer 관리
- **파일 (수정)**:
  - `main.py` — `--model {random,lstm}`, `--date`, `--weights-dir` CLI 인자 추가
  - `utils/plot_tg.py` — `--model`, `--date`, `--weights-dir` 옵션 추가
  - `doc/USER_GUIDE.md` — LSTM 모델 사용법 섹션 추가

### 다중정차 버그 수정 + TG split-dwell 재구현
- **작업**: 한 역에서 중복 정차하는 버그 수정, TG 정차시간 분리 시각화 재구현
- **파일 (수정)**:
  - `src/core/simulator.py` — `stopped_stations: set` 추가하여 역당 1회만 정차
  - `utils/plot_tg.py`:
    - `_build_split_dwell_points()`: DOC_02 기반 정차시간 분리 재구현
    - 정차 감지 방법 2가지: (1) stop_tc_map 매칭 (2) 역진입 감지 (stn_cd 변화)
    - 스케줄 오버레이 전구간 표시

### PIT 연결점 조사
- **작업**: 4개 고속선 세그먼트 분리 원인 분석
- **파일 (신규)**: `temp/PIT_연결점_조사_보고서.md`
- **발견**: `tb_capit.sql`의 prev/next는 선로전환기 위치 기반 인접관계이지 방향 정보가 아님. 역 내부 궤도별 방향 규약이 불일치하여 blanket reversal로 해결 불가

### TG split-dwell 역진입 감지 추가 + 스케줄 자정넘김 처리
- **파일 (수정)**:
  - `utils/plot_tg.py`:
    - `_build_split_dwell_points()`: 역진입 감지 방식 추가 (tc_stn_cds 기반), 65→84건 감지
    - `load_rawdata_schedule_lines()`: 자정넘김 시 +1일 day_offset 처리
    - `_build_schedule_points()`: 동일 로직 적용

### 사전계산 경로 방식 구현 (Phase 5.5)
- **배경**: PIT 방향 규약 불일치로 일반선(대전조차장/대전) 통과 불가 → 열차별 사전계산 경로 도입
- **파일 (신규)**:
  - `utils/data_generator/parse_train_routes.py` — `.sh` 파일(Redis ZADD 형식) 파서. 108개 열차 파싱, 68개 스케줄 매칭
- **파일 (수정)**:
  - `utils/data_generator/gen_schedule.py`:
    - `build_platform_set()` 추가: `rawdata/master_tc_stop.csv`에서 {역명: set(플랫폼 궤도명)} 구성
    - `find_platform_in_route()` 추가: 첫 정차역 플랫폼 궤도를 경로에서 찾아 경로를 그 지점부터 trim
    - `load_precomputed_routes()` 추가: `.sh` 파일 로드
    - `generate_schedule()`: 사전계산 경로 로드, 경로없는 열차 제외, `route_track_list` 필드 생성
  - `src/models/train.py`:
    - `TrainSchedule` dataclass에 `route_track_list: list[str]` 필드 추가
  - `src/runtime/train_manager.py`:
    - `load_schedules()`에서 `route_track_list` 파싱 추가
  - `src/core/initializer.py`:
    - `from collections import deque` 추가
    - `_seed_initial_event()`: `route_track_list` 있으면 `train.next_lncr_queue = deque(route_track_list[1:])` 초기화
  - `src/core/simulator.py`:
    - `handle_lncr_end()` 진로판단 분기: `train.next_lncr_queue`가 비어있을 때만 `route_decision` 호출 (사전계산 경로 가드)
  - `main.py`:
    - AllPermitStrategy 항상 로드 (폴백용)
    - 사전계산 경로 열차 수 표시
  - `utils/plot_tg.py`:
    - 사전계산 경로 감지 → `rd=None` 설정
- **파일 (수정 — 테스트)**: `tests/test_phase2.py`, `tests/test_phase3.py`, `tests/test_phase4.py`, `tests/test_phase5.py`
  - 데이터 변경으로 기대값 갱신: 80→68 열차, 1663→706 궤도, 977→433 진로, 9→4 역
- **파일 (수정 — 문서)**:
  - `PROGRESS.md` — Phase 5.5 추가, 진정한 시뮬레이터 복귀 로드맵 섹션 추가
  - `plan/00_overview.md` — "사전계산 경로 사용" 제약 추가
  - `plan/12_implementation_phases.md` — Phase 5.5 추가
  - `plan/13_data_requirements.md` — `route_track_list` 필드 문서화
  - `doc/USER_GUIDE.md` — 데이터 수량 갱신 (706 궤도, 4 역, 433 진로, 68 열차), schedule 포맷에 route_track_list 추가
- **결과**: 68/68 전원 완주 (DOWN 33 + UP 35), 지연 알람 0회, 테스트 75개 통과
- **제외 열차 12대**: A0031, A0069, A0071, A0073, A0117, A0119, A0191, A0068, A0070, A0106, A0110, A0192 (사전계산 경로 없음)

### 주요 버그/이슈 해결 과정 (사전계산 경로 구현 중)

#### 1차 실행: 49/80 완주 (31 DOWN 멈춤)
- **원인**: A0191 (사전계산 경로 없음)이 PIT 경유 일반선 진입 → 011621_TK_DN3BT 막다른 궤도 도달 → 011621_TK_23AT 점유 → 후속 DOWN 열차 전부 STAY
- **수정**: 사전계산 경로 없는 열차를 시뮬레이션에서 제외 (사용자 지시)

#### start_lncr 오류
- **원인**: `start_lncr = route[0]` (E_T_0403A, 접근 궤도)을 시작점으로 사용 → 실제 출발점은 첫 정차역 플랫폼 궤도여야 함
- **수정**: `find_platform_in_route()` 추가. `rawdata/master_tc_stop.csv`의 플랫폼 궤도를 경로에서 찾아 trim

#### 테스트 실패 9건
- **원인**: 데이터 변경(80→68 열차 등)으로 하드코딩된 기대값 불일치
- **수정**: 테스트 4개 파일의 기대값 갱신

### TG 시각화 수정: UP열차 계단형 + 스케줄 부산 확장 문제
- **증상**:
  1. UP 열차가 빨간색 계단(staircase)으로 표시됨 (단조감소가 아님)
  2. `--y-axis index` 스케줄 오버레이가 부산까지 확장됨 (광명-대전만 표시해야)
- **원인 분석**:
  1. `build_track_maps()` Phase 1이 DOWN 방향 PIT chain(E_T_0417J → next_down[0])만 추적. UP 열차가 사용하는 168개 E_T_ 궤도는 DOWN chain에 없어서 Phase 3 fallback(역-수준 거리)만 적용. 같은 역 내 궤도가 모두 동일 거리 → 계단형
  2. 일반선 궤도(011621_*, 011668_*)는 BFS로 비단조적 거리 할당 → 계단형
  3. `build_schedule_stn_map()`이 rawdata의 모든 역(서울~부산) 거리를 `stn_y_map`에 추가 → 스케줄 라인이 부산까지 확장
- **파일 (수정)**: `utils/plot_tg.py`
  - `build_track_maps(static_path, schedule_path=None)`:
    - **Before**: Phase 1(PIT chain) + Phase 2(BFS) + Phase 3(역-수준 fallback). DOWN chain만 추적.
    - **After**: 사전계산 경로 기반 매핑으로 전면 교체.
      - 첫 DOWN 기준 경로: 누적 거리 (광명=0 → 대전=~138km)
      - 첫 UP 기준 경로: 역방향 누적 (대전=~139km → 광명=~0km). `distance = total_len - cumulative_from_start`
      - Phase 3 fallback 유지 (잔여 궤도)
      - 인덱스: 거리순 정렬 후 순번 할당 (기존: chain 순서대로)
    - 사전계산 경로 없으면 기존 PIT chain+BFS로 폴백
  - `main()`:
    - `build_track_maps(static_path)` → `build_track_maps(static_path, schedule_path=schedule_path)` 호출 변경
    - 스케줄 역 병합 시 `max_data_dist * 1.1` 범위 초과 역 제외 (부산 등 제거)
- **검증**: UP 단조감소 확인, DOWN 단조증가 확인, 전체 열차 거리 역전 0건, 17개 역 정상 매핑, 테스트 75개 통과

### TG 시각화 수정: 정차역 뾰족한 패턴(V-shape) 제거
- **증상**: 정차역에서 거리가 급격히 올라갔다가 내려가는 뾰족한 V-shape 패턴
- **원인**: 기준 경로(첫 DOWN 1개 + 첫 UP 1개)에 없는 39개 궤도가 Phase 3 fallback으로 역-수준 거리를 받아서, 같은 역 내 다른 궤도와 최대 4.87km 거리 차이 발생
  - 예: A0004(UP) 011668_TK_5T(134.47km) → 011668_TK_N35T(139.34km) = +4.87km 점프
  - 011668_TK_5T는 A0004 전용 플랫폼으로, 기준 경로 A0002에는 없음
- **파일 (수정)**: `utils/plot_tg.py`
  - `build_track_maps()`:
    - **Before**: 첫 DOWN 경로 1개 + 첫 UP 경로 1개만 처리 → 39개 궤도 누락
    - **After**: 전체 68대 열차의 모든 경로를 순회. `_assign()`이 기존 매핑을 덮어쓰지 않으므로, 첫 기준 경로가 거리 체계를 잡고 나머지 경로가 미매핑 궤도만 보완
- **검증**: 전체 열차 거리 역전 0건 (>100m 기준)

### TG 시각화 수정: UP/DOWN 거리 불일치 + index/distance 곡선 형태 차이
- **증상 1**: UP 열차가 DOWN 열차 끝점보다 약간 위에서 시작 (0.69km gap)
- **원인 1**: DOWN 경로 총 길이(138.70km)와 UP 경로 총 길이(139.36km)가 다름. UP의 역방향 누적이 `total_up`을 기준으로 해서 DOWN과 스케일 불일치
- **증상 2**: `--y-axis index`와 `--y-axis distance`의 TG 곡선 형태가 크게 다름. 역간 비율 차이 최대 31%p
- **원인 2**: 130-140km 구간에 274개 궤도 중 226개가 미사용(일반선 내부 궤도). index 모드에서 미사용 궤도가 순번을 차지하여 일반선 구간이 전체 인덱스의 40%를 점유 (distance에서는 7%)
- **파일 (수정)**: `utils/plot_tg.py`
  - `build_track_maps()`:
    - **UP 거리 스케일링**: `total_up - cum` 대신 `max_down_dist * (1 - cum/total_up)` 사용. UP 시작점이 DOWN 끝점과 동일하게 정렬됨
    - DOWN 경로 먼저 전체 처리 → `max_down_dist` 확정 → UP 경로에 적용 (2-pass)
    - **인덱스 계산**: 경로에 실제 등장하는 410개 궤도만 거리순 정렬 후 순번 할당. 미사용 285개 궤도는 거리 비례 인덱스 보간
    - `route_track_set` 집합 추가: 모든 경로의 궤도를 수집
- **검증**:
  - UP/DOWN gap: 690m → 0m
  - 역간 비율 차이: 최대 31.1%p → 8.4%p
  - DOWN train distance vs index gap: 최대 26.3%p → 4.9%p
  - 단조성: 3대 모두 OK
  - 테스트 75개 통과

### TG 시각화: 열차별 거리보정 (`--calibrate`) 옵션 추가
- **증상**: 궤도회로 누적거리와 공식 역간거리에 최대 3.43km 차이. UP 열차가 대전 라벨보다 위에서 시작하고 광명보다 위에서 종료
- **원인**: 궤도회로 합산 거리(예: 광명→대전 134.5km)와 공식거리(137.9km)가 일치하지 않음. 열차마다 경로가 다르므로 전역 매핑으로는 보정 불가
- **해결 방법**: 열차별 piecewise linear interpolation. 경로상 역(광명=0, 천안아산=74, 오송=102.7, 대전=137.9km)을 앵커로 사용하여 TC 누적거리→공식거리 변환
- **파일 (수정)**: `utils/plot_tg.py`
  - **추가 함수**:
    - `_build_train_calibrator()`: 열차 경로의 역별 TC 누적거리↔공식거리 앵커 생성. 경로 시작/끝은 기울기 외삽
    - `_calibrate_y()`: 앵커 기반 구간별 선형보간
    - `build_train_calibrators()`: 전체 68대 calibrator 일괄 생성
  - **`plot_tg()`**: `calibrators` 파라미터 추가. 보정 데이터 있으면 `track_y_map` 대신 열차별 보정 Y 사용
  - **`_build_split_dwell_points()`**: `calibrators` 파라미터 추가. `_get_y()` 헬퍼로 보정/폴백 통합
  - **`main()`**: `--calibrate` CLI 옵션 추가. distance 모드에서만 동작, 보정 시 stn_y_map도 공식거리로 갱신
- **검증**:
  - 68대 열차 앵커 생성 성공
  - DOWN A0001: 광명(0)→천안아산(74)→오송(102.7)→대전(137.9) 정확 매핑
  - UP A0002: 대전(137.9)→오송(102.7)→천안아산(74)→광명(0) 정확 매핑
  - `--calibrate --split-dwell --show-schedule` 조합 정상 동작
  - 테스트 75개 통과

### TG calibrate 앵커 수정: stn_cd → stop TC + 스케줄 TG 좌표 수정
- **증상 1**: calibrate 앵커가 역 구내 진입점(stn_cd 첫 TC) 기준 → 승강장과 최대 2.1km 차이
- **원인 1**: `_build_train_calibrator()`가 `tcs[tc].stn_cd`로 역 위치 판단. 이는 역 구내 첫 궤도이지 승강장이 아님
- **해결 1**: `master_tc_stop.csv` 기반 stop TC를 앵커 위치로 우선 사용, 없는 역만 stn_cd 폴백
- **증상 2**: `--calibrate --show-schedule` 시 스케줄 TG가 보정 전 TC 거리 기준으로 그려짐
- **원인 2**: `rawdata_sch` 로드가 calibrate 블록보다 먼저 실행 → stn_y_map이 아직 TC 거리일 때 좌표 확정
- **해결 2**: rawdata_sch 로드를 calibrate 블록 이후로 이동
- **파일 (수정)**: `utils/plot_tg.py`
  - `_build_train_calibrator()`: `stop_tc_to_stn_cd` 파라미터 추가. stop TC 우선 탐색 후 stn_cd 폴백
  - `build_train_calibrators()`: `stop_tc_to_stn_cd` 파라미터 전달
  - `main()`:
    - stop_tc_map/avg_dwell 로드를 `split_dwell or calibrate` 조건으로 확장
    - calibrate 블록에서 stop_tc_to_stn_cd 매핑 생성 후 build_train_calibrators에 전달
    - rawdata_sch 로드를 calibrate 블록 이후로 이동
- **검증**:
  - 앵커 차이: 천안아산 71,354→73,444m (+2,090m), 대전 134,474→136,141m (+1,667m)
  - 스케줄 TG가 공식거리 기준으로 정확히 그려짐
  - 테스트 75개 통과

### 시뮬레이터: 종착역 정차 후 END (이전: 종착역 진입 전 즉시 END)
- **증상**: DOWN 열차가 TG에서 대전 라벨 2.2km 전에 끝남
- **원인**: `handle_lncr_end` 6단계에서 `stn_cd == end_stn_cd`이면 next_lncr에 대한 이벤트 기록 없이 즉시 END. 열차가 대전 구내 진입 전(011621_TK_D1T1, 대전조차장)에서 끝남
- **해결**: 종착역도 중간역과 동일하게 `_should_stop_at` → `_transition_to_stop` (dwell) → 출발 시 `is_terminal_stop` 플래그로 END. 종착역 첫 TC에 대한 이벤트가 event_log에 기록됨
- **파일 (수정)**: `src/core/simulator.py`
  - `handle_lncr_end()`:
    - STOP 출발 시 `tc_obj.stn_cd == end_stn_cd` 체크 → `is_terminal_stop` 플래그
    - `record_lncr_pass(event)` 이후 `is_terminal_stop`이면 즉시 END
    - 6단계 `end_stn_cd` 특별 분기 제거 → 일반 `_should_stop_at` 흐름으로 통합
  - `_handle_stay_retry()`: 동일하게 `end_stn_cd` 특별 분기 제거
  - `_enter_track()` 헬퍼: 추가 후 삭제 (불필요)
- **검증**:
  - 75개 테스트 통과
  - 68/68 완주, 지연 0회, 정차 216회 (종착역 68대 추가)
  - DOWN end Y: 135.7km → 136.1km (1.8km 갭, 대전 구내 첫 TC 위치)
  - **잔여 갭 원인**: `_should_stop_at`이 stn_cd 기반이라 역 구내 첫 TC에서 정차. stop TC(승강장)는 6개 TC(1.7km) 더 안쪽. 시뮬레이터에 stop TC 인식 기능 추가 필요

---

## 2026-03-07

### STAY 이벤트 로깅 추가 (TG 수평선 정확도 개선)

- **목적**: STAY 상태(전방 점유로 정지, 비상정차 등) 진입/종료 시점을 event_log에 기록하여, TG에서 정지 구간이 정확한 수평선으로 그려지도록 개선
- **Before**: STAY 동안 이벤트 미기록 → TG에서 마지막 RUNNING 포인트와 다음 포인트 사이가 직선 보간되어 미세한 기울기로 표현
- **After**: STAY_START/STAY_END 이벤트가 동일 TC에서 기록 → TG에서 완벽한 수평선
- **파일 (수정)**: `src/history/simulation_history.py`
  - `record_stay(trn_no, lncr_nm, time, phase)` 메서드 추가
  - event_log에 `{"type": "STAY_START"|"STAY_END", "trn_no", "lncr_nm", "time"}` 기록
- **파일 (수정)**: `src/core/simulator.py`
  - `_transition_to_stay()`: STAY_START 기록 추가
  - `_start_emergency_stop()`: STAY_START 기록 추가 (비상정차 전용 경로)
  - `_handle_stay_retry()`: 진행 재개 시 STAY_END 기록 추가
- **검증**:
  - 이례상황 시뮬레이션: 68/68 완주, STAY_START 117건 = STAY_END 117건 (완벽 매칭)
  - A0001(비상정차): 05:45:00 → 06:35:00 동일 TC(E_T_0635)에서 수평선
  - A0003(뒤따르는 열차): 05:54:13 → 06:35:00 동일 TC(E_T_0623)에서 수평선
  - TG 데이터 서비스: 기존 코드 수정 없이 자동 반영 (STAY 이벤트가 trn_no+lncr_nm 보유)

---

## 2026-03-09

### LSTM 모델 GPU 디바이스 선택 기능 추가

- **파일 (수정)**: `main.py`
  - `--device` CLI 인자 추가 (auto/cpu/cuda, 기본: auto)
  - auto 모드: `torch.cuda.is_available()` 결과에 따라 자동 선택
  - LSTMModel 생성 시 `device` 인자 전달
  - Before: LSTM 모델이 항상 CPU에서 실행
  - After: GPU 서버에서 자동으로 CUDA 사용
- **파일 (수정)**: `web/backend/app/config.py`
  - `DEVICE` 설정 추가 (환경변수 `DEVICE`로 제어, 기본: auto)
- **파일 (수정)**: `web/backend/app/services/simulator_service.py`
  - `_resolve_device()` 헬퍼 함수 추가
  - `create_simulator()`에서 LSTM 생성 시 resolved device 전달
  - Before: 웹 서비스 LSTM이 항상 CPU에서 실행
  - After: GPU 서버에서 환경변수 없이도 자동으로 CUDA 사용
