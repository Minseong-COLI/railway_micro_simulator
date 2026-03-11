# -*- coding: utf-8 -*-
"""
데이터베이스 연결 설정

Docker 컨테이너 내부: train_mysql (컨테이너 이름)
로컬 개발 환경: localhost

환경변수로 오버라이드 가능:
  - DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME (기본 DB)
  - PATH_DB_HOST, PATH_DB_PORT, ... (경로 DB)
"""

import os
import mysql.connector

# Docker 내부인지 자동 감지 (/.dockerenv 파일 존재 여부)
IS_DOCKER = os.path.exists('/.dockerenv')


# =============================================================================
# 기본 DB 설정 (배선도 데이터: 고속선, 일반선 궤도회로)
# =============================================================================
DB_CONFIG = {
    'host': os.environ.get('DB_HOST', 'train_mysql' if IS_DOCKER else 'localhost'),
    'port': int(os.environ.get('DB_PORT', 3306)),
    'user': os.environ.get('DB_USER', 'trainuser'),
    'password': os.environ.get('DB_PASSWORD', 'trainpassword'),
    'database': os.environ.get('DB_NAME', 'traindb'),
    'charset': 'utf8mb4'
}
# DB_CONFIG = {
#     'host': 'localhost',
#     'port': 3307,
#     'user': 'energy',
#     'password': '7203',
#     'database': 'hstrydb',
#     'charset': 'utf8mb4',
# }


# =============================================================================
# 경로 DB 설정 (열차 이력 데이터: TB_LNCR_HSTRY)
# None이면 기본 DB 사용
# =============================================================================
# 경로 DB를 별도 서버에서 사용하려면 아래 주석을 해제하고 수정
# PATH_DB_CONFIG = {
#     'host': '129.254.231.253',
#     'port': 3306,
#     'user': 'energy',
#     'password': '7203',
#     'database': 'testdb',
#     'charset': 'utf8mb4'
# }
PATH_DB_CONFIG = {
    'host': 'localhost',
    'port': 3307,
    'user': 'energy',
    'password': '7203',
    'database': 'hstrydb',
    'charset': 'utf8mb4',
}

# 환경변수로 설정된 경우 사용, 아니면 None (기본 DB 사용)
# PATH_DB_CONFIG = None
if os.environ.get('PATH_DB_HOST'):
    PATH_DB_CONFIG = {
        'host': os.environ.get('PATH_DB_HOST'),
        'port': int(os.environ.get('PATH_DB_PORT', 3306)),
        'user': os.environ.get('PATH_DB_USER', 'trainuser'),
        'password': os.environ.get('PATH_DB_PASSWORD', 'trainpassword'),
        'database': os.environ.get('PATH_DB_NAME', 'traindb'),
        'charset': 'utf8mb4'
    }

# =============================================================================
# 연결 함수
# =============================================================================
def get_connection():
    """기본 DB 연결 반환 (배선도 데이터)"""
    return mysql.connector.connect(**DB_CONFIG)


def get_path_connection():
    """경로 DB 연결 반환 (열차 이력 데이터)

    PATH_DB_CONFIG가 None이면 기본 DB 사용
    """
    config = PATH_DB_CONFIG if PATH_DB_CONFIG else DB_CONFIG
    return mysql.connector.connect(**config)


def get_path_db_info():
    """경로 DB 정보 문자열 반환 (로깅용)"""
    config = PATH_DB_CONFIG if PATH_DB_CONFIG else DB_CONFIG
    return f"{config['host']}:{config['port']}/{config['database']}"
