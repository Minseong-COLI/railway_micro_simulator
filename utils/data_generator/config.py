# -*- coding: utf-8 -*-
"""데이터 생성 설정"""

from pathlib import Path

# 프로젝트 루트
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

# 입력 경로
RAWDATA_DIR = PROJECT_ROOT / "rawdata"
SQL_HS_DIR = PROJECT_ROOT / "utils" / "railway_network" / "data" / "고속선sql입력데이터"
SQL_GL_DIR = PROJECT_ROOT / "utils" / "railway_network" / "data" / "sql입력데이터" / "sql입력데이터"

# 출력 경로
DATA_STATIC_DIR = PROJECT_ROOT / "data" / "static"
DATA_SCHEDULE_DIR = PROJECT_ROOT / "data" / "schedule"

# 대상 구간: 경부선 광명~대전
# 고속선 역코드 (2자리) - TRACKCIRCUITLINK의 E_T_ 프리픽스에서 추출
HS_STATION_CODES = [
    "04", "06", "08", "12", "14", "16", "18", "17",
    "20", "22", "24", "26", "28",
]

# 일반선 역코드 (6자리) - 크로스오버 연결 대상
GL_STATION_CODES = [
    "011621",  # 대전조차장
    "011668",  # 대전
]

# 크로스오버 연결점 (고속선↔일반선)
# (고속선 궤도, 일반선 궤도, 일반선 역코드)
CROSSOVER_LINKS = [
    ("E_T_2863A", "TK_TC2905", "011621"),
    ("E_T_2863B", "TK_23AT", "011621"),
    ("E_T_2863B", "TK_TC2905", "011621"),
    ("E_T_2863B", "TK_TC2907", "011621"),
    ("E_T_2902", "TK_TC2904", "011621"),
    ("E_T_3357A", "TK_TC3353T", "011668"),
    ("E_T_3357A", "TK_TC3401T", "011668"),
    ("E_T_3401", "TK_TC3401T", "011668"),
    ("E_T_3405", "TK_TC3401T", "011668"),
    ("E_T_3404B", "TK_TC3356T", "011668"),
    ("E_T_3357B", "TK_TC3401T", "011668"),
]

# 스케줄 역명 → 역코드 매핑 (STATION.csv 기반)
# stn_cd: IXLNO가 있으면 IXLNO(2자리), 없으면 TIDSSTATIONID(6자리)
STATION_NAME_TO_CODE = {
    "서울": "010000",
    "용산": "010032",
    "광명": "04",
    "천안아산": "20",
    "오송": "24",
    "대전": "011668",
    "김천구미": "47",
    "동대구": "013271",
    "경주": "74",
    "울산": "84",
    "부산": "014445",
}

# 시뮬레이션 대상 역 (광명~대전 범위)
# 스케줄에서 이 역들만 포함
TARGET_STATION_NAMES = {
    "광명", "천안아산", "오송", "대전",
}

# 스케줄 CSV 필터링: 중간 지점 키워드 (이 문자열이 포함되면 스킵)
SCHEDULE_SKIP_KEYWORDS = ["분기", "연동기계실", "연결선"]
