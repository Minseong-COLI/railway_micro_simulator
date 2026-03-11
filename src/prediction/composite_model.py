from __future__ import annotations
from typing import TYPE_CHECKING, Optional
from src.prediction.base import PredictionModel

if TYPE_CHECKING:
    from src.models.train import Train
    from datetime import datetime

class CompositePredictionModel(PredictionModel):
    """Wraps two prediction models: primary (for timing) and secondary (for profile)."""
    
    def __init__(self, primary: PredictionModel, secondary: PredictionModel):
        self.primary = primary
        self.secondary = secondary
        
    def predict_travel_time(
        self,
        train: Train,
        target_lncr: str,
        prev_lncr: Optional[str] = None,
        is_stopping: bool = False,
        target_time: Optional[datetime] = None,
        start_time: Optional[datetime] = None,
    ) -> float:
        # Run secondary (physics) first to populate its last_profile
        try:
            self.secondary.predict_travel_time(
                train, target_lncr, prev_lncr, is_stopping, target_time, start_time
            )
        except Exception:
            # Physics failure shouldn't stop the simulation
            pass
            
        # Run primary (AI) and return its result for discrete event simulation
        return self.primary.predict_travel_time(
            train, target_lncr, prev_lncr, is_stopping, target_time, start_time
        )

    @property
    def last_profile(self):
        """Expose the physics profile from the secondary model."""
        return getattr(self.secondary, "last_profile", [])
