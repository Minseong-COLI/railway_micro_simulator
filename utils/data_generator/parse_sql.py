# -*- coding: utf-8 -*-
"""SQL INSERT 문 파서 - SQL 덤프 파일에서 데이터 추출"""

import re


def parse_insert_statements(filepath, table_name=None):
    """
    SQL INSERT 문을 파싱하여 딕셔너리 리스트로 반환.

    Args:
        filepath: SQL 파일 경로
        table_name: 특정 테이블만 파싱 (None이면 전부)

    Returns:
        list[dict]: 각 행의 {컬럼명: 값} 딕셔너리 리스트
    """
    # INSERT 문 패턴: insert into TABLE(col1,col2,...) values (val1,val2,...);
    pattern = re.compile(
        r"insert\s+into\s+(\w+)\s*\(([^)]+)\)\s*values\s*\((.+?)\)\s*;",
        re.IGNORECASE,
    )

    results = []
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line.startswith("insert"):
                continue

            m = pattern.match(line)
            if not m:
                continue

            tbl = m.group(1)
            if table_name and tbl.lower() != table_name.lower():
                continue

            columns = [c.strip() for c in m.group(2).split(",")]
            raw_values = _parse_values(m.group(3))

            if len(columns) != len(raw_values):
                continue

            row = {}
            for col, val in zip(columns, raw_values):
                row[col] = _clean_value(val)
            results.append(row)

    return results


def _parse_values(values_str):
    """
    VALUES 절의 값들을 파싱.
    문자열 내 쉼표를 올바르게 처리.
    """
    values = []
    current = []
    in_quote = False
    i = 0

    while i < len(values_str):
        ch = values_str[i]

        if ch == "'" and not in_quote:
            in_quote = True
            current.append(ch)
        elif ch == "'" and in_quote:
            # 이스케이프된 따옴표 처리 ('')
            if i + 1 < len(values_str) and values_str[i + 1] == "'":
                current.append("''")
                i += 1
            else:
                in_quote = False
                current.append(ch)
        elif ch == "," and not in_quote:
            values.append("".join(current).strip())
            current = []
        else:
            current.append(ch)
        i += 1

    if current:
        values.append("".join(current).strip())

    return values


def _clean_value(val):
    """값 정리: 따옴표 제거, null 처리, 숫자 변환"""
    if val.lower() == "null":
        return None

    # CURRENT_TIMESTAMP 등 함수 호출
    if "(" in val and not val.startswith("'"):
        return val

    # 문자열 (따옴표로 감싸진 경우)
    if val.startswith("'") and val.endswith("'"):
        return val[1:-1].replace("''", "'")

    # 숫자
    try:
        if "." in val:
            return float(val)
        return int(val)
    except ValueError:
        return val
