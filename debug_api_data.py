import os
import sys
import json
from datetime import datetime

# Add web/backend to sys.path
BASE_DIR = "/home/imr/AI/jhi/railway_micro_simulator-main"
sys.path.append(os.path.join(BASE_DIR, "web/backend"))

from app.services.result_store import SimulationResult
from app.services.tg_data_service import build_tg_data, _get_rawdata_cache

def debug():
    # Load the real simulation result that was failing
    sim_id = "18f8fe411fd8"
    json_path = os.path.join(BASE_DIR, f"output/web_results/{sim_id}.json")
    
    with open(json_path, "r") as f:
        data = json.load(f)
    
    # result.params is None in the file
    res = SimulationResult(sim_id=sim_id, params=data.get("params"))
    res.event_log = data.get("event_log", [])
    res.stop_records = data.get("stop_records", [])
    res.schedules = data.get("schedules", [])
    
    tg_data = build_tg_data(res)
    
    trn = "A0001"
    trains = tg_data.get("trains", {})
    if trn in trains:
        a0001 = trains[trn]
        actual_points = a0001.get("actual_points", [])
        print(f"Train {trn} actual_points count: {len(actual_points)}")
        for i, pt in enumerate(actual_points):
            print(f"  [{i}] {pt['time']} {pt['lncr_nm']} {pt['distance_km']}")
            
        # Check cache used
        sim_date = "2025-03-06" # from event log
        cache = _get_rawdata_cache(date=sim_date)
        cal = cache["calibrators"].get(trn)
        if cal:
            print(f"Looking up tracks for {trn} in calibrator:")
            sample_tracks = ["E_T_0417D", "E_T_0435A", "E_T_0435B", "E_T_0433B", "E_T_0433C", "E_T_0433D"]
            for t in sample_tracks:
                print(f"  {t}: {cal['tc_cum'].get(t)}")
    else:
        print(f"Train {trn} not found in output")

if __name__ == "__main__":
    debug()
