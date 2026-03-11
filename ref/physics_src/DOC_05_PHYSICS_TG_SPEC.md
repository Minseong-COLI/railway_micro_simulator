# 물리 기반 예측 모델 및 TG 렌더링 명세

이 문서는 ETRI TMS 시스템에서 사용되는 물리 기반 예측 경로(`predictedPath`)의 생성 로직과 프론트엔드에서의 시각화(TG 렌더링) 방식을 설명합니다.

---

## 1. 개요
시스템은 세 가지 핵심 경로를 제공합니다:
1. **Planned Path**: 스케줄 기반 계획 경로
2. **Actual Path**: 실제 열차 로그 기반 실적 경로
3. **Predicted Path**: 물리 엔진을 사용하여 보간/예측된 물리 경로

---

## 2. 백엔드: 물리 기반 예측 모델 (Physics Engine)

### 핵심 컴포넌트: `PhysicsEngine`
- **파일 위치**: `backend/core/physics_engine.py`
- **목적**: 목표 지점까지의 거리($S$)와 남은 시간($T$)이 주어졌을 때, 물리 엔진(가속도, 감속도, 최고 속도 제한)을 적용하여 시간별 위치와 속도 프로파일을 생성합니다.

### 주요 물리 수식

#### 1) 기본 운동 방정식 (Kinematics)
엔진은 시간 증분($\Delta t = 1.0s$)에 따른 전방 통합(Forward Integration) 방식을 사용합니다.
- **속도 변화**: $v_{n+1} = v_n + a \cdot \Delta t$
- **위치 변화**: $s_{n+1} = s_n + v_n \cdot \Delta t + \frac{1}{2} a \cdot \Delta t^2$

#### 2) 주행 저항 (Davis Equation)
열차가 주행 중 받는 공기 저항 및 기계적 저항을 계산합니다.
- **저항력 ($R$)**: $R = A + Bv + Cv^2$ (daN)
- **저항 가속도 ($a_{resist}$)**: $a_{resist} = \frac{R \times 10}{m}$ ($m/s^2$)
  - $A, B, C$: 열차별 저항계수
  - $m$: 열차 총 중량 (kg)

#### 3) 주행 모드 결정 로직
- **목표 속도 ($v_{req}$)**: $\frac{S_{remaining}}{T_{remaining}}$ (남은 거리 / 남은 시간)
- **가속 제어 (Powering)**: $v_{current} < v_{req}$ 일 때 최대 가속 수행
- **감속 제어 (Braking)**: 제동 거리($d_{stop} = \frac{v^2}{2 \cdot a_{decel}}$) 내에 목표 지점이 들어오면 최대 감속 수행

#### 4) 주행 속도에 따른 가속도 제한
열차의 견인 전동기 특성에 따라 속도 구간별 최대 가속도가 제한됩니다.
- **정토크 구간** ($v \le V_L$): $a_{max} = a_{trac}$
- **정출력 구간** ($V_L < v \le V_H$): $a_{max} = a_{trac} \times \frac{V_L}{v}$
- **특성 구간** ($v > V_H$): $a_{max} = a_{trac} \times \frac{V_L \cdot V_H}{v^2}$

---

### 지연 회복 로직 (Delay Recovery)
- 특정 구간에서 실제 운행이 지연된 경우, 물리 엔진은 `target_time_seconds` 내에 도착할 수 있도록 속도를 최적화합니다.
- 만약 물리적으로 불가능한 시간(최고 속도 초과)이 주어지면, 엔진은 해당 구간을 최고 속도로 운행할 때의 최소 소요 시간을 계산하여 결과를 반환합니다.

---

## 3. 백엔드: 데이터 조립 (`file_parser.py`)

물리 모델 TG를 위한 `predictedPath`는 다음 과정을 거쳐 완성됩니다:
1. **앵커링 (Anchoring)**: 열차의 마지막 실적 위치(`ActualPath`의 마지막 지점)를 시작점으로 설정합니다.
2. **구간 분할**: 다음 정차역까지의 남은 거리와 계획된 도착 시간 사이의 차이를 계산합니다.
3. **정차 시간(Dwell) 처리**: `dwell_sec`가 있는 경우, 해당 좌표에서는 시간만 증가하고 거리는 고정된 상태를 유지합니다.
4. **연속성 보장**: 각 분절된 물리 프로파일을 연결하여 단일 리스트로 구성합니다.

---

## 4. 프론트엔드: TG 렌더링 로직

### 시각화 컴포넌트: `TrainGraph.tsx`
- **파일 위치**: `frontend/src/components/TrainGraph.tsx`
- **라이브러리**: D3.js

### 데이터 매핑
| 축 | 데이터 필드 | 단위 | 설명 |
| :--- | :--- | :--- | :--- |
| **X축** | `time` | Timestamp (ms) | 열차가 해당 위치에 도달한/도달할 시각 |
| **Y축** | `distance` | km | 노선 시작점으로부터의 누적 거리 |

### 렌더링 상세
- **선 스타일**: `predictedPath`는 대개 **점선(Dash Array: 2,2)** 또는 전용 색상으로 표현되어 계획/실적과 구분됩니다.
- **곡선 보간 (`lineGenerator`)**: 
  - `d3.curveMonotoneX`를 사용하여 좌표 사이를 부드럽게 연결합니다.
  - 이는 물리적인 가감속에 의한 곡률을 시각적으로 자연스럽게 표현합니다.

### 정차 구간 표현
- 데이터 수신 시 `distance` 값이 동일하고 `time`만 다른 두 점을 연결하면, TG 상에서 **수평선(Horizontal Line)**이 나타나며 이는 역에서의 정차를 의미합니다.

---

## 5. API 명세 및 데이터 정의

물리 기반 프로파일을 생성하기 위한 핵심 API와 데이터 구조입니다.

### 1) 물리 프로파일 생성 API
- **Endpoint**: `GET /api/physics/profile`
- **Description**: 현재 위치에서 목표 위치까지 주어진 시간 내에 도달하는 물리적 궤적을 계산합니다.

#### **Input Parameters (Query)**
| Parameter | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `current_distance` | float | Yes | 현재 열차 위치 (m) |
| `target_distance` | float | Yes | 목표 도착 위치 (m) |
| `target_time` | float | Yes | 목표 도달 시간 (s) |
| `max_speed` | float | No (300.0) | 최고 속도 제한 (km/h) |
| `atrac` | float | No (3.5) | 최대 가속도 (km/h/s) |
| `dcc` | float | No (2.5) | 최대 감속도 (km/h/s) |

#### **Output Data (`profile` Object)**
| Field | Type | Description |
| :--- | :--- | :--- |
| `times` | array[float] | 시뮬레이션 시작 후 경과 시간 (s) |
| `positions` | array[float] | 시간별 누적 이동 거리 (m) |
| `speeds` | array[float] | 시간별 열차 속도 (km/h) |

---

### 2) 시뮬레이션 결과 데이터 (`predictedPath`)
전체 시뮬레이션 결과 JSON(`GET /api/simulation/{sim_id}/results`) 내에 포함되는 물리 경로 구조입니다.

| Field | Type | Description |
| :--- | :--- | :--- |
| `time` | string (ISO8601) | 해당 지점의 절대 시각 |
| `distance` | float | 노선 기준 누적 거리 (km) |
| `speed` | float | 열차 속도 (km/h) |
| `mode` | string | 운행 모드 (`powering`, `cruising`, `braking`, `dwell`) |

---

## 6. 결합 시퀀스 요약
1. 사용자가 시나리오 실행 (API 호출)
2. 백엔드: 물리 엔진이 가속도/감속도를 고려하여 초 단위 시뮬레이션 수행
3. 백엔드: `predictedPath` 배열(Time, Distance) 생성 및 JSON 반환
4. 프론트엔드: D3 척도(Scale)를 통해 시간은 X축, 거리는 Y축으로 변환하여 경로 렌더링
