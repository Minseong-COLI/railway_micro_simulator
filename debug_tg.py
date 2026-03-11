
import json
from datetime import datetime
from app.services.tg_data_service import build_tg_data
from app.services.result_store import SimulationResult

# Mock a result
result = SimulationResult("debug_sim", {"date": "2025-03-06"})
result.status = "completed"
# Load schedules for date
from app.config import get_schedule_path
with open(get_schedule_path("2025-03-06"), encoding="utf-8") as f:
    result.schedules = json.load(f)

result.event_log = [] # Empty sim events
result.stop_records = []

# Call build_tg_data
tg_data = build_tg_data(result)

# Check A0001
trains = tg_data.get("trains", {})
if "A0001" in trains:
    a0001 = trains["A0001"]
    print(f"A0001 actual_points count: {len(a0001.get('actual_points', []))}")
    
    # Check calibrator
    from app.services.tg_data_service import _get_rawdata_cache
    cache = _get_rawdata_cache("2025-03-06")
    cal = cache["calibrators"].get("A0001")
    if cal:
        print("A0001 tc_cum keys subset:")
        print(list(cal["tc_cum"].keys())[:10])
        for target in ["E_T_0417D", "E_T_0435A", "E_T_0435B", "E_T_0433B"]:
            print(f"  {target}: {cal['tc_cum'].get(target)}")
else:
    print("A0001 not found in trains")
