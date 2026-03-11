from dataclasses import dataclass, field
from typing import List

@dataclass
class Train:
    train_id: str
    current_track: str = ""
    route: List[str] = field(default_factory=list)
    speed: float = 0.0  # m/s
