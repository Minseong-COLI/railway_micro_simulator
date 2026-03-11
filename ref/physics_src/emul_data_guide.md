emul_20250306_manual.txt 데이터 분석 및 활용 상세

이 섹션은 시스템의 '실적(Actual)' 레이어를 구성하는 핵심 파일인 emul_20250306_manual.txt의 기술적 처리 과정을 설명합니다.

1. 데이터의 성격 및 구조 (Data Nature)

파일 성격: 특정 일자(2025-03-06)에 열차가 실제로 각 신호기 지점을 통과하거나 정차했을 때 기록된 원천 로그 데이터입니다.

데이터 필드 (구조 추정):

Train_ID: 열차 식별자 (예: A0001, A0002)

Signal_ID: 통과한 신호기/궤도 명칭 (예: 0103, 0435)

Event_Time: 실제 통과/도착 시각 (HH:MM:SS)

Event_Type: ARR(도착), DEP(출발) 또는 통과 지점 구분

2. 구체적 분석 및 처리 프로세스

A. 실적 데이터 파싱 (Parsing)

열차별 그룹화: 파일을 한 줄씩 읽어 Train_ID를 기준으로 데이터를 분류합니다. 이를 통해 다중 열차 그래프를 그릴 수 있는 기초 객체를 생성합니다.

시계열 정렬: 동일 열차 내에서 Event_Time 순서대로 정렬하여 열차의 이동 궤적(Trajectory)을 형성합니다.

B. 공간 정보 결합 (Spatial Mapping)

emul_..._manual.txt에는 시간 정보만 있고 거리 정보가 없으므로, 다음 파일들과 연쇄적으로 결합합니다.

논리-물리 변환: Signal_ID를 가져와 4.trackandtrackcircuit.csv 매핑 테이블을 통해 물리적 ID인 Track_ID로 변환합니다.

물리 거리 획득: 변환된 Track_ID를 blocks.sh 파일에서 검색하여 해당 지점의 start_km 값을 가져옵니다.

결과물: { time: "05:15:05", km: 0.0, signal: "0103" }

C. 지연 편차 계산 (Delay Analysis)

실적 데이터의 가치를 극대화하기 위해 1.schedule_20250306.csv와 대조합니다.

emul_..._manual.txt의 특정 지점 통과 시각과 1.schedule_20250306.csv의 동일 지점 Passtime을 비교합니다.

공식: Actual_Time - Scheduled_Time = Delay_Seconds.

이 계산 결과는 툴팁의 **"Delay +190s"**와 같은 수치로 표시됩니다.

3. 시각화 적용 방식 (TG Rendering)

선형 표현: 파싱된 데이터 포인트들을 SVG Polyline으로 연결하되, 계획선과 구분하기 위해 stroke-dasharray 속성을 사용하여 분홍색 점선으로 그립니다.

현재 위치 마킹: 각 열차 데이터의 가장 마지막 행(가장 최신 시간)의 좌표에 animate-ping 효과를 주어 열차가 현재 어디에 있는지 관제사가 즉각 인지하게 합니다.

정차 구간 도출: 동일한 Signal_ID에 대해 도착(ARR)과 출발(DEP) 시간이 모두 기록되어 있다면, 그 시간 차이만큼 Y축 변화 없이 X축으로만 길게 뻗은 굵은 수평선을 렌더링합니다.

4. 실제 개발 시 구현 가이드 (CLI 명령용)

"명령: emul_20250306_manual.txt 파일을 읽어 1.schedule_20250306.csv와 Train_ID 및 Signal_ID가 일치하는 지점을 찾아 '초 단위 지연 시간' 필드를 추가한 통합 JSON 파일을 생성하는 Python 전처리 스크립트를 작성해줘."

5. 데이터 흐름 요약도

[emul_20250306_manual.txt] (실제 시각)
      ↓
[4.trackandtrackcircuit.csv] (ID 변환: Signal -> Track)
      ↓
[blocks.sh] (물리 거리: km 획득)
      ↓
[1.schedule_20250306.csv] (계획 시각과 대조하여 지연 산출)
      ↓
[railway_train_graph.jsx] (점선 그래프 및 실시간 ID 라벨 출력)
