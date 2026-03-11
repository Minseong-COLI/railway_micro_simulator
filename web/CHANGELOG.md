# 웹 서비스 변경 이력

## 형식

각 항목은 아래 형식을 따른다:

```
### YYYY-MM-DD — 작업 제목

**수정 파일:**
- (신규) `path/to/file.js`
- (수정) `path/to/file.py`

**변경 내용:**
- 무엇을 왜 바꿨는지

**검증:**
- 테스트/동작 확인 내용
```

---

### 2026-03-06 — 설계 문서 작성

**수정 파일:**
- (신규) `web/plan/00_overview.md` — 프로젝트 개요
- (신규) `web/plan/01_api_design.md` — API 설계
- (신규) `web/plan/02_frontend_architecture.md` — 프론트엔드 아키텍처
- (신규) `web/plan/03_visualization_design.md` — TG/LS 시각화 설계
- (신규) `web/plan/04_implementation_phases.md` — 구현 단계
- (신규) `web/PROGRESS.md` — 웹 구현 진행도
- (신규) `web/CHANGELOG.md` — 웹 변경 이력 (본 파일)

**변경 내용:**
- 웹 서비스(React+FastAPI) 전체 설계 완료
- TG: 전체 보기 + 단일열차 상세 + 그룹 필터 + 이례상황 오버레이
- LS: 주행선 선형 레이아웃 (route_track_list 기반 누적거리)
- 시뮬레이션 설정 UI (모델/시드/날짜/열차필터)
- 이례상황 편집 UI (등록/삭제/저장/불러오기)
- TypeScript 미사용 결정 (공수 절감)
- 아이콘: Lucide React 채택 (MIT, 교체 용이)

**검증:**
- 설계 문서 리뷰 완료, 구현 미착수

---

### 2026-03-06 — W1 백엔드 기반 구현

**수정 파일:**
- (신규) `web/backend/pyproject.toml` — 프로젝트 메타 + 의존성
- (신규) `web/backend/app/__init__.py`
- (신규) `web/backend/app/config.py` — 경로 설정, sys.path 주입
- (신규) `web/backend/app/main.py` — FastAPI 앱 + CORS + 라우터 등록
- (신규) `web/backend/app/models/__init__.py`
- (신규) `web/backend/app/models/schemas.py` — Pydantic 스키마 15+개
- (신규) `web/backend/app/services/__init__.py`
- (신규) `web/backend/app/services/result_store.py` — in-memory 결과 저장소 (max 20)
- (신규) `web/backend/app/services/simulator_service.py` — 시뮬레이터 래핑 + 실행
- (신규) `web/backend/app/services/tg_data_service.py` — TG 시각화 데이터 변환
- (신규) `web/backend/app/services/ls_data_service.py` — LS 뷰 데이터 (track_layout, state_at)
- (신규) `web/backend/app/services/incident_service.py` — 이례상황 파일 CRUD
- (신규) `web/backend/app/routers/__init__.py`
- (신규) `web/backend/app/routers/static_data.py` — 정적 데이터 API 5개
- (신규) `web/backend/app/routers/simulation.py` — 시뮬레이션 실행/조회/삭제
- (신규) `web/backend/app/routers/results.py` — 결과 API 8개
- (신규) `web/backend/app/routers/incidents.py` — 이례상황 파일 관리 API

**변경 내용:**
- FastAPI 백엔드 전체 구현 (12개 모듈)
- 정적 데이터 API: stations(4), track_circuits(706), track_layout, schedules, station_layout
- 시뮬레이션 API: POST 실행, GET 목록/상세, DELETE
- 결과 API: summary, event_log(페이징+필터), stop_records, train_end_records, delay_alarms, incident_log, tg_data, state_at
- 이례상황 파일 API: list/load/save/delete
- TG 데이터: route_track_list 기반 누적거리 매핑, 이벤트→시간-거리 좌표 변환
- LS 데이터: 상/하행 주행선 레이아웃, 특정 시각 열차 위치 복원
- 시뮬레이터 래핑: src/ 모듈 직접 import, RandomModel 동기 실행

**검증:**
- GET /api/health → ok
- GET /api/static/stations → 4개 역
- GET /api/static/track_circuits → 706개 TC
- GET /api/static/track_layout → 138.67km, DOWN 208/UP 202 트랙
- POST /api/simulations → 68/68 열차 완주
- GET /results/tg_data → 68열차, 4역, 시간범위 정상
- GET /results/state_at?time=06:00 → 3열차 주행중, 65 대기
- 이례상황 3건 포함 시뮬레이션 정상 동작

---

### 2026-03-06 — W2 프론트엔드 스캐폴딩 구현

**수정 파일:**
- (신규) `web/frontend/package.json` — Vite 6, React 18, d3, zustand, lucide-react, react-router-dom
- (신규) `web/frontend/vite.config.js` — /api → localhost:8000 프록시
- (신규) `web/frontend/jsconfig.json` — path alias
- (신규) `web/frontend/index.html` — SPA 엔트리
- (신규) `web/frontend/src/main.jsx` — React 엔트리, BrowserRouter
- (신규) `web/frontend/src/App.jsx` — 라우팅 (/tg, /ls, /results)
- (신규) `web/frontend/src/api/client.js` — fetchJSON, postJSON, deleteJSON
- (신규) `web/frontend/src/store/simulationStore.js` — Zustand 전체 상태 + 액션
- (신규) `web/frontend/src/components/layout/AppShell.jsx` — 전체 레이아웃
- (신규) `web/frontend/src/components/layout/Sidebar.jsx` — 네비게이션 + 접이식 패널
- (신규) `web/frontend/src/components/layout/HeaderBar.jsx` — 상태 표시바
- (신규) `web/frontend/src/components/control/SimulationControl.jsx` — 모델/시드/열차 설정 + 실행
- (신규) `web/frontend/src/components/control/TrainSelector.jsx` — 열차 검색 + 체크박스 선택
- (신규) `web/frontend/src/components/control/IncidentEditor.jsx` — 이례상황 목록/추가/삭제/저장/불러오기
- (신규) `web/frontend/src/components/control/IncidentForm.jsx` — 타입별 동적 폼 (3종)
- (신규) `web/frontend/src/utils/icons.js` — Lucide React 아이콘 중앙 관리
- (신규) `web/frontend/src/utils/time.js` — 시간 포맷 유틸
- (신규) `web/frontend/src/utils/color.js` — 열차 색상 팔레트, 이례상황 색상
- (신규) `web/frontend/src/styles/variables.css` — CSS 변수
- (신규) `web/frontend/src/styles/global.css` — 전역 스타일, 버튼/뱃지/카드

**변경 내용:**
- Vite + React 프로젝트 초기화 (JavaScript, TypeScript 없음)
- API 프록시: 개발시 /api → localhost:8000 자동 전달
- Zustand 스토어: 시뮬레이션 상태, TG 필터, LS 시간, 이례상황 관리, 정적 데이터 캐싱
- 레이아웃: Sidebar(네비+설정+이력) + Header(상태바) + Main(라우팅)
- SimulationControl: 모델 선택, 시드, 열차 필터, 실행 버튼
- TrainSelector: 검색 + 전체/개별 체크박스 선택
- IncidentEditor: 파일 불러오기/저장, 이례상황 추가/삭제
- IncidentForm: 타입별 동적 필드 (비상정차=열차선택, 궤도장애=TC입력, 서행=다중TC+속도배율)
- 아이콘: lucide-react 30+개 아이콘 중앙 관리 (교체 용이)
- CSS: 변수 기반 테마, 전역 스타일 (버튼/뱃지/카드/스크롤바)

**검증:**
- `npx vite build` → 성공 (189KB JS, 3.3KB CSS)
- Vite dev 서버 http://localhost:5173 → 200 OK
- API 프록시 /api/health → ok
- API 프록시 /api/static/stations → 4개 역
- POST /api/simulations → 시뮬레이션 실행 + 결과 반환

---

### 2026-03-06 — W3 TG 시각화 구현

**수정 파일:**
- (신규) `web/frontend/src/components/tg/TrainGraph.jsx` — TG 메인 (상태별 UI 분기)
- (신규) `web/frontend/src/components/tg/TGCanvas.jsx` — D3 SVG 렌더링 (핵심)
- (신규) `web/frontend/src/components/tg/TGTooltip.jsx` — 호버 툴팁
- (신규) `web/frontend/src/components/tg/TGControls.jsx` — 필터 패널
- (신규) `web/frontend/src/components/tg/TrainDetailPanel.jsx` — 단일열차 상세
- (신규) `web/frontend/src/hooks/useTGData.js` — TG 데이터 로드 훅
- (수정) `web/frontend/src/App.jsx` — TG placeholder → 실제 TrainGraph 연결

**변경 내용:**
- D3 SVG 렌더링: scaleTime(X) + scaleLinear(Y), 역 참조선, 열차 궤적 path
- 줌/팬: d3.zoom, scaleExtent 0.5~30, 축+궤적+오버레이 동기 업데이트
- Voronoi 호버: Delaunay.find로 가장 가까운 포인트 탐색, 30px 이내 활성화
- 그룹 필터: 방향(DOWN/UP) 토글, 이례상황 오버레이 토글, 열차번호 검색, 줌 리셋
- 이례상황 오버레이 3종: EMERGENCY_STOP(빨간 배경), TC_FAULT(노란 밴드), SPEED_RESTRICT(주황 사각형)
- 단일열차 상세: 클릭→하이라이트+나머지 투명화, 운행정보/정차기록/이례상황 패널
- ESC로 선택 해제, 빈 영역 클릭으로 해제
- ResizeObserver로 반응형 크기 대응

**검증:**
- `npx vite build` → 성공 (304KB JS with D3)
- TG 데이터: 68열차, 4역, 시간범위 정상
- 이례상황 포함 시뮬: 3건 오버레이 데이터 (거리매핑 정상)

---

### 2026-03-06 — W4 LS 뷰 구현

**수정 파일:**
- (신규) `web/frontend/src/components/ls/LineSchematic.jsx` — LS 메인 (관제 스타일, 통계바)
- (신규) `web/frontend/src/components/ls/LSCanvas.jsx` — D3 SVG (궤도+역+열차+이례상황)
- (신규) `web/frontend/src/components/ls/LSInfoPanel.jsx` — 열차 상세 정보 패널
- (신규) `web/frontend/src/components/ls/TimeSlider.jsx` — 시간 슬라이더 + 자동재생
- (신규) `web/frontend/src/hooks/useLSData.js` — track_layout 캐시 + state_at debounce
- (수정) `web/frontend/src/App.jsx` — LS placeholder → 실제 LineSchematic 연결

**변경 내용:**
- 관제 스타일: 다크배경(#0f172a), monospace폰트, 글로우 효과
- D3 SVG 궤도 세그먼트: DOWN/UP 수평 배치, 상태별 색상 (비점유=회색, 점유=파랑/빨강+글로우)
- 역 마커: 수직 점선 + 역명 + 거리 라벨
- 열차 마커: 원+번호, 글로우, 선택 링, 비상정차 시 빨간 펄스 애니메이션
- 이례상황: 장애궤도=빗금패턴, 서행=주황 점선테두리, 비상정차=빨간 깜빡임
- 시간 슬라이더: ±1분 스텝, 자동재생(1초 간격), 속도 ×1/×5/×10/×30
- state_at API: debounce 200ms, AbortController로 이전 요청 취소
- 하단 통계바: 시각 | 운행·대기·완료 | 점유 TC수 | 장애·서행 건수

**검증:**
- `npx vite build` → 성공 (318KB JS)
- track_layout: 138.67km, DOWN 208/UP 202 궤도, 4역
- state_at (08:00): 14열차 운행중, 14 TC 점유, 정상 동작

---

### 2026-03-06 — W5 결과 테이블 구현

**수정 파일:**
- (신규) `web/frontend/src/components/results/SummaryCards.jsx` — 요약 통계 카드 5종
- (신규) `web/frontend/src/components/results/StopRecordsTable.jsx` — 정차 기록 + DelayAlarmsTable export
- (신규) `web/frontend/src/components/results/EventLogTable.jsx` — 이벤트 로그 (페이징+열차필터)
- (신규) `web/frontend/src/components/results/IncidentLogTable.jsx` — 이례상황 이력 테이블
- (신규) `web/frontend/src/components/results/ResultsPage.jsx` — 결과 페이지 (요약카드+탭 4종)
- (신규) `web/frontend/src/components/layout/BottomPanel.jsx` — 접이식 하단 패널 (이벤트 로그)
- (수정) `web/frontend/src/App.jsx` — Results placeholder → 실제 ResultsPage 연결
- (수정) `web/frontend/src/components/layout/AppShell.jsx` — BottomPanel 통합

**변경 내용:**
- ResultsPage: SummaryCards + 탭 UI (정차기록/지연알람/이벤트로그/이례상황) 전환
- SummaryCards: 5개 통계 카드 (총이벤트, 완주열차, 정차횟수, 지연알람, 궤도통과) 아이콘+수치
- StopRecordsTable: 열차번호/역코드/도착/출발 시각 테이블
- DelayAlarmsTable: 열차번호/역코드/시각/지연초 테이블 (StopRecordsTable에서 export)
- EventLogTable: 페이징(100건 단위), 열차 필터(쉼표 구분), TypeBadge 색상 분류, 로딩 오버레이
- IncidentLogTable: 타입 한글 라벨 매핑, AlertTriangle 아이콘, incident_id 표시
- BottomPanel: 접이식 토글, EventLogTable 컴포넌트 재사용
- WebSocket은 P2로 보류 (LSTM 실시간 스트리밍 미필수)

**검증:**
- `npx vite build` → 성공 (330KB JS, 3.3KB CSS)

---

### 2026-03-06 — W6 마무리 (Polish)

**수정 파일:**
- (신규) `web/frontend/src/store/toastStore.js` — Toast 상태 관리 (Zustand)
- (신규) `web/frontend/src/components/layout/ToastContainer.jsx` — Toast UI (에러/성공/정보)
- (신규) `web/frontend/src/utils/csv.js` — CSV 다운로드 유틸 (BOM UTF-8)
- (신규) `web/Dockerfile` — Multi-stage (Node 빌드 → Python 런타임)
- (신규) `web/docker-compose.yml` — 한줄 기동, incidents 볼륨 마운트
- (신규) `.dockerignore` — 불필요 파일 제외
- (수정) `web/frontend/src/main.jsx` — ToastContainer 통합
- (수정) `web/frontend/src/store/simulationStore.js` — catch → toast 알림 연동
- (수정) `web/frontend/src/styles/global.css` — toast-in 애니메이션 추가
- (수정) `web/backend/app/main.py` — StaticFiles + SPA fallback 추가
- (수정) `web/frontend/src/components/tg/TGControls.jsx` — PNG 다운로드 버튼 + downloadSvgAsPng
- (수정) `web/frontend/src/components/tg/TGCanvas.jsx` — 외부 svgRef 동기화
- (수정) `web/frontend/src/components/tg/TrainGraph.jsx` — svgRef 전달
- (수정) `web/frontend/src/components/results/ResultsPage.jsx` — CSV 다운로드 버튼

**변경 내용:**
- Toast 알림: toastStore (Zustand) + ToastContainer, 에러/성공/정보 3종 타입, 5초 자동 소멸
- 에러 핸들링: simulationStore의 주요 catch 블록에 toast 연동 (시뮬실행/삭제/TG로드/이례상황)
- 정적 파일 서빙: FastAPI에서 `frontend/dist/` 서빙, `/assets/*` StaticFiles + SPA fallback
- Docker 배포: Multi-stage Dockerfile (Node 20 빌드 → Python 3.11 런타임), torch CPU-only
- docker-compose: 포트 8000, incidents 볼륨 마운트, 한줄 기동 `docker compose up --build`
- TG PNG 다운로드: SVG→Blob→Image→Canvas→PNG (2x retina), 흰 배경, TGControls에 버튼
- CSV 다운로드: BOM UTF-8 (Excel 한글 호환), ResultsPage 탭바에 다운로드 버튼, 전체 데이터 fetch

**검증:**
- `npx vite build` → 성공 (335KB JS, 3.4KB CSS)

---

### 2026-03-06 — TG 고도화 (calibrate + split-dwell + schedule + 역명)

**수정 파일:**
- (수정) `web/backend/app/config.py` — RAWDATA_DIR 경로 추가
- (수정) `web/backend/app/services/tg_data_service.py` — **전면 재작성**: calibrate, split-dwell, schedule lines, LABELED_STATIONS
- (수정) `web/frontend/src/store/simulationStore.js` — tgFilters에 showSchedule 추가 (기본 ON)
- (수정) `web/frontend/src/components/tg/TGCanvas.jsx` — schedule lines 렌더, 역명 우측 라벨, MARGIN.right 확대
- (수정) `web/frontend/src/components/tg/TGControls.jsx` — 스케줄 토글 체크박스 추가

**변경 내용:**
- **calibrate (항상 적용)**: utils/plot_tg.py의 거리보정 로직 포팅. rawdata/schedule_table 공식역간거리 기준 piecewise linear interpolation. 열차별 앵커 포인트 생성 (stop TC 기반), 시작/끝 외삽 포함.
- **split-dwell (항상 적용)**: master_tc_stop.csv + avg_dwell_by_train_station.csv 기반 정차시간 분리. 정차 감지 시 total_time에서 avg_dwell 분리 → 도착(대각선) + 정차(수평) 구간 생성.
- **schedule lines**: rawdata/schedule_table에서 80대 열차 스케줄 로드. 역명→역코드→보정거리 체인. 초록 점선으로 TGCanvas에 렌더. 시뮬레이션에 포함된 열차만 표시.
- **역명 표시**: LABELED_STATIONS 9개 역 정의 (광명~부산). 보정거리 범위 내 역(현재 4개: 광명/천안아산/오송/대전)의 이름을 좌측+우측에 표시. 우측은 흰 배경 라운드 라벨.
- **스케줄 토글**: TGControls에 체크박스 추가 (기본 ON). showSchedule 필터로 on/off.

**검증:**
- 백엔드: 68대 calibrator 생성, 80대 schedule line 로드, split-dwell A0001 대전역 확인
- `npx vite build` → 성공 (336KB JS)

---

### 2026-03-07 — TG 개선 (이례상황 툴팁, X축 줌)

**수정 파일:**
- (수정) `web/frontend/src/components/tg/TGCanvas.jsx` — 이례상황 호버 이벤트, xExtraScale X축 독립 줌
- (수정) `web/frontend/src/components/tg/TGTooltip.jsx` — isIncident 분기, 색상 좌측바+타입라벨+시간범위
- (수정) `web/frontend/src/components/tg/TGControls.jsx` — X+/X- 줌 버튼 (1.5x 배율)
- (수정) `web/frontend/src/components/tg/TrainGraph.jsx` — xZoomRef prop 전달

**변경 내용:**
- **이례상황 호버 툴팁**: SVG `<title>` → mouseenter/mouseleave 이벤트 핸들러, onHover에 isIncident 플래그. 타입/대상/시간범위/설명 표시.
- **X축 독립 줌**: D3 표준 줌과 별도 xExtraScale 배율(0.2~20x). 도메인 중심 기준 확대/축소. TGControls에 X+/X- 버튼.

---

### 2026-03-07 — WebSocket close 1006 에러 수정

**수정 파일:**
- (수정) `web/backend/app/routers/stream.py` — completed/error 메시지 전송 후 `await websocket.close()` 추가
- (수정) `web/frontend/src/api/websocket.js` — `finished` 플래그로 정상 종료 시 에러 미발생

**변경 내용:**
- 서버가 completed 메시지 후 WebSocket을 명시적으로 닫지 않아 클라이언트에서 code 1006 에러 발생 → 수정
- 클라이언트에서 completed/error 수신 시 finished=true 설정, onclose에서 finished 체크

---

### 2026-03-07 — LS 뷰 대폭 개선 (균일TC + 정차상태 + 시간대버그)

**수정 파일:**
- (수정) `web/backend/app/services/ls_data_service.py` — stop_records 기반 STOPPED 상태 감지, dwelling_trains 딕셔너리, stats에 stopped 추가
- (수정) `web/frontend/src/components/ls/LSCanvas.jsx` — 거리기반→인덱스기반 균일TC블록, 상하행 비율 맞춤, COMPLETED 숨김, STOPPED 황색표시
- (수정) `web/frontend/src/components/ls/TimeSlider.jsx` — toISOString→수동 naive ISO 포맷팅(+9h 버그 수정), ×2 속도 추가, 500ms/30초 스텝
- (수정) `web/frontend/src/components/ls/LineSchematic.jsx` — StatsBar 정차 추가, 범례 오버레이
- (수정) `web/frontend/src/hooks/useLSData.js` — AbortController→seqRef 시퀀스 카운터, skipEffectRef로 immediate fetch 후 useEffect 스킵

**변경 내용:**
- **균일 TC 블록**: distance_km 기반 xScale → 인덱스 기반 equal-width 블록. 상하행 각각 독립 blockW.
- **시간대 +9h 버그**: JS `new Date(s).toISOString()`이 UTC 변환 → naive ISO를 수동 포맷팅으로 변경.
- **정차 감지**: stop_records의 arrival_time ≤ target ≤ departure_time 조건으로 STOPPED 판정.
- **STOPPED 시각화**: 황색(#facc15) 정사각형 테두리 + 글로우.
- **fetch race condition**: fetchStateImmediate(seq=N) 후 useEffect→fetchDebounced(seq=N+1)로 즉시 응답 무효화되는 문제 → skipEffectRef 패턴으로 해결.
- **×2 속도**: SPEEDS=[1,2,5,10,30], 500ms 간격, step=speed×0.5분.

---

### 2026-03-07 — LS 역 정차TC 수직분기 + 이례상황 카드

**수정 파일:**
- (수정) `web/backend/app/services/ls_data_service.py` — master_tc_stop.csv 로드, stop_tcs 딕셔너리 반환
- (수정) `web/frontend/src/components/ls/LSCanvas.jsx` — 정차TC 수직분기 렌더링, 이례상황 어노테이션 카드

**변경 내용:**
- **백엔드 stop_tcs**: master_tc_stop.csv에서 역별 정차TC 목록 로드 → track_layout 응답에 `stop_tcs` 딕셔너리 포함. 각 역의 DOWN/UP 방향별 정차TC 이름 리스트.
- **정차TC 수직분기**: 정차TC를 메인 수평 레이아웃에서 제외, 각 역 마커 위치에서 수직으로 분기 배치:
  - DOWN 정차TC: 하행선 위쪽으로 분기 (역명 아래)
  - UP 정차TC: 상행선 아래쪽으로 분기 (km 라벨 위)
  - 점유 시 황색 하이라이트+글로우, TC명 라벨 표시
  - 열차가 정차TC 위에 있으면 분기 위치에 마커 표시
- **이례상황 어노테이션 카드**: 활성 인시던트를 SVG 상/하단 여백에 소형 카드로 표시:
  - 카드: 140×32px, 좌측 색상 바 + 타입 라벨 + 대상+시간 텍스트
  - 점선 연결선으로 대상 TC/열차 위치와 연결
  - 상/하단 교대 배치
- MARGIN 조정: top 40→70, bottom 20→50, TRACK_GAP 60→70

**검증:**
- track_layout API: 광명(D2/U2), 천안아산(D3/U3), 오송(D1/U2) 정차TC 정상 반환
- state_at: STOPPED 상태+active_incidents 동시 확인 가능
- `npm run build` → 성공 (348KB JS)

---

### 2026-03-07 — TG STAY 수평선 개선 (시뮬레이터 연동)

**수정 파일:**
- (수정) `src/history/simulation_history.py` — `record_stay()` 메서드 추가
- (수정) `src/core/simulator.py` — STAY 진입/해제 시 `record_stay()` 호출 (3곳)
- (미수정) `web/backend/app/services/tg_data_service.py` — STAY 이벤트 자동 포함 (기존 필터가 trn_no+lncr_nm만 체크)

**변경 내용:**
- **STAY_START/STAY_END 이벤트**: 시뮬레이터에서 STAY 상태 진입/해제 시 event_log에 기록
  - `_transition_to_stay()`: 전방 TC 점유로 정지 시 STAY_START
  - `_start_emergency_stop()`: 비상정차 시 STAY_START
  - `_handle_stay_retry()`: 진행 재개 시 STAY_END
- **TG 효과**: STAY 이벤트가 동일 TC 위치에서 기록 → 동일 calibrated distance → 완벽한 수평선
  - Before: 비상정차 열차만 수평선 (인시던트 기반 보정), 뒤따르는 열차는 미세 기울기
  - After: 모든 STAY 열차(비상정차, 전방점유, TC장애)가 정확한 수평선

**검증:**
- 시뮬레이션: 68/68 완주, STAY_START 117건 = STAY_END 117건
- A0001(비상정차): 05:45→06:35 수평 10.11km
- A0003(뒤따르는): 05:54→06:35 수평 7.09km
- A0005: 06:22→06:35 수평 5.36km

### 2026-03-07 — UI/UX 버그 수정 및 개선 (Phase A+B)

**수정 파일:**
- (수정) `web/frontend/src/components/control/SimulationControl.jsx` — 날짜 선택기 추가, 열차 필터 라벨 개선
- (수정) `web/frontend/src/components/control/TrainSelector.jsx` — 전체선택/해제 토글 수정
- (수정) `web/frontend/src/components/layout/Sidebar.jsx` — 브랜딩 영역 추가, 이력 라벨 개선, 삭제 버튼
- (수정) `web/frontend/src/components/layout/HeaderBar.jsx` — 브랜드를 사이드바로 이동, 순수 상태바로 변경
- (수정) `web/frontend/src/components/tg/TGCanvas.jsx` — trainFilter 표시 필터 적용
- (수정) `web/frontend/src/components/tg/TGControls.jsx` — PNG 다운로드 toast 피드백
- (수정) `web/frontend/src/components/ls/LSCanvas.jsx` — trainFilter 표시 필터 적용
- (수정) `web/frontend/src/components/results/ResultsPage.jsx` — CSV 다운로드 toast 피드백
- (수정) `web/frontend/src/components/results/StopRecordsTable.jsx` — trainFilter 표시 필터 적용
- (수정) `web/frontend/src/components/results/SummaryCards.jsx` — 필터 활성 표시 배너
- (수정) `web/backend/app/services/simulator_service.py` — params에 date, incident_count 추가, 완료 시 메타데이터 저장
- (수정) `web/backend/app/services/result_store.py` — JSON 파일 영속화, has_data 필드
- (수정) `web/backend/app/routers/results.py` — 만료 데이터 410 응답, summary는 만료 상관없이 응답

**변경 내용:**

A1. **날짜 선택기**: SimulationControl에 `<input type="date">` 추가, simParams.date에 바인딩
A2. **열차 전체선택/해제 수정**: selectAll 토글 → allSelected면 빈 배열, 아니면 null(전체)
A3. **열차 필터 표시 적용**: TG/LS/정차기록/지연알람에 trainFilter 기반 표시 필터링 (시뮬레이션은 전체 실행)
A4. **이력 라벨 개선**: "LSTM s:42 +2건 / 03/07 14:30 완료" 형태, 삭제 버튼 추가
A5. **다운로드 피드백**: PNG/CSV 다운로드 성공/실패/빈데이터 시 toast 알림
A6. **이력 영속성**: result_store에 JSON 메타데이터 영속화, 서버 재시작 후 이력 유지
B1. **사이드바 레이아웃**: 브랜딩 영역 추가 (Train 아이콘 + 앱명), HeaderBar는 순수 상태바로 변경

**검증:**
- 프론트엔드 빌드: 349KB (정상)
- 백엔드 import: result_store, simulator_service 정상

### 2026-03-07 — TG 하단 통합 툴바 (열차 필터 + 필터/줌 이동)

**수정 파일:**
- (신규) `web/frontend/src/components/tg/TGBottomBar.jsx` — 통합 하단 툴바+탭 패널
- (수정) `web/frontend/src/components/tg/TrainGraph.jsx` — floating TGControls 제거, TGBottomBar 추가
- (수정) `web/frontend/src/components/control/SimulationControl.jsx` — 열차 필터 섹션 제거 (표시 필터는 시뮬레이션 파라미터가 아님)
- (수정) `web/frontend/src/components/layout/AppShell.jsx` — 글로벌 BottomPanel 제거, main overflow: hidden

**변경 내용:**
- 열차 필터를 사이드바(시뮬레이션 설정)에서 제거 → TG 하단 툴바로 이동
- TG 우상단 floating 필터 패널(TGControls) 제거 → TG 하단 툴바에 inline 통합
- TG 하단 툴바 구성:
  - 항상 표시: 방향 필터, 오버레이 토글, 열차 검색, 줌 버튼, PNG 다운로드
  - 탭 콘텐츠 (접이식): "열차 선택" (TrainSelector) | "이벤트 로그" (EventLogTable)
- 글로벌 BottomPanel(이벤트 로그) → TG 전용 하단 패널에 통합

**검증:**
- 프론트엔드 빌드: 348KB (정상)

### 2026-03-07 — UI 마무리 (LS 페이지명, 이력 seed 조건부 표시)

**수정 파일:**
- (수정) `web/frontend/src/components/layout/Sidebar.jsx` — LS 페이지명 변경, seed 조건부 표시

**변경 내용:**
- LS 네비게이션 라벨: "실시간 관제" → "운행 재생" (시뮬레이션 재생이므로 "실시간" 부적절)
- 실행 이력 seed 표시: RANDOM 모델만 `seed:N` 표시, LSTM은 seed 미사용이므로 숨김
  - Before: `LSTM seed:42` (잘못된 표시)
  - After: `LSTM +이례2건` (seed 없이 표시)

**검증:**
- 프론트엔드 빌드: 348KB (정상)

### 2026-03-07 — Seed 조건부 표시, HeaderBar 개선, LS 정차역 박스 수정

**수정 파일:**
- (수정) `web/frontend/src/components/control/SimulationControl.jsx` — Seed 입력을 Random 모델 선택 시에만 표시
- (수정) `web/frontend/src/components/layout/HeaderBar.jsx` — 상태바 정보 개선: 모델/날짜/완주/정차/이벤트/지연/이례 표시
- (수정) `web/frontend/src/components/ls/LSCanvas.jsx` — 정차역 박스를 stn_cd 매칭 기반으로 변경
- (수정) `web/backend/app/services/simulator_service.py` — summary에 total_trains 추가 (HeaderBar용)

**변경 내용:**
- **Seed 조건부**: `simParams.model === 'random'`일 때만 Seed 입력 표시. LSTM은 seed 미사용이므로 숨김.
- **HeaderBar 개선**: UUID 제거. 상태 + 모델명 + 날짜 + 완주(68/68) + 정차회수 + 이벤트수 + 지연건수 + 이례건수 표시.
  - Before: `ID: a1b2c3d4e5f6  완료  열차 undefined편 | 완주 undefined편`
  - After: `완료  LSTM | 2026-03-06  |  완주 68/68  정차 248회  이벤트 12,345  지연 3건`
- **LS 정차역 박스 수정 (핵심 버그)**:
  - 원인: 기존 코드가 master_tc_stop.csv의 stop TC 인덱스로 박스를 계산했으나, 실제 열차는 stop TC의 1-2칸 옆 TC에서 정차. 또한 DOWN/UP 인덱스를 혼합하여 잘못된 위치 계산.
  - 데이터: 천안아산 DOWN 정차 23건 중 23건 모두 박스 밖, 오송 DOWN 16건 중 16건 모두 박스 밖
  - 수정: stop_tcs 기반 → `stn_cd` 매칭 기반으로 변경. 각 TC의 `stn_cd`가 역 코드와 일치하면 역 영역에 포함.

**검증:**
- 프론트엔드 빌드: 349KB (정상)
- 역별 stn_cd TC 커버리지: 광명(D:11, U:18), 천안아산(D:23, U:23), 오송(D:21, U:20), 대전(D:18, U:8)
- 모든 실제 정차 TC가 stn_cd 범위 안에 포함됨 확인

### 2026-03-07 — 결과 조회 페이지 전면 개선

**수정 파일:**
- (수정) `web/frontend/src/components/results/ResultsPage.jsx` — 탭 콘텐츠 전체높이 채우기, 탭명 개선
- (수정) `web/frontend/src/components/results/SummaryCards.jsx` — "궤도 통과" → "운행 열차", "장시간 지연" 라벨
- (수정) `web/frontend/src/components/results/StopRecordsTable.jsx` — 전면 재작성: 역명 표시, 정차시간 컬럼, maxHeight 제거
- (수정) `web/frontend/src/components/results/EventLogTable.jsx` — 이벤트 타입 한글화, maxHeight 제거
- (수정) `web/frontend/src/components/results/IncidentLogTable.jsx` — 전면 재작성: 대상 컬럼(열차번호/TC), 구분(시작/종료), 유형 배지
- (수정) `web/backend/app/routers/results.py` — incident_log 엔드포인트에 대상 정보 enrichment

**변경 내용:**

1. **테이블 전체높이 버그 수정**: 모든 테이블에서 `maxHeight: 500px` / `400px` 제거. 부모 flex 컨테이너가 남은 영역을 채우도록 `minHeight: 0` 추가. 아래쪽 빈 공간 해소.

2. **정차 기록 테이블 개선**:
   - 역코드(04, 20, 24, 011668) → 역명(광명, 천안아산, 오송, 대전) 표시
   - 정차시간 컬럼 추가 (출발-도착 계산, "2분 30초" 형태)
   - 시각 포맷: timezone 변환 없이 ISO 문자열에서 직접 HH:MM:SS 추출

3. **장시간 지연 알람 수정**:
   - 탭명: "지연 알람" → "장시간 지연"
   - 컬럼 수정: 기존 stn_cd/delay_seconds(실제 데이터와 불일치) → 열차번호/궤도회로/상태/대기시작/알람시각/대기시간
   - 설명 배너 추가: "열차가 동일 궤도에서 5분 이상 정차/대기 시 발생" (long_delay_threshold=300초)
   - 상태 배지: STAY→전방점유 대기, STOP→정차 중

4. **이례상황 이력 개선**:
   - 대상 컬럼 추가: EMERGENCY_STOP→열차번호, TC_FAULT→궤도회로명, SPEED_RESTRICT→TC 목록
   - 백엔드: incident_log에 incidents_input의 target_train/target_tc/target_tcs를 join하여 반환
   - 구분 컬럼: START→시작(빨강), END→종료(초록) 배지
   - 유형 배지: 비상정차(위험), 궤도장애(경고), 서행운전(정보)
   - 빈 목록 메시지: "이례상황이 설정되지 않았습니다"

5. **이벤트 로그 개선**:
   - 타입 한글화: LNCR_PASS→궤도통과, STAY_START→대기시작, STAY_END→대기종료, STATION_STOP→정차, etc.
   - STAY_START/STAY_END 배지 색상 추가 (warning/info)

6. **SummaryCards**: "궤도 통과" → "운행 열차" (total_trains), "지연 알람" → "장시간 지연"

**검증:**
- 프론트엔드 빌드: 351KB (정상)

---

### 2026-03-07 — 분석 기능 3종 추가 (지연 히트맵, 지연 전파, 열차 상세)

**신규 파일:**
- (신규) `web/frontend/src/components/results/DelayHeatmap.jsx` — 열차×역 지연 히트맵 그리드
- (신규) `web/frontend/src/components/results/DelayPropagation.jsx` — 이례상황별 지연 전파 분석
- (신규) `web/frontend/src/components/results/TrainDetailPanel.jsx` — 열차 클릭 시 상세 패널

**수정 파일:**
- (수정) `web/backend/app/routers/results.py` — 3개 엔드포인트 추가
- (수정) `web/frontend/src/components/results/ResultsPage.jsx` — 탭 2개 추가 + 상세 패널 연동

**변경 내용:**

1. **지연 히트맵** (`/delay_heatmap` 엔드포인트 + `DelayHeatmap.jsx`):
   - 백엔드: `schedules`(계획 시각)와 `stop_records`(실제 도착 시각)를 조인하여 (열차, 역) 별 지연 초 계산
   - 프론트: DOWN/UP 방향별 그리드, 4개 역 컬럼
   - 색상: 초록(정시) → 노랑(<1분) → 주황(<3분) → 빨강(<5분) → 진빨강(10분+), 파랑(조기)
   - 마우스 호버 시 툴팁 (계획/실제 시각, 지연량)
   - 열차번호 클릭 → 상세 패널 오픈

2. **지연 전파 분석** (`/delay_propagation` 엔드포인트 + `DelayPropagation.jsx`):
   - 백엔드: 각 이례상황 별로 발생 시각 이후 인근 구간 통과 열차의 지연 집계
   - 영향 판단 기준: 이례 발생 시각 이후 해당 구간 통과 + 스케줄 대비 1분 이상 지연
   - 전체 통계 카드: 전체 열차, 지연 열차, 평균/최대 지연
   - 이례별 카드: 유형, 대상, 지속시간, 영향 열차 수, 평균/최대 지연
   - 영향 열차 목록: 열차번호, 첫 지연역, 지연량, 비율 바
   - 열차번호 클릭 → 상세 패널

3. **열차 상세 패널** (`/train_detail/{trn_no}` 엔드포인트 + `TrainDetailPanel.jsx`):
   - 백엔드: 특정 열차의 스케줄, 실제 정차기록, 주요 이벤트, 이례상황을 합쳐 타임라인 구성
   - 슬라이드 패널 (우측 380px, 고정)
   - 미니 카드: 정차 역수, 대기 횟수, 평균/최대 지연
   - 역별 타임라인: 계획→실제 도착/출발 시각 + 지연 배지
   - 이례상황 이력 (해당 열차 관련)
   - 주요 이벤트 리스트 (STAY, 정차, 출발, 종료)

4. **ResultsPage 탭 확장**:
   - 기존 4탭 앞에 "지연 히트맵", "지연 전파" 2탭 추가 (기본 탭: 히트맵)
   - CSV 다운로드 버튼은 CSV 대응 탭에서만 표시

5. **시뮬레이션 데이터 디스크 영속화**:
   - 기존: 메타데이터만 `web_history.json`에 저장, 전체 데이터는 메모리 only → 백엔드 재시작 시 "만료"
   - 변경: 시뮬레이션 완료 시 `output/web_results/{sim_id}.json`에 전체 데이터 저장
   - `store.get()` 시 메모리에 없으면 디스크에서 lazy-load
   - `store.delete()` 시 데이터 파일도 삭제
   - `list_all()`에서 `has_data` 판단: 메모리 OR 디스크 파일 존재 여부
   - evict 시 데이터 파일도 정리

**검증:**
- 프론트엔드 빌드: 370KB (정상)

---

### 2026-03-07 — 날짜 기반 스케줄 아키텍처 + 이례상황 폼 개선 + 진행률 표시 + TG 궤도회로 툴팁

**수정 파일:**
- `web/backend/app/config.py` (수정) — `get_schedule_path(date_str)`, `list_schedule_dates()` 추가
- `web/backend/app/services/simulator_service.py` (수정) — `_load_schedules(date)` date 인자 추가, `create_simulator()` schedule_path 날짜 해석
- `web/backend/app/routers/static_data.py` (수정) — `/api/static/schedule_dates` 엔드포인트, `/schedules?date=` 파라미터 추가
- `web/backend/app/routers/stream.py` (수정) — WebSocket에서 schedule 로드 시 날짜별 파일 사용
- `web/backend/app/services/tg_data_service.py` (수정) — raw_points 3-tuple `(datetime, dist, lncr_nm)`, TG 툴팁에 궤도회로명 포함
- `web/frontend/src/store/simulationStore.js` (수정) — `scheduleDates`, `fetchScheduleDates()`, incident trigger_time 자동 날짜 부착
- `web/frontend/src/components/control/SimulationControl.jsx` (수정) — 날짜 선택기를 `<select>`로 변경 (사용 가능한 날짜 목록)
- `web/frontend/src/components/control/IncidentForm.jsx` (수정) — datetime-local → 시/분 분리 입력, 시간만 저장
- `web/frontend/src/components/control/IncidentEditor.jsx` (수정) — 시간 표시 포맷 호환 함수 추가
- `web/frontend/src/components/layout/HeaderBar.jsx` (수정) — 시뮬레이션 실행 중 진행률 표시 (시간 기반)
- `data/schedule/2026-03-06.json` (신규) — train_schedule.json에서 복사
- `utils/data_generator/gen_schedule.py` (수정) — 날짜별 파일 `{date}.json` + legacy `train_schedule.json` 동시 출력

**변경 내용:**

1. **날짜 기반 스케줄 아키텍처 (Plan A)**:
   - Before: 모든 경로에서 `SCHEDULE_PATH` (고정 `train_schedule.json`) 사용
   - After: `get_schedule_path(date)` — 정확한 날짜 파일 → 가장 가까운 이전 날짜 → 레거시 폴백
   - 프론트엔드 날짜 선택기: 자유 입력 → 서버에서 제공하는 사용 가능 날짜 목록 `<select>`
   - `gen_schedule.py`: `{date}.json` + `train_schedule.json` 동시 생성

2. **이례상황 폼 간소화**:
   - Before: `datetime-local` 입력 — 날짜+시간 모두 입력, 날짜 불일치 가능
   - After: 시/분만 입력 (`"HH:MM:SS"`), 시뮬레이션 실행 시 store에서 자동으로 `{date}T{time}` 부착

3. **진행률 표시**:
   - HeaderBar 하단에 파란색 프로그레스 바
   - WebSocket `init` 메시지에 `time_range` (schedule min/max) 전달
   - 현재 sim_time 기반 퍼센트 계산

4. **TG 궤도회로 툴팁**:
   - `tg_data_service.py` 파이프라인 전체를 3-tuple `(datetime, dist, lncr_nm)`으로 변경
   - 최종 JSON 포인트에 `lncr_nm` 필드 포함
   - 프론트엔드 Voronoi 툴팁에 궤도회로명 표시

**검증:**
- `data/schedule/2026-03-06.json` 존재 확인
- `get_schedule_path("2026-03-06")` → 정확한 파일 반환
- `list_schedule_dates()` → `["2026-03-06"]` 반환
- simulator_service: `_load_schedules(date)` + `create_simulator()` 날짜 전달 체인 완성
- tg_data_service/ls_data_service: 경로 토폴로지용 SCHEDULE_PATH 사용 유지 (날짜 무관)

---

### 2026-03-08 — 기본 날짜 변경 + 이례상황 날짜 버그 수정 + Docker 수정 + calibrator 날짜별 캐시

**수정 파일:**
- `web/frontend/src/store/simulationStore.js` (수정) — 기본 날짜 `2025-03-06`, trigger_time 날짜를 항상 시뮬레이션 날짜로 교체
- `web/frontend/src/components/control/SimulationControl.jsx` (수정) — `<select>` → `<input type="date">` 원복 (자유 날짜 입력)
- `web/backend/app/services/simulator_service.py` (수정) — 기본 날짜 `2025-03-06`
- `web/backend/app/models/schemas.py` (수정) — 기본 날짜 `2025-03-06`
- `web/backend/app/routers/stream.py` (수정) — 기본 날짜 `2025-03-06`, `_get_rawdata_cache(date=date)` 전달
- `web/backend/app/services/tg_data_service.py` (수정) — `_find_subdir()` NFD/NFC 안전 경로 탐색, calibrator 날짜별 캐시 분리 (`_calibrator_cache`), `build_tg_data()`에서 `result.params["date"]` 사용
- `web/Dockerfile` (수정) — `COPY rawdata/` 추가
- `web/docker-compose.yml` (수정) — `../output:/app/output` 볼륨 마운트 추가
- `web/docker-compose.gpu.yml` (신규) — GPU 서버용 docker-compose
- `web/Dockerfile.gpu` (신규) — NVIDIA CUDA 12.1 + PyTorch GPU 이미지
- `.dockerignore` (수정) — `rawdata` → `rawdata/*.zip` (rawdata 포함)
- `data/incidents/example_incidents.json` (수정) — trigger_time 날짜 제거, 시간만 저장
- `data/incidents/test.json` (수정) — trigger_time 날짜 제거, 시간만 저장
- `data/schedule/2025-03-01.json` ~ `2025-03-10.json` (신규) — 10일분 스케줄 생성
- `utils/data_generator/gen_schedule.py` (수정) — rawdata 디렉토리 날짜 폴백 (`base_date` 이하 가장 가까운 선택)

**변경 내용:**

1. **기본 날짜 2025-03-06으로 변경**:
   - 프론트엔드 store, 백엔드 기본값 일괄 변경 (2026-03-06 → 2025-03-06)
   - 날짜 선택기: `<select>` 방식 취소 → `<input type="date">`로 원복 (사용자 자유 입력)

2. **이례상황 trigger_time 날짜 불일치 버그 수정**:
   - Before: `trigger_time`에 `T`가 있으면 그대로 사용 → 이전 저장된 `2026-03-06T05:45:00`이 그대로 전달
   - After: 항상 시간 부분만 추출 후 시뮬레이션 날짜로 교체 → `2025-03-06T05:45:00`
   - 이례상황 파일도 시간만 저장하도록 변경 (`"05:45:00"`)

3. **Docker rawdata 누락 수정**:
   - `.dockerignore`에서 `rawdata` 제외 → `rawdata/*.zip`만 제외
   - Dockerfile에 `COPY rawdata/` 추가
   - macOS NFD 한글 파일명 문제: `_find_subdir()` 헬퍼로 NFC/NFD 무관 디렉토리 탐색

4. **Docker output 영속화**:
   - `docker-compose.yml`에 `../output:/app/output` 볼륨 추가
   - 리빌드해도 시뮬레이션 이력 유지

5. **calibrator 날짜별 캐시 분리**:
   - Before: `_cache`에 calibrators 고정 (SCHEDULE_PATH 기반, 첫 호출 시 한 번만 빌드)
   - After: `_calibrator_cache = {schedule_path: calibrators}`, 날짜별로 분리 캐시
   - `_build_all_calibrators(schedule_path=...)` 파라미터 추가
   - `build_tg_data()`: `result.params["date"]`에서 날짜 추출

6. **gen_schedule.py rawdata 폴백**:
   - `rawdata/schedule_table/` 아래 디렉토리 목록에서 `base_date` 이하 가장 가까운 선택
   - 추후 rawdata 날짜별 디렉토리 추가 시 자동 반영

7. **GPU Docker 지원**:
   - `docker-compose.gpu.yml`: NVIDIA GPU 할당, `Dockerfile.gpu` 참조
   - `Dockerfile.gpu`: `nvidia/cuda:12.1.0-cudnn8-runtime` 베이스, PyTorch CUDA 12.1

**검증:**
- 프론트엔드 빌드: 373KB (정상)
- Docker: calibrators=68, stop_tc_map=122, stations=4 확인
- 스케줄 파일 2025-03-01~10 생성 + 내부 날짜 정확 확인
- 이례상황 날짜 자동 교체 로직 확인

---

### 2025-03-08 — TimeSlider 이례상황 구간 마커 추가

**수정 파일:**
- (수정) `web/frontend/src/components/ls/TimeSlider.jsx`
- (수정) `web/frontend/src/components/ls/LineSchematic.jsx`

**변경 내용:**
1. **TimeSlider 이례상황 마커**: 운행재생 하단 플레이바에 이례상황 시간 구간을 색상 바로 표시
   - `EMERGENCY_STOP`: 빨간색 (`rgba(239,68,68,0.5)`)
   - `TC_FAULT`: 노란색 (`rgba(251,191,36,0.5)`)
   - `SPEED_RESTRICT`: 주황색 (`rgba(249,115,22,0.5)`)
   - 마우스 hover 시 tooltip으로 이례상황 유형, 시작~종료 시각 표시
   - 최소 너비 0.3% 보장 (짧은 이례상황도 시각적으로 확인 가능)
2. **커스텀 슬라이더 트랙**: 기존 native `<input type="range">`를 커스텀 트랙으로 교체
   - 배경 트랙 + 진행 표시 (파란색) + 원형 thumb + 이례상황 마커 레이어
   - 숨겨진 native range input으로 키보드/드래그 지원 유지
   - 트랙 클릭 시 해당 시점으로 즉시 이동 (onImmediateChange)
3. **데이터 흐름**: `tgData.incidents` (백엔드 `_build_tg_incidents`에서 생성) → `LineSchematic` → `TimeSlider`
   - 각 incident에 `trigger_time`, `end_time`, `type`, `id` 포함
   - 백엔드 변경 없음 (기존 데이터 활용)

**검증:**
- 이례상황 있는 시뮬레이션 실행 후 TimeSlider에 색상 마커 표시 확인 필요

---

### 2025-03-08 — 전체 점검 및 버그 수정 (코드 리뷰)

**수정 파일:**
- (수정) `web/backend/app/services/incident_service.py`
- (수정) `web/backend/app/models/schemas.py`
- (수정) `web/backend/app/services/tg_data_service.py`
- (수정) `web/backend/app/services/ls_data_service.py`
- (수정) `web/backend/app/routers/stream.py`
- (수정) `web/frontend/src/components/control/IncidentForm.jsx`
- (수정) `web/frontend/src/api/websocket.js`
- (신규) `web/frontend/src/components/ErrorBoundary.jsx`
- (수정) `web/frontend/src/App.jsx`
- (수정) `web/frontend/src/components/ls/LineSchematic.jsx`

**변경 내용:**
1. **Path traversal 수정** (incident_service.py): `_safe_path()` 헬퍼 추가 — `os.path.basename()`으로 디렉토리 탈출 방지
2. **Pydantic 입력 검증 강화** (schemas.py): `type`/`model`에 `Literal` 적용, `duration_seconds`에 `gt=0`, `speed_factor`에 `gt=0, le=1.0`, `seed`에 `ge=0`
3. **CSV 시간 파싱 방어** (tg_data_service.py): `parts` 길이 <2 시 skip, `int()` 변환 실패 시 skip
4. **이례상황 시간 범위 검증** (IncidentForm.jsx): `parseInt + clamp(0-23, 0-59)` 적용
5. **WebSocket 예외 분리** (stream.py): `WebSocketDisconnect`와 `JSONDecodeError` 분리 처리, 로그 출력
6. **WS 파싱 에러 로그** (websocket.js): 빈 `catch`를 `console.warn`으로 변경
7. **중복 import 제거** (ls_data_service.py): 함수 내 `from datetime import timedelta` → 모듈 상단 import
8. **ErrorBoundary 추가** (ErrorBoundary.jsx, App.jsx): 흰 화면 대신 에러 메시지 + 다시시도 버튼
9. **tgData 변수 누락 수정** (LineSchematic.jsx): `useSimulationStore`에서 `tgData` 구독 추가

**검증:**
- 시뮬레이터 89/89 테스트 통과
- Pydantic: 잘못된 type/model/duration 거부 확인
- Path traversal: `../../../etc/passwd` → `passwd`로 안전하게 변환 확인
- 프론트엔드 빌드: 376KB (정상)

---

### 2025-03-08 — 지연 전파 분석 개선

**수정 파일:**
- (수정) `web/backend/app/routers/results.py` — `get_delay_propagation()` 전면 재작성
- (수정) `web/frontend/src/components/results/DelayPropagation.jsx` — 테이블 컬럼 추가

**변경 내용:**
1. **방향 필터링**: 이례상황 대상에서 방향을 추론하여 해당 방향 열차만 분석
   - EMERGENCY_STOP: 대상 열차의 방향
   - TC_FAULT: 해당 TC를 경유하는 열차들의 방향(들)
   - SPEED_RESTRICT: 해당 TC들을 경유하는 열차들의 방향(들)
2. **경로 필터링**: TC_FAULT/SPEED_RESTRICT 시 `route_track_list`에 해당 TC가 포함된 열차만 후보
3. **기존 지연 분리**: 이례상황 발생 전 마지막 역의 지연을 baseline으로 측정, 신규 지연(new_delay) = 총 지연 - baseline
4. **STAY 증거 확인**: 이례상황 시간 창(trigger~end) 동안 해당 열차에 STAY_START 이벤트가 있었는지 확인
5. **UI 개선**: 방향 컬럼, 신규지연/기존지연 분리, STAY 확인 표시, 방향 표시 추가

**검증:**
- 프론트엔드 빌드: 377KB (정상)
- 하행 이례상황 시 상행 열차가 영향 목록에서 제외되는지 확인 필요

---

### 2025-03-08 — 미사용 파일 정리 및 인벤토리 문서화

**수정 파일:**
- (신규) `doc/FILE_INVENTORY.md` — 런타임/도구/생성 데이터 파일 인벤토리
- (삭제) `utils/railway_network/data/TB_Lncr_Hstry_260121.csv` (75MB) — 분석 잔여물
- (삭제) `utils/railway_network/data/TB_Lncr_Hstry_a0035.csv` (6.8MB) — 분석 잔여물
- (삭제) `utils/railway_network/data/track_occupancy_with_speed_smoothed.csv` — 분석 잔여물
- (삭제) `utils/railway_network/data/train_path_A0116.txt` — 분석 잔여물
- (삭제) `utils/railway_network/data/train_path_A0118.txt` — 분석 잔여물
- (삭제) `utils/railway_network/data/trains_gm_dj_2025-03-06.csv` — 분석 잔여물
- (삭제) `utils/railway_network/data/trains_no_db_2025-03-06.csv` — 분석 잔여물
- (삭제) `utils/railway_network/data/trains_no_gm_dj_2025-03-06.csv` — 분석 잔여물
- (삭제) `utils/railway_network/data/load_lncr_hstry.sh` — 분석 잔여물
- (삭제) `utils/railway_network/data/load_lncr_hstry_A0035.sh` — 분석 잔여물
- (삭제) `utils/railway_network/data/query1.txt` — 분석 잔여물
- (삭제) `utils/railway_network/data/query2.txt` — 분석 잔여물
- (삭제) `utils/railway_network/data/cctc_trk_kilometer.xlsx` — 분석 잔여물
- (삭제) `utils/railway_network/visualize_train_path-v7.py` — 구 시각화 스크립트 (plot_tg.py로 대체됨)
- (삭제) `utils/railway_network/redis/` — 미사용 Redis 유틸리티 폴더
- (삭제) `utils/data_generator/config_full_busan.py` — 부산 확장용 미사용 설정
- (삭제) `web/backup_before_websocket/` — 구 백업 폴더
- (삭제) `data/schedule/2026-03-06.json` — 날짜 범위 밖 스케줄 (2025-03-01~10 사용중)
- (삭제) `__pycache__/` 디렉토리 15개
- (삭제) `utils/railway_network/data/고속선sql입력데이터/` 미사용 SQL 18개 (~66MB)
- (삭제) `utils/railway_network/data/sql입력데이터/sql입력데이터/` 미사용 SQL 25개 (~1.98GB)
- (삭제) `utils/railway_network/data/sql입력데이터/{init-scripts/,load_data.sh,my.cnf}` — Docker/MySQL 보조 파일
- (수정) `doc/FILE_INVENTORY.md` — SQL 섹션을 실제 유지 파일 3개로 갱신

**변경 내용:**
1. 코드 전체를 추적하여 런타임/도구/생성기에서 실제로 참조하는 파일과 미참조 파일을 분류
2. `doc/FILE_INVENTORY.md`에 5개 섹션으로 정리: 런타임 필수, 생성 도구, 독립 분석 도구, SQL 원본, 생성기 참조 모듈
3. 미참조 파일 ~82MB 삭제 (대부분 초기 분석 시 생성된 CSV/sh/txt 잔여물)

**검증:**
- 삭제 후 잔여 파일 확인: `utils/railway_network/data/`에 SQL 입력데이터 + `trn_targets*.csv`만 남음
- `__pycache__` 0개 확인
- 삭제 대상 파일 모두 `No such file or directory` 확인
- 생성기 SQL 참조 3개 파일 정상 존재 확인
- 시뮬레이터 89/89 테스트 통과

---

### 2025-03-08 — 데이터 생성 가이드 문서 작성

**수정 파일:**
- (신규) `doc/DATA_GENERATION.md` — 생성기 사용법, 입출력 상세, 의존성 맵
- (수정) `utils/data_generator/config.py` — 삭제된 `config_full_busan.py` 주석 참조 제거

**변경 내용:**
- 생성기 전체/개별 실행 방법, 의존성 순서, 각 스크립트별 입출력 파일 상세 정리
- 날짜별 스케줄 일괄 생성 커맨드, 구간 확장 시 수정할 설정 안내
- `config.py`의 `config_full_busan.py` 참조 주석 3곳 제거 (파일 삭제됨)

**검증:**
- 시뮬레이터 89/89 테스트 통과

---

### 2026-03-08 — 대시보드 UI/UX 전면 개편 (사이드바 + 헤더)

**수정 파일:**
- (수정) `web/frontend/src/styles/variables.css` — 다크 사이드바 테마 CSS 변수 추가
- (수정) `web/frontend/src/styles/global.css` — .sidebar-panel 다크 폼/버튼/라벨, .status-dot 펄스 애니메이션
- (수정) `web/frontend/src/components/layout/Sidebar.jsx` — 다크 테마 전면 재작성
- (수정) `web/frontend/src/components/layout/HeaderBar.jsx` — 상태 dot 펄스, pill 태그, StatChip
- (수정) `web/frontend/src/components/control/SimulationControl.jsx` — 알림 색상 다크 대응
- (수정) `web/frontend/src/components/control/IncidentEditor.jsx` — 다크 테마 (sidebar 변수)
- (수정) `web/frontend/src/components/control/IncidentForm.jsx` — 폼 컨테이너/텍스트 다크 대응
- (수정) `web/frontend/src/utils/icons.js` — Activity 아이콘 추가

**변경 내용:**
- 사이드바: 화이트 → 다크 네이비(#0f172a). 브랜딩, 32px 아이콘 네비, 접이식 패널, 이력, 버전 푸터
- 헤더바: 상태 dot 펄스, 진행률, 모델+날짜 pill, 요약 StatChip, 시뮬 ID
- CSS: sidebar-panel 스코핑으로 다크 폼 자동 적용
- IncidentForm: 컨테이너/텍스트 sidebar 변수 적용

**검증:**
- `npm run build` 성공 (381KB, 에러 없음)

---

### 2026-03-08 — TG 시각화 라이트/다크 테마 대응

**수정 파일:**
- (수정) `web/frontend/src/components/tg/TGCanvas.jsx` — useThemeColors 연동, D3 하드코딩 색상 → tc.* 테마 색상
- (수정) `web/frontend/src/components/tg/TGTooltip.jsx` — 툴팁 배경/글자/테두리/그림자 → tc.* 테마 색상
- (수정) `web/frontend/src/components/tg/TrainGraph.jsx` — 스트리밍 진행 오버레이 → CSS 변수
- (수정) `web/frontend/src/components/tg/TGControls.jsx` — 패널 배경 rgba(255,255,255,0.95) → var(--color-surface), 스케줄 라벨 → var(--color-success)
- (수정) `web/frontend/src/components/tg/TGBottomBar.jsx` — 스케줄 라벨 #4CAF50 → var(--color-success)

**변경 내용:**
- TGCanvas: 역 참조선 #9e9e9e → tc.grid, 역명 라벨 #6b7280/#424242 → tc.textMuted/tc.text, 역명 배경 white → tc.canvasBg, 스케줄선 #4CAF50 → tc.scheduleLine, 호버 도트 #1e293b/white → tc.text/tc.canvasBg, tc를 useCallback deps에 추가
- TGTooltip: 배경 rgba(15,23,42,0.95) → tc.tooltipBg, 글자 #f1f5f9 → tc.tooltipText, 그림자 → tc.shadow, 테두리 추가 tc.tooltipBorder
- TrainGraph: 스트리밍 진행 오버레이 rgba(0,0,0,0.6)/#fff → var(--color-surface)/var(--color-text)
- TGControls: 패널 배경 rgba(255,255,255,0.95) → var(--color-surface), 스케줄 라벨 → var(--color-success)
- TGBottomBar: 스케줄 라벨 → var(--color-success)
- TrainDetailPanel: 이미 CSS 변수 사용 중 → 변경 불필요
- 방향 색상(#3b82f6 DOWN, #ef4444 UP), 이례상황 색상, PNG export 흰 배경은 의도적으로 유지

**검증:**
- `npm run build` 성공 (384KB, 에러 없음)

---

### 2026-03-08 — Results/Control 컴포넌트 라이트/다크 테마 CSS 변수 전환

**수정 파일:**
- (수정) `frontend/src/components/results/SummaryCards.jsx` — `#eff6ff` → `var(--color-primary-light)`, `#1e40af` → `var(--color-primary)`
- (수정) `frontend/src/components/results/StopRecordsTable.jsx` — `#fffbeb` → `rgba(245, 158, 11, 0.1)`, `#92400e` → `var(--color-warning)`
- (수정) `frontend/src/components/results/EventLogTable.jsx` — 로딩 오버레이 `rgba(255,255,255,0.7)` → `var(--color-surface)` + opacity 분리 구조
- (수정) `frontend/src/components/results/DelayHeatmap.jsx` — null/early 셀 색상, 툴팁 배경/텍스트, 범례 조기 색상 → CSS 변수
- (수정) `frontend/src/components/results/DelayPropagation.jsx` — `#fef2f2` → `rgba(239,68,68,0.08)`, 방향색 → CSS 변수
- (수정) `frontend/src/components/results/TrainDetailPanel.jsx` — `#fef2f2` → `rgba(239,68,68,0.08)`, boxShadow → `var(--shadow-md)`
- (수정) `frontend/src/components/control/SimulationControl.jsx` — `#fbbf24` → `var(--color-warning)`, `#f87171` → `var(--color-danger)`, 진행바 접두사 누락 수정
- (수정) `frontend/src/components/control/TrainSelector.jsx` — 방향색 → `var(--color-primary)`/`var(--color-danger)`
- (수정) `frontend/src/components/ErrorBoundary.jsx` — 전체 하드코딩 색상 → CSS 변수 전환

**변경 내용:**
- Results/Control 영역 9개 컴포넌트의 하드코딩된 hex/rgba 색상값을 CSS 변수로 전환
- 히트맵 색 스케일(데이터 시각화용)은 고정 유지, 컨테이너/텍스트/툴팁만 CSS 변수화
- SimulationControl 진행바에서 접두사 없는 CSS 변수(`--border`, `--primary`, `--text-secondary`) → `--color-*` 접두사 수정
- ErrorBoundary: 기존 다크모드 전용 하드코딩에서 테마 반응형으로 전환
- EventLogTable 로딩 오버레이: 배경과 스피너를 분리하여 opacity가 스피너에 영향을 주지 않도록 구조 변경
- 방향색(하행/상행)은 `var(--color-primary)`/`var(--color-danger)` 매핑

**검증:**
- `npm run build` 성공 (385KB, 에러 없음)

---

### 2026-03-08 — LS (Line Schematic) 컴포넌트 라이트/다크 테마 전환 지원

**수정 파일:**
- (수정) `frontend/src/components/ls/LSCanvas.jsx` — 정적 `C` 색상 객체를 `useThemeColors()` 훅 기반 동적 객체로 교체
- (수정) `frontend/src/components/ls/LineSchematic.jsx` — 컨테이너/스탯바/범례/로딩 오버레이 하드코딩 색상 → CSS 변수
- (수정) `frontend/src/components/ls/TimeSlider.jsx` — 슬라이더 트랙/썸/버튼/속도 배지 하드코딩 색상 → CSS 변수
- (수정) `frontend/src/components/ls/LSInfoPanel.jsx` — 패널 배경/테두리/텍스트 하드코딩 색상 → CSS 변수

**변경 내용:**
- LSCanvas: `import useThemeColors`, `useMemo`로 `C` 객체 생성, D3 렌더 useCallback에 `C` 의존성 추가
  - Before: `const C = { bg: '#0f172a', trackFree: '#334155', ... }` (모듈 수준 정적 객체)
  - After: `const C = useMemo(() => ({ bg: tc.canvasBg, trackFree: tc.trackFree, ... }), [tc])` (컴포넌트 내 동적 객체)
  - 선택 링 `#f8fafc` → `C.station`, 열차 라벨 `#94a3b8` → `C.textSecondary`
  - 인시던트 카드 배경 `rgba(15,23,42,0.92)` → `C.overlayBg`
- LineSchematic: `#0f172a` 배경 → `var(--color-bg)`, `#e2e8f0` 텍스트 → `var(--color-text)`, 범례/로딩 오버레이 → `var(--color-surface)` + `var(--color-border)`, 스탯바 → CSS 변수
- TimeSlider: 컨테이너 → `var(--color-surface)`, 슬라이더 트랙 → `var(--color-border)`, 프로그레스/썸 → `var(--color-primary)`, 속도 버튼 → `var(--color-primary-light)`, 시간 레이블 → `var(--color-text-muted)`
- LSInfoPanel: 배경 → `var(--color-surface)`, 테두리 → `var(--color-border)`, 그림자 → `var(--shadow-md)`, 텍스트 → `var(--color-text)`/`var(--color-text-muted)`
- 의미적 색상(방향 blue/red, 인시던트 yellow/orange/red, 정차 yellow)은 테마 불변으로 유지

**검증:**
- `npm run build` 성공 (385KB, 에러 없음)

---

### 2026-03-08 — 이례상황 이력 로드 + 수정 기능 + LS STAY 시각화

**수정 파일:**
- (수정) `web/backend/app/routers/results.py` — summary 응답에 `incidents_input` 포함
- (수정) `web/backend/app/services/ls_data_service.py` — STAY 상태 감지 + stats에 stay 카운트
- (수정) `web/frontend/src/store/simulationStore.js` — fetchSummary에서 incidents_input → incidents 자동 로드
- (수정) `web/frontend/src/components/control/IncidentEditor.jsx` — 클릭 수정, hover/active 스타일
- (수정) `web/frontend/src/components/control/IncidentForm.jsx` — edit 모드 (editIncident, onUpdate, 프리필)
- (수정) `web/frontend/src/components/ls/LSCanvas.jsx` — STAY 다이아몬드 인디케이터
- (수정) `web/frontend/src/components/ls/LineSchematic.jsx` — STAY 범례 + 스탯바

**변경 내용:**
- 실행 이력 선택 시 이례상황이 자동 로드됨
- 이례상황 목록 클릭 → 수정 폼 (프리필, "수정" 버튼)
- LS에서 STAY 열차를 주황 다이아몬드로 시각화 (펄스 애니메이션)

**검증:**
- `npm run build` 성공 (387KB, 에러 없음)

---

### 2026-03-08 — TG 바텀바 열차 분석 패널 (속도-시간 + 지연 비교)

**수정 파일:**
- (신규) `web/frontend/src/components/tg/TrainAnalysisPanel.jsx` — SpeedChart (D3 속도-시간) + DelayChart (역 도착 지연)
- (수정) `web/frontend/src/components/tg/TGBottomBar.jsx` — 열차 선택 시 좌우 분할 레이아웃

**변경 내용:**
- TG에서 열차 클릭 시 바텀바가 자동 확장되어 좌측=열차선택, 우측=분석패널 표시
- SpeedChart: 연속 TG 포인트로 구간 평균속도 계산, curveStepAfter 라인차트, STAY/정차 구간 배경 강조
- DelayChart: schedule_lines 기반 계획 도착시간 보간 → 실제 도착과 비교, 색상별 지연량 바
- X 버튼으로 분석 패널 닫기 (selectedTrain 해제)
- 열차 미선택 시 기존 동작 유지 (열차선택 탭 전체 폭)

**검증:**
- `npm run build` 성공 (396KB, 에러 없음)

---

### 2026-03-08 — TG Canvas UX 전면 개선 (줌 유지, 팬 감속, 히트영역)

**수정 파일:**
- (수정) `web/frontend/src/components/tg/TGCanvas.jsx` — 줌 상태 ref 관리, 선택 스타일 분리, 히트 영역, 팬 감속

**변경 내용:**

1. **줌/위치 유지 (핵심 UX 수정)**:
   - Before: `selectedTrain`이 render useCallback deps에 포함 → 선택/해제 시 전체 SVG 리렌더 + 줌 리셋
   - After: `transformRef`, `xExtraRef`, `selectedTrainRef`, `onSelectTrainRef`, `onHoverRef` 등 ref 분리
   - selectedTrain을 render useCallback deps에서 제거, 별도 경량 useEffect로 스타일만 업데이트
   - 열차 선택/해제 시 줌 배율·위치 완전 유지

2. **열차 선택 경량 업데이트**:
   - `trainPathsRef`에 각 열차의 visible/hit DOM 참조 저장
   - `useEffect([selectedTrain])`에서 attr만 변경 (stroke-width, opacity)
   - 선택 시: 해당 열차 stroke-width=3, 나머지 opacity=0.12
   - 해제 시: 모든 열차 원래 상태 복원

3. **12px 투명 히트 영역**:
   - 각 열차 path 뒤에 투명 stroke-width=12 히트 path 추가
   - 가는 선(1.5px)도 쉽게 클릭/호버 가능

4. **호버 라인 하이라이트**:
   - 마우스 오버 시 해당 열차 path stroke-width 일시적 증가
   - 호버 도트: 채움 없는 링 스타일 (fill: none, stroke only)

5. **팬 감속 (quadratic dampening)**:
   - X축 확대 시 패닝 속도를 `xExtra²`로 나눠 감속
   - Before: X+ 상태에서 마우스 조금만 움직여도 그래프가 확 이동
   - After: X 확대 배율에 비례하여 패닝 속도 자동 감소

6. **더블클릭 줌 비활성화**: `.filter((event) => event.type !== 'dblclick')`

---

### 2026-03-08 — TrainDetailPanel 플로팅 오버레이 변환

**수정 파일:**
- (수정) `web/frontend/src/components/tg/TrainDetailPanel.jsx` — flex 사이드바 → 드래그 가능 플로팅 패널
- (수정) `web/frontend/src/components/tg/TrainGraph.jsx` — flex 래퍼 제거, detail 패널을 차트 영역 내부에 배치
- (수정) `web/frontend/src/utils/icons.js` — GripHorizontal 아이콘 추가

**변경 내용:**
- **레이아웃 변경**: flex sidebar → `position: absolute` 플로팅 오버레이
  - 기본 위치: right: 12, top: 12
  - 드래그 가능: 헤더 영역 mousedown/mousemove/mouseup
  - 반투명: opacity 0.95, backdropFilter: blur(8px)
  - 너비 260px (기존 280px에서 축소)
- **차트 리사이즈 제거**: 기존에는 열차 선택 시 차트 영역이 축소 → ResizeObserver → 재렌더 → 뷰 리셋 발생
  - After: 차트 크기 불변, 오버레이가 위에 떠있기만 함
- **GripHorizontal 아이콘**: 드래그 핸들 역할, cursor: grab

---

### 2026-03-08 — TG 바텀바 고정 높이 + 속도 프로파일 개선 + 출발 지연

**수정 파일:**
- (수정) `web/frontend/src/components/tg/TGBottomBar.jsx` — 고정 높이 260px (열차 선택 시), 좌우 위치 교체
- (수정) `web/frontend/src/components/tg/TrainAnalysisPanel.jsx` — 속도 프로파일 전면 재작성, 출발 지연 추가

**변경 내용:**

1. **바텀바 고정 높이**:
   - 열차 선택 시 `height: 260px` 고정 (역 개수 무관)
   - Before: 역 개수에 따라 높이 변동 → 상단 차트 위아래 진동
   - After: 안정적인 레이아웃

2. **좌우 분할 위치 교체**:
   - 좌측: TrainAnalysisPanel (속도+지연)
   - 우측: TrainSelector

3. **속도 프로파일 6단계 개선**:
   - Raw 계산: 연속 TG 포인트 간 거리/시간 → km/h
   - Median filter (window=7): 극단 노이즈 제거
   - Moving average (window=7): 추가 스무딩
   - Dwell detection: dt>3초 && speed<1 → 정차 구간 start/end에 zero point 삽입
   - Segment splitting: zero point 기준으로 구간 분리 → 구간별 독립 D3 path
   - **Quadratic decel/accel ramps (60초)**: 정차 직전 60초 구간의 실제 데이터를 pop하고 합성 감속 커브로 교체
     - 감속: `v * (1 - frac)²` → 매끄러운 정지
     - 가속: `v * frac²` → 점진적 출발
   - 타이틀: "구간 평균속도" → "속도 프로파일"

4. **출발 지연 (DelayChart)**:
   - 기존: 도착 지연("착")만 표시
   - 추가: 출발 지연("발") 표시
   - 계산: time-sorted schedule에서 first crossing = planned arrival, last crossing = planned departure
   - UI: "착"/"발" 라벨 (fontSize 9, fontWeight 600), 바 사이 gap 12px

---

### 2026-03-08 — DES 병렬화 전략 문서 작성

**신규 파일:**
- (신규) `doc/PARALLEL_SIMULATION_STRATEGY.md` — DES 병렬화 전략 분석 (전국 확장 관점)

**변경 내용:**
- 현재 DES 아키텍처의 병렬화 제약 분석
- 5가지 전략 상세 분석:
  1. **공간 분할 (Spatial Decomposition)**: 구간별 Zone 단위 병렬 실행 — 권장
  2. **시간 윈도우 (Time Window)**: 시간 슬라이스별 병렬
  3. **Time Warp (낙관적)**: 롤백 기반 — 비권장
  4. **시나리오 병렬 (Scenario Parallelism)**: 즉시 적용 가능 — 권장
  5. **하이브리드**: 최적 조합
- 전국 규모 추정: ~15,000 TCs, ~2,000 열차, ~500,000 이벤트
- 4단계 구현 로드맵
- Zone 경계 처리, 데이터 파티셔닝, 예측 모델 분산 코드 스케치
- STAY 인덱스 최적화: O(N) 풀 스캔 → O(1) 해시맵 룩업

---

### 2026-03-09 — 실행 이력에 시뮬레이션 소요 시간 표시

**수정 파일:**
- `web/backend/app/services/simulator_service.py` (수정)
- `web/frontend/src/components/layout/Sidebar.jsx` (수정)

**변경 내용:**
- **백엔드**: `run_simulation()`, `run_simulation_with_history()` 에서 `sim.run()` 전후로 `time.time()` 측정, `summary["elapsed_seconds"]`에 저장
  - Before: 실행 시간 미추적
  - After: `summary.elapsed_seconds` (소수점 2자리 초)
- **프론트엔드**: Sidebar 실행 이력 항목에 소요 시간 표시
  - 60초 미만: `12.3s` 형식
  - 60초 이상: `2m30s` 형식
  - 기존 이력(elapsed 없음)은 표시하지 않음

**검증:** 기존 `list_all()`이 이미 `summary` 전체를 반환하므로 API 변경 없이 프론트에서 `sim.summary.elapsed_seconds` 접근 가능

---

### 2026-03-09 — SCHEDULE_PATH (train_schedule.json) 하드코딩 제거

**수정 파일:**
- `web/backend/app/services/tg_data_service.py` (수정)
- `web/backend/app/services/ls_data_service.py` (수정)
- `web/backend/app/services/simulator_service.py` (수정)
- `web/backend/app/routers/static_data.py` (수정)

**증상:** Docker/GPU 서버에서 `/results/tg_data` API 호출 시 500 에러
```
FileNotFoundError: No such file or directory: '/app/data/schedule/train_schedule.json'
```

**원인:** `SCHEDULE_PATH` (= `data/schedule/train_schedule.json`) 를 직접 참조하는 코드가 4곳 남아있었음.
날짜별 스케줄(`2025-03-06.json` 등)로 전환했지만 legacy `train_schedule.json`을 직접 여는 경로가 잔존.
특히 `_build_tg_incidents()`가 `_get_rawdata_cache()`를 date 인자 없이 호출하면서 발생.

**수정:**
- `_build_tg_incidents()`: 이미 로드된 `sch_stn_dist`를 인자로 전달 (불필요한 `_get_rawdata_cache()` 재호출 제거)
- `_get_rawdata_cache()`: date 없을 때 `SCHEDULE_PATH` 대신 `get_schedule_path("2025-03-06")` 사용
- `get_track_distances()`: 동일하게 `get_schedule_path()` 사용
- `ls_data_service.py`: `SCHEDULE_PATH` → `get_schedule_path("2025-03-06")`
- `static_data.py`: `SCHEDULE_PATH` → `get_schedule_path("2025-03-06")`
- 불필요해진 `SCHEDULE_PATH` import 모두 제거

**검증:** 시뮬레이션 실행 + `build_tg_data()` + `build_track_layout()` 모두 정상 동작 확인
