import os
import json
from datetime import datetime, timedelta
from src.config import SimulationConfig
from src.core.event_manager import EventManager
from src.core.initializer import Initializer
from src.core.simulator import Simulator
from src.history.simulation_history import SimulationHistory
from src.runtime.infra_manager import InfraManager
from src.runtime.train_manager import TrainManager
from src.logic.track_circuit_graph import TrackCircuitGraph
from src.prediction.physics_model import PhysicsModel

def test_physics_model_integration(tmp_path):
    output_dir = tmp_path / "output"
    os.makedirs(output_dir, exist_ok=True)
    
    config = SimulationConfig(
        static_data_path="data/static",
        schedule_path="data/schedule/train_schedule.json",
        max_events=100
    )
    
    em = EventManager()
    tm = TrainManager()
    im = InfraManager()
    tg = TrackCircuitGraph()
    hist = SimulationHistory()
    
    init = Initializer(em, tm, im, tg)
    init.initialize(config)
    
    # Use PhysicsModel
    model = PhysicsModel(im)
    
    sim = Simulator(
        config=config,
        event_manager=em,
        train_manager=tm,
        infra_manager=im,
        track_graph=tg,
        prediction_model=model,
        history=hist
    )
    
    sim.run()
    hist.save(str(output_dir))
    
    # Verify output files
    assert os.path.exists(output_dir / "predicted_path.json")
    
    with open(output_dir / "predicted_path.json", encoding="utf-8") as f:
        path_data = json.load(f)
        assert len(path_data) > 0
        # Check structure
        sample = path_data[0]
        assert "trn_no" in sample
        assert "time" in sample
        assert "lncr_nm" in sample
        assert "rel_dist" in sample
    
    print("Integration test passed!")

if __name__ == "__main__":
    from pathlib import Path
    import shutil
    
    tmp = Path("tmp_test_physics")
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir()
    
    try:
        test_physics_model_integration(tmp)
    finally:
        shutil.rmtree(tmp)
