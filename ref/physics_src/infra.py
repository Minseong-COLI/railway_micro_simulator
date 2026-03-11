from enum import Enum
from dataclasses import dataclass, field
from typing import List, Optional, Dict

class ZoneType(Enum):
    NORMAL = "NORMAL"
    TUNNEL = "TUNNEL"
    BRIDGE = "BRIDGE"
    STATION_APPROACH = "STATION_APPROACH"

class TrackState(Enum):
    RELEASE = "RELEASE"
    OCCUPIED = "OCCUPIED"
    LOCKED = "LOCKED"

class SignalState(Enum):
    STOP = "STOP"
    PROCEED = "PROCEED"

class SwitchDirection(Enum):
    NORMAL = "NORMAL"
    REVERSE = "REVERSE"

@dataclass
class TrackCircuit:
    """DB: TB_TRACK_STATIC 반영 엔티티"""
    track_circuit_id: str
    track_circuit_length_m: float
    track_circuit_gradient_permille: float = 0.0
    curve_radius_m: float = 0.0
    curve_cant_mm: float = 0.0
    curve_slack_mm: float = 0.0
    speed_limit_kmh: float = 0.0
    zone_type: ZoneType = ZoneType.NORMAL
    connected_next_circuit_ids: List[str] = field(default_factory=list)
    connected_prev_circuit_ids: List[str] = field(default_factory=list)
    switch_id: Optional[str] = None
    signal_id: Optional[str] = None
    
    # Runtime State
    state: TrackState = TrackState.RELEASE

@dataclass
class Signal:
    """신호기 상태 관리"""
    signal_id: str
    state: SignalState = SignalState.STOP

@dataclass
class Switch:
    """선로전환기 상태 관리"""
    switch_id: str
    direction: SwitchDirection = SwitchDirection.NORMAL
    is_locked: bool = False