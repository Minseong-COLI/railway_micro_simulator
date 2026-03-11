from __future__ import annotations

import json
from typing import Optional

from src.models.pit import PITEntry


class TrackCircuitGraph:
    """궤도회로 연결 그래프 (PIT 기반)"""

    def __init__(self):
        self._pit: dict[str, PITEntry] = {}

    def load(self, filepath: str) -> None:
        """PIT 테이블 파일 로드"""
        with open(filepath, encoding="utf-8") as f:
            data = json.load(f)
        for item in data:
            entry = PITEntry(
                lncr_nm=item["lncr_nm"],
                next_up=item.get("next_up", []),
                next_down=item.get("next_down", []),
            )
            self._pit[entry.lncr_nm] = entry

    def get_entry(self, lncr_nm: str) -> Optional[PITEntry]:
        return self._pit.get(lncr_nm)

    def get_next_lncr(self, current_lncr: str, direction: str) -> Optional[str]:
        """현재 궤도에서 방향에 따른 다음 궤도 결정 (단일 후보만 반환)

        분기점(후보 2+)인 경우 None 반환 → 진로판단 필요
        """
        entry = self._pit.get(current_lncr)
        if entry is None:
            return None

        candidates = entry.next_up if direction == "UP" else entry.next_down

        if len(candidates) == 1:
            return candidates[0]
        # 0개(종단) 또는 2+개(분기점)이면 None
        return None

    def get_next_candidates(self, current_lncr: str, direction: str) -> list[str]:
        """다음 궤도 후보 전체 반환 (분기점 포함)"""
        entry = self._pit.get(current_lncr)
        if entry is None:
            return []
        return entry.next_up if direction == "UP" else entry.next_down

    def is_divergence(self, lncr_nm: str, direction: str) -> bool:
        """해당 궤도가 분기점인지 (다음 후보 2개 이상)"""
        return len(self.get_next_candidates(lncr_nm, direction)) >= 2

    def is_terminal(self, lncr_nm: str, direction: str) -> bool:
        """해당 궤도가 종단점인지 (다음 후보 0개)"""
        return len(self.get_next_candidates(lncr_nm, direction)) == 0

    def get_prev_lncrs(self, lncr_nm: str, direction: str) -> list[str]:
        """해당 궤도의 이전 궤도 목록 (역방향 조회)"""
        result = []
        for name, entry in self._pit.items():
            nexts = entry.next_up if direction == "UP" else entry.next_down
            if lncr_nm in nexts:
                result.append(name)
        return result

    def get_route_track_list(
        self,
        start_lncr: str,
        end_lncr: str,
        direction: str,
    ) -> list[str]:
        """시작→종료 궤도까지의 궤도 리스트 (직선 구간만, 분기 무시)"""
        path = []
        current = start_lncr
        visited = set()
        while current and current != end_lncr:
            if current in visited:
                break
            visited.add(current)
            path.append(current)
            current = self.get_next_lncr(current, direction)
        if current == end_lncr:
            path.append(end_lncr)
        return path

    @property
    def entry_count(self) -> int:
        return len(self._pit)
