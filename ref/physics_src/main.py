import uvicorn
import logging
import datetime
import uuid
import sys
import subprocess
import threading
import asyncio
import json
import os
from fastapi import FastAPI, BackgroundTasks, HTTPException, Query, Body, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from typing import List, Dict, Optional, Any
from utils.redis_client import redis_client

# Internal Imports
from core.simulation_manager import SimulationManager
from core.infra_manager import InfraManager
from models.interface import PredictionModelInterface
from utils.db_connector import get_db_session, TableRealtimeStatus, TableConflictResult, TableRunPlan, TableConflictResolutionAlternative, TableSimEvent, TableSimActionSetting, TableTrackStatic
from core.physics_engine import PhysicsEngine
from core.tg_service import tg_service

app = FastAPI(title="ETRI Train Micro-Simulation API", version="1.0.0")
logging.basicConfig(level=logging.INFO, format='%(message)s')

infra_mgr = InfraManager()
try:
    infra_mgr.load_from_db()
except Exception as e:
    logging.warning(f"Initial DB loading failed: {e}")

pred_model = PredictionModelInterface(use_dummy=True)
sim_mgr = SimulationManager(infra_mgr, pred_model)
active_publishers: Dict[str, subprocess.Popen] = {}

# --- WebSocket & Redis Pub/Sub Setup ---
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
    async def broadcast(self, message: str):
        for connection in self.active_connections:
            try:
                await connection.send_text(message)
            except:
                pass

ws_manager = ConnectionManager()

def enrich_path_data(raw_entries, train_states):
    """
    Enrich raw entries with distance and speed using Sliding Window + EMA.
    raw_entries: List of dicts with keys: trainNo, trackId, timestamp
    train_states: Dictionary to persist state
    Returns: Dict { trainNo: [point, ...] }
    """
    updates = {}
    missing_track_count = 0
    
    for entry in raw_entries:
        trn = entry['trainNo']
        block_id = entry['trackId']
        ts = entry['timestamp']
        curr_time = datetime.datetime.fromtimestamp(ts)
        
        # Initialize state
        if trn not in train_states:
            # Try to fetch static route map for absolute positioning
            route_map = {}
            try:
                # Assuming route data is keyed by the original data date "2025-03-06"
                # Even though stream time is shifted to today.
                route_key = f"route:{trn}:2025-03-06"
                route_blocks = redis_client.client.zrange(route_key, 0, -1)
                if route_blocks:
                   r_accum = 0.0
                   for b_id in route_blocks:
                       route_map[b_id] = r_accum
                       t_info = infra_mgr.get_track(b_id)
                       r_accum += (t_info.track_circuit_length_m / 1000.0) if t_info else 0.2
            except Exception as e:
                logging.warning(f"Failed to load route map for {trn}: {e}")

            # NEW: Initialize TG Calibration Service for this train
            tg_service.infra_mgr = infra_manager
            calibrated_route_map = tg_service.get_calibrated_route_map(route_blocks if 'route_blocks' in locals() else [])

            train_states[trn] = {
                "accumulated_dist": 0.0,
                "last_speed": 0.0,
                "last_block_id": None,
                "last_dist": -1.0,  # Track monotonic distance
                "history": [], # List of (time_obj, dist_val)
                "route_map": validated_route_blocks if 'validated_route_blocks' in locals() else {}, # Fallback to original logic if needed
                "calibrated_route_map": calibrated_route_map # Better physical coords
            }
            
        state = train_states[trn]
        
        # Determine current distance
        # Priority 1: Calibrated distance from TG Service (Anchor-based)
        # Priority 2: Absolute distance from predefined Route
        # Priority 3: Relative accumulation (Fallback)
        if block_id in state["calibrated_route_map"]:
            curr_dist = state["calibrated_route_map"][block_id]
        elif block_id in state["route_map"]:
            curr_dist = state["route_map"][block_id]
        else:
            # Fallback Logic
            track = infra_mgr.get_track(block_id)
            if track:
                 track_len = track.track_circuit_length_m / 1000.0
            else:
                 missing_track_count += 1
                 track_len = 0.2 # Default 200m
                 
            # Only accumulate if block changed
            if block_id != state["last_block_id"]:
                state["accumulated_dist"] += track_len
                
            curr_dist = state["accumulated_dist"]

        state["last_block_id"] = block_id
        
        # PREVENT V-SHAPE ANOMALY: Only allow distance to stay same or increase
        if curr_dist < state["last_dist"]:
            continue
        state["last_dist"] = curr_dist
        
        # Update History (Sliding Window of size 5)
        # We store (time, distance)
        state["history"].append((curr_time, curr_dist))
        if len(state["history"]) > 5:
            state["history"].pop(0)
            
        # Calculate Speed over Window
        raw_speed = 0.0
        if len(state["history"]) >= 2:
            start_point = state["history"][0]
            end_point = state["history"][-1]
            
            total_dist = end_point[1] - start_point[1]
            total_time = (end_point[0] - start_point[0]).total_seconds()
            
            if total_time > 0:
                raw_speed = (total_dist * 3600) / total_time
                if raw_speed > 300: raw_speed = state["last_speed"]
        
        # EMA Smoothing
        alpha = 0.5 
        smoothed_speed = (alpha * raw_speed) + ((1 - alpha) * state["last_speed"])
        
        # Low Speed Threshold (Clamp to 0 for stops)
        if smoothed_speed < 5.0:
            smoothed_speed = 0.0
        
        # Refined Driving Mode Logic (matching REAL_DATA_TEST)
        accel = 0.0
        if len(state["history"]) >= 2:
            t_diff = (state["history"][-1][0] - state["history"][-2][0]).total_seconds()
            if t_diff > 0:
                accel = (smoothed_speed - state["last_speed"]) / t_diff
        
        # Fetch speed limit for Limit mode
        speed_limit = track.speed_limit_kmh if track else 300.0
        
        if smoothed_speed >= (speed_limit - 5.0):
            mode = "limit"
        elif accel > 0.1:  # Sensitive to any increase
            mode = "powering"
        elif accel < -1.0:  # Significant deceleration
            mode = "braking"
        elif accel < -0.1:  # Natural deceleration or light braking
            mode = "coasting"
        else:  # Near-zero acceleration
            mode = "cruising"
            
        # Store point
        point = {
            "time": curr_time.isoformat(),
            "distance": round(curr_dist, 3),
            "speed": round(smoothed_speed, 1),
            "mode": mode,
            "blockId": block_id
        }
        
        if trn not in updates: updates[trn] = []
        updates[trn].append(point)
        
        # Update last speed for next EMA
        state["last_speed"] = smoothed_speed
        
    if missing_track_count > 0:
        logging.warning(f"Process Chunk: {missing_track_count} tracks not found in infra_mgr (used default 0.2km)")
        
    # NEW: Apply Split-Dwell / Station Stop refinement
    for trn in updates:
        updates[trn] = tg_service.process_split_dwell(trn, updates[trn])

    return updates

def process_redis_chunk(chunk_data, train_states):
    return enrich_path_data(chunk_data, train_states)

def redis_listener(loop):
    """Thread function to listen to Redis and broadcast to WebSockets"""
    import redis
    import os
    host = os.getenv("REDIS_HOST", "localhost")
    port = int(os.getenv("REDIS_PORT", 6379))
    r = redis.Redis(host=host, port=port, decode_responses=True)
    p = r.pubsub()
    p.subscribe("tms:simulation:data")
    logging.info(">>> Redis Subscriber Started on channel: tms:simulation:data")
    
    train_states = {} # Persist state across chunks
    
    for message in p.listen():
        if message['type'] == 'message':
            try:
                payload = json.loads(message['data'])
                logging.info(f">>> Redis message received: type={payload.get('type')}")
                
                if payload.get("type") == "chunk":
                    # Process and enrich
                    logging.info(f">>> Processing chunk with {len(payload.get('data', []))} records")
                    enriched_updates = process_redis_chunk(payload['data'], train_states)
                    logging.info(f">>> Enriched updates for {len(enriched_updates)} trains")
                    
                    # Broadcast enriched updates
                    final_msg = json.dumps({
                        "type": "update",
                        "updates": enriched_updates
                    })
                    
                    asyncio.run_coroutine_threadsafe(
                        ws_manager.broadcast(final_msg),
                        loop
                    )
                    logging.info(f">>> Broadcasted update to {len(ws_manager.active_connections)} WebSocket clients")
                elif payload.get("type") == "complete":
                     # Notify completion
                     logging.info(">>> Broadcasting completion message")
                     asyncio.run_coroutine_threadsafe(
                        ws_manager.broadcast(json.dumps({"type": "complete"})), 
                        loop
                    )
            except Exception as e:
                logging.error(f"Error processing redis message: {e}", exc_info=True)

@app.on_event("startup")
async def startup_event():
    # Start Redis Listener in background thread
    loop = asyncio.get_running_loop()
    threading.Thread(target=redis_listener, args=(loop,), daemon=True).start()

@app.websocket("/ws/simulation")
async def websocket_endpoint(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            # Keep alive or wait for client messages (optional beat)
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)


# --- AI & TMS Response Models (Existing) ---
class SimulationResponse(BaseModel): simulationMasterId: str
class HistoryResponse(BaseModel): simulationMasterIds: List[str]
class PredictedPosition(BaseModel): directionCode: str; trainSpeed: float; trackCircuitNumber: str; timestamp: str
class TrainPositionResponse(BaseModel): predictedPositions: List[PredictedPosition]
class AdjacentTrainResponse(BaseModel): precedingTrain: Optional[PredictedPosition] = None; followingTrain: Optional[PredictedPosition] = None
class ConflictInfo(BaseModel): conflictPerformanceId: str; conflictTypeCode: str; conflictOccurredAt: str; trainNumber: str; precedingTrainNumber: Optional[str] = None; followingTrainNumber: Optional[str] = None; conflictSection: str; conflictCause: str
class ConflictResponse(BaseModel): conflicts: List[ConflictInfo]
class StationConflictResponse(BaseModel): stationConflicts: List[ConflictInfo]
class TrainScheduleItem(BaseModel): trainNumber: Optional[str] = None; stationCode: str; scheduledArrivalTime: Optional[str] = None; scheduledDepartureTime: Optional[str] = None; arrivalTime: Optional[str] = None; departureTime: Optional[str] = None
class TrainScheduleResponse(BaseModel): trainSchedule: List[TrainScheduleItem]
class StationScheduleResponse(BaseModel): stationSchedules: List[TrainScheduleItem]
class AdjacentTrainScheduleResponse(BaseModel): precedingTrain: Optional[Dict] = None; followingTrain: Optional[Dict] = None
class SchedulePatternResponse(BaseModel): trainNumber: str; referenceSimulations: List[str]; schedulePattern: List[TrainScheduleItem]
class AlternativeInfo(BaseModel): alternativeId: str; evaluationScore: float; additionalConflictOccurred: bool; totalDelayHours: float; additionalCost: float; outputContent: str; solutionIterationCount: int
class AlternativeResponse(BaseModel): alternatives: List[AlternativeInfo]
class ConflictDetectionResponse(BaseModel): simulationMasterId: str; conflictList: List[ConflictInfo]
class ResolutionAlternative(BaseModel): alternativeId: str; evaluationScore: float; hasAdditionalConflicts: bool; totalDelayMinutes: float; additionalCost: float; description: str; iterationCount: int
class ResolutionSimulationResult(BaseModel): criterion: str; simulationMasterId: str; resolutionAlternatives: ResolutionAlternative
class ConflictResolutionResponse(BaseModel): resolutionSimulations: List[ResolutionSimulationResult]
class ViewerUrlResponse(BaseModel): viewerUrl: str
class OptimalScheduleResponse(BaseModel): optimalTrainSchedules: List[TrainScheduleItem]

# --- Policy Report Request Models (New) ---
class EventCreateRequest(BaseModel): accidentTypeCode: str; delayTypeCode: str; failureTypeCode: str; abnormalTypeCode: str; occurrencePosition: int; occurrenceTime: str; restrictionStart: str; restrictionEnd: str; trainNumber: str; delayHourCount: float
class EventCreateResponse(BaseModel): eventId: str
class ModelSelectionRequest(BaseModel): modelTypeCode: str
class PrimarySimExecuteRequest(BaseModel): simulationMasterId: str; scheduleId: str; eventId: str
class ScenarioInfo(BaseModel): simulationMasterId: str; scenarioType: str; reportUrl: str
class PrimarySimExecuteResponse(BaseModel): normalScenario: ScenarioInfo; emergencyScenario: ScenarioInfo
class ActionTypeDecisionRequest(BaseModel): simulationMasterId: str; executionId: str; eventInfoId: str; emergencySituationEndCode: str; actionMeasureCode: str
class ActionTypeDecisionResponse(BaseModel): actionModuleSettingId: str
class PathSearchConfigRequest(BaseModel): simulationMasterId: str; executionId: str; eventInfoId: str; actionModuleSettingId: str; pathExplorationModuleName: str
class PathSearchConfigResponse(BaseModel): pathExplorationModuleSettingId: str
class EmergencyScheduleCreateRequest(BaseModel): simulationMasterId: str; executionId: str; eventInfoId: str; actionModuleSettingId: str
class EmergencyScheduleCreateResponse(BaseModel): emergencyScheduleSettingId: str; scheduleId: str; trainScheduleCount: int
class SecondSimRunRequest(BaseModel): scheduleId: str; eventInfoId: str
class PolicyReportResponse(BaseModel): policyReportUrl: str
class PhysicsProfileRequest(
    BaseModel
):
    current_distance: float
    target_distance: float
    target_time_seconds: float
    max_speed_kmh: Optional[float] = 300.0
    atrac_kmh: Optional[float] = 3.5
    dcc_kmh: Optional[float] = 2.5

# --- Path Smoothing Utility ---
def smooth_trajectory(points, is_downward=False, window=7):
    """
    Applies a moving average to distance values to remove zigzag jitter.
    Preserves monotonicity based on train direction.
    """
    if len(points) < window: return points
    
    dists = [p['distance'] for p in points]
    # Simple Moving Average
    smoothed_dists = []
    for i in range(len(dists)):
        start = max(0, i - window // 2)
        end = min(len(dists), i + window // 2 + 1)
        chunk = dists[start:end]
        smoothed_dists.append(sum(chunk) / len(chunk))
        
    # Re-apply monotonicity and round
    result = []
    last_d = -999.0
    for i, p in enumerate(points):
        d = smoothed_dists[i]
        if last_d != -999.0:
            if not is_downward:
                if d < last_d: d = last_d
            else:
                if d > last_d: d = last_d
        
        new_p = p.copy()
        new_p['distance'] = round(d, 3)
        result.append(new_p)
        last_d = d
    return result

# --- 2.1 ~ 2.6 AI Service Endpoints ---
@app.get("/api/simulation/{sim_id}/results")
async def get_simulation_results(sim_id: str):
    if sim_id not in sim_mgr.active_simulations:
        raise HTTPException(status_code=404, detail="Simulation not found")
    
    sim_context = sim_mgr.active_simulations[sim_id]

    # Check if this is a Playback or Streaming Mode simulation
    if sim_context.get("schedule_id") in ["REAL_DATA_TEST", "REAL_DATA_STREAM", "REAL_DATA_CONFLICT_TEST", "SCHEDULE_AND_PERFORM_DATA", "DASHBOARD_SAMPLE_3_TRAINS", "DASHBOARD_SAMPLE_10_TRAINS"]:
        # Direct File Parsing implementation (no intermediate pipelines/Redis)
        from core.file_parser import get_file_parser_instance, reset_file_parser_instance
        
        # Optimization: Only process relevant trains for the dashboard scenario
        targets = None
        include_ai = False
        if sim_context.get("schedule_id") == "DASHBOARD_SAMPLE_3_TRAINS":
            targets = ["A0001", "A0002", "A0003"]
            include_ai = True
        elif sim_context.get("schedule_id") == "DASHBOARD_SAMPLE_10_TRAINS":
            targets = ['A0002', 'A0010', 'A0020', 'A0102', 'A0120', 'A0001', 'A0011', 'A0023', 'A0205', 'A0235']
            include_ai = True
            
        # Reset instance to reflect code/data changes
        reset_file_parser_instance()
        parser = get_file_parser_instance(target_trains=targets, include_ai=include_ai)
        payload = parser.get_simulation_payload()
        
        # Override sim_id context and status
        payload["simulationMasterId"] = sim_id
        payload["status"] = sim_context.get("status", "COMPLETED")
        
        # Override station layout with exact distances calculated from schedule node positions
        # Standard Downward Train A0001 defines the distance graph layout.
        layout = parser.get_station_layout("A0001")
        if layout:
            payload["stationLayout"] = layout
            
        return payload

    db = get_db_session()
    try:
        # 1. Fetch all status records for this simulation
        perf_data = db.query(TableRealtimeStatus).filter(TableRealtimeStatus.run_id == sim_id).order_by(TableRealtimeStatus.enter_time_current_circuit).all()
        
        # 2. (Removed direct DB query for tracks, using infra_mgr instead)
        
        # 3. Group by train and construct paths
        trains_map = {}
        for p in perf_data:
            if p.train_no not in trains_map:
                trains_map[p.train_no] = {
                    "id": p.train_no,
                    "trainNo": p.train_no,
                    "predictedPath": [],
                    "plannedPath": [], # Placeholder
                    "hasConflict": False
                }
            
            # Simple cumulative distance calculation
            prev_dist = trains_map[p.train_no]["predictedPath"][-1]["distance"] if trains_map[p.train_no]["predictedPath"] else 0.0
            
            # Use infra_mgr to get track length (supports Redis topology)
            track_info = infra_mgr.get_track(p.current_circuit_id)
            track_len = track_info.track_circuit_length_m / 1000.0 if track_info else 0.1 # Default 0.1km if missed
            
            trains_map[p.train_no]["predictedPath"].append({
                "time": p.enter_time_current_circuit.isoformat(),
                "distance": round(prev_dist + track_len, 3),
                "speed": p.speed_mps * 3.6,
                "mode": "cruising"
            })
            
            # (Duplicate path removed to prevent double curve rendering)
            trains_map[p.train_no]["plannedPath"] = []

        # 4. Fetch conflicts
        conflicts_data = db.query(TableConflictResult).filter(TableConflictResult.simulation_master_id == sim_id).all()
        conflicts = [{
            "id": f"CF_{c.conflict_id}",
            "type": "headway",
            "severity": "high",
            "trainIds": [c.train_no_a, c.train_no_b],
            "distance": 0.0, # Need location mapping
            "time": c.occurred_at.isoformat(),
            "description": c.cause_description
        } for c in conflicts_data]

        return {
            "simulationMasterId": sim_id,
            "status": sim_context.get("status"),
            "trains": list(trains_map.values()),
            "conflicts": conflicts
        }
    finally:
        db.close()

@app.post("/api/simulation/{mode}/execute")
async def execute_simulation(mode: str, scheduleId: str, background_tasks: BackgroundTasks, startTime: Optional[float] = None):
    date_suffix = "2025-03-06"
    if scheduleId == "REAL_DATA_TEST":
        sim_id = f"REAL_PLAYBACK_{str(uuid.uuid4())[:8]}"
    elif scheduleId == "REAL_DATA_STREAM":
        sim_id = f"REAL_STREAM_{str(uuid.uuid4())[:8]}"
    elif scheduleId == "REAL_DATA_CONFLICT_TEST":
        sim_id = f"REAL_CONFLICT_{str(uuid.uuid4())[:8]}"
        date_suffix = "2025-03-06-small"
    elif scheduleId == "SCHEDULE_AND_PERFORM_DATA":
        sim_id = f"REAL_COMPARE_{str(uuid.uuid4())[:8]}"
        date_suffix = "2025-03-06-comp"
    elif scheduleId == "DASHBOARD_SAMPLE_3_TRAINS":
        sim_id = f"REAL_SAMPLE_{str(uuid.uuid4())[:8]}"
        date_suffix = "2025-03-06"
    elif scheduleId == "DASHBOARD_SAMPLE_10_TRAINS":
        sim_id = f"REAL_SAMPLE_10_{str(uuid.uuid4())[:8]}"
        date_suffix = "2025-03-06"
    else:
        sim_id = str(uuid.uuid4())
    
    sim_master_id = sim_mgr.create_simulation(mode, scheduleId, custom_id=sim_id, date_suffix=date_suffix)
    
    if scheduleId == "REAL_DATA_STREAM":
        # Data Playback/Streaming Mode: Skip simulation engine, just mark as COMPLETED
        logging.info(f"Started Data {scheduleId} Mode for {sim_master_id}")
        sim_mgr.active_simulations[sim_master_id]["status"] = "COMPLETED"
        
        # ONLY spawn publisher for STREAM mode
        if scheduleId == "REAL_DATA_STREAM":
            # Cleanup existing publishers to prevent data collision
            for pid, proc in list(active_publishers.items()):
                try:
                    logging.info(f"Killing previous publisher {pid} to start new stream")
                    proc.terminate()
                    proc.wait(timeout=1)
                except Exception as e:
                    logging.warning(f"Failed to gracefully kill {pid}: {e}")
                    proc.kill()
                finally:
                    if pid in active_publishers:
                         del active_publishers[pid]

            # Trigger Mock Publisher Script
            publisher_script = "/app/scripts/mock_publisher.py" # Docker path
            if not os.path.exists(publisher_script):
                 publisher_script = "scripts/mock_publisher.py"
                 
            # Use sys.executable -u for unbuffered logs
            cmd = [sys.executable, "-u", publisher_script]
            if startTime is not None:
                 cmd.extend(["--start_time", str(startTime)])
                 cmd.extend(["--duration", "7200"]) # 2 hours
            
            logging.info(f"Spawning Publisher: {' '.join(cmd)}")
            proc = subprocess.Popen(cmd)
            active_publishers[sim_master_id] = proc
    elif startTime is not None:
        background_tasks.add_task(sim_mgr.initialize_from_snapshot, sim_master_id, startTime, date_suffix)
    else:
        background_tasks.add_task(sim_mgr.start_from_schedule, sim_id)
        
    return {"simulationMasterId": sim_id}

@app.post("/api/simulation/{simId}/stop")
async def stop_simulation(simId: str):
    # Check for active publisher processes
    if simId in active_publishers:
        proc = active_publishers.pop(simId)
        try:
            logging.info(f"Terminating publisher for simulation {simId}")
            proc.terminate()
            proc.wait(timeout=5)
        except Exception as e:
            logging.error(f"Error stopping publisher: {e}")
            if proc.poll() is None:
                proc.kill()
        return {"status": "STOPPED", "message": "Publisher terminated"}
    
    # Handle normal simulation manager stop logic
    if simId in sim_mgr.active_simulations:
        sim_mgr.active_simulations[simId]["status"] = "STOPPED"
        return {"status": "STOPPED", "message": "Simulation marked as stopped"}
    
    return {"status": "NOT_FOUND", "message": "No active simulation found with this ID"}

@app.get("/api/infrastructure")
async def get_infrastructure():
    """선로 정적 정보(속도 제한, 구배) 반환"""
    # 1. 속도 제한 세그먼트 추출
    speed_limits = []
    curr_dist = 0.0
    
    # Simple strategy: iterate through tracks in a standard order (by ID or sequence)
    # For a more robust approach, we should follow a specific route, 
    # but for overall infra view, we provide all tracks' limits.
    # Here we just return the segments loaded in infra_mgr.
    
    # Note: Currently infra_mgr doesn't store distance, only length.
    # We would need to traverse a primary route to get distance-based segments.
    # For now, let's provide segments for the A0002/A0120 route which is the focus.
    
    # Let's use the same logic as playback mode to generate a sequence
    # For MVP: Return the global stats
    # For demonstration/accuracy, let's use the master route A0120 to provide the data
    # as it's the 148km baseline the user is looking at.
    sim_date = "2025-03-06"
    test_trn = "A0120"
    
    results = {
        "speedLimits": [],
        "gradients": [],
        "curves": []
    }
    
    route_key = f"route:{test_trn}:{sim_date}"
    route_blocks = redis_client.client.zrange(route_key, 0, -1)
    
    if route_blocks:
        cum_dist = 0.0
        for block_id in route_blocks:
            track = infra_mgr.get_track(block_id)
            if not track: continue
            
            length_km = track.track_circuit_length_m / 1000.0
            
            results["speedLimits"].append({
                "startDistance": round(cum_dist, 3),
                "endDistance": round(cum_dist + length_km, 3),
                "limit": track.speed_limit_kmh,
                "reason": "track"
            })
            
            results["gradients"].append({
                "startDistance": round(cum_dist, 3),
                "endDistance": round(cum_dist + length_km, 3),
                "gradient": track.track_circuit_gradient_permille
            })
            
            cum_dist += length_km
            
    return results

@app.get("/api/simulation/actual-history")
async def get_actual_history(date: str = "2025-03-06", trainNo: Optional[str] = None):
    """Redis에서 파싱된 실적 데이터를 조회하여 시각화용으로 반환"""
    from utils.redis_client import redis_client
    
    results = []
    train_nos = [trainNo] if trainNo else redis_client.smembers(f"actual_trains:{date}")

    # tg_service에 infra_mgr이 설정되었는지 확인
    tg_service.infra_mgr = infra_mgr

    for trn in train_nos:
        # 1. 보정된 거리 맵 생성을 위해 전체 경로 조회
        route_key = f"route:{trn}:{date}"
        route_blocks = redis_client.client.zrange(route_key, 0, -1)
        calibrated_route_map = tg_service.get_calibrated_route_map(route_blocks)

        # 2. 실적 로그 조회
        logs = redis_client.zrange(f"actual_occupy:{trn}:{date}", 0, -1, withscores=True)
        path = []
        
        # Fallback용 누적 거리
        accumulated_dist = 0.0
        last_block_id = None

        for block_id, ts in logs:
            # 3. 보정된 거리 사용
            if block_id in calibrated_route_map:
                curr_dist = calibrated_route_map[block_id]
            else:
                # Fallback: calibrated_route_map에 없는 경우, 단순 누적
                track = infra_mgr.get_track(block_id)
                track_len = track.track_circuit_length_m / 1000.0 if track else 0.2
                if block_id != last_block_id:
                    accumulated_dist += track_len
                curr_dist = accumulated_dist
                last_block_id = block_id
            
            path.append({
                "time": datetime.datetime.fromtimestamp(ts).isoformat(),
                "blockId": block_id,
                "distance": round(curr_dist, 3)
            })
        
        if path:
            results.append({
                "trainNo": trn,
                "actualPath": path
            })
            
    return {"date": date, "trains": results}



@app.get("/api/simulation/{mode}/history", response_model=HistoryResponse)
async def get_simulation_history(mode: str):
    ids = [k for k, v in sim_mgr.active_simulations.items() if v["mode"] == mode]; return {"simulationMasterIds": ids}

@app.get("/api/prediction/{mode}/train-position", response_model=TrainPositionResponse)
async def get_train_position(mode: str, simulationMasterId: str, trainNumber: str):
    db = get_db_session()
    try:
        results = db.query(TableRealtimeStatus).filter(TableRealtimeStatus.run_id == simulationMasterId, TableRealtimeStatus.train_no == trainNumber).all()
        return {"predictedPositions": [PredictedPosition(directionCode="UP", trainSpeed=round(r.speed_mps * 3.6, 2), trackCircuitNumber=r.current_circuit_id, timestamp=r.timestamp.strftime("%Y-%m-%d %H:%M:%S")) for r in results]}
    finally: db.close()

# (기타 AI API 생략 - 기존과 동일)

# --- 3.1 ~ 3.3 TMS Service Endpoints ---
@app.post("/api/tms/conflict/{mode}-detection", response_model=ConflictDetectionResponse)
async def detect_tms_conflict(mode: str, scheduleId: str):
    sim_id = sim_mgr.create_simulation(mode, scheduleId); return {"simulationMasterId": sim_id, "conflictList": []}

# --- 3.4 Policy Report Step 1~8 Endpoints ---

@app.post("/api/microsim/event", response_model=EventCreateResponse)
async def create_microsim_event(req: EventCreateRequest):
    event_id = str(uuid.uuid4())
    db = get_db_session()
    try:
        new_event = TableSimEvent(event_id=event_id, accident_type_code=req.accidentTypeCode, occurrence_position=req.occurrencePosition, train_no=req.trainNumber)
        db.add(new_event); db.commit(); return {"eventId": event_id}
    finally: db.close()

@app.post("/api/microsim/model/selection", response_model=SimulationResponse)
async def select_microsim_model(req: ModelSelectionRequest):
    sim_id = str(uuid.uuid4()); return {"simulationMasterId": sim_id}

@app.post("/api/microsim/simulation/execute/primary", response_model=PrimarySimExecuteResponse)
async def execute_primary_simulation(req: PrimarySimExecuteRequest):
    return {
        "normalScenario": {"simulationMasterId": "NORM_"+req.simulationMasterId, "scenarioType": "정상", "reportUrl": "http://report/norm"},
        "emergencyScenario": {"simulationMasterId": "EMG_"+req.simulationMasterId, "scenarioType": "비상", "reportUrl": "http://report/emg"}
    }

@app.post("/api/microsim/decision/action-type", response_model=ActionTypeDecisionResponse)
async def decide_action_type(req: ActionTypeDecisionRequest):
    return {"actionModuleSettingId": "ACT_SET_"+str(uuid.uuid4())[:8]}

@app.post("/api/microsim/path/search/config", response_model=PathSearchConfigResponse)
async def config_path_search(req: PathSearchConfigRequest):
    return {"pathExplorationModuleSettingId": "PATH_SET_"+str(uuid.uuid4())[:8]}

@app.post("/api/microsim/emergency-schedule/create", response_model=EmergencyScheduleCreateResponse)
async def create_emergency_schedule(req: EmergencyScheduleCreateRequest):
    return {"emergencyScheduleSettingId": "EMG_SCH_SET", "scheduleId": "EMG_SCH_001", "trainScheduleCount": 125}

@app.post("/api/microsim/simulation/run-second", response_model=SimulationResponse)
async def run_second_simulation(req: SecondSimRunRequest):
    return {"simulationMasterId": "SIM_SECOND_"+str(uuid.uuid4())[:8]}

@app.get("/api/microsim/simulation/policy-report", response_model=PolicyReportResponse)
async def get_policy_report():
    return {"policyReportUrl": "http://viewer.etri.re.kr/policy/report/final"}

@app.get("/api/physics/profile")
async def get_physics_profile(
    current_distance: float = Query(..., description="Current position in meters"),
    target_distance: float = Query(..., description="Target position in meters"),
    target_time: float = Query(..., description="Target time limit in seconds"),
    max_speed: float = Query(300.0, description="Max speed km/h"),
    atrac: float = Query(3.5, description="Acceleration km/h/s"),
    dcc: float = Query(2.5, description="Deceleration km/h/s")
):
    try:
        engine = PhysicsEngine(atrac_kmh=atrac, dcc_kmh=dcc, max_speed_kmh=max_speed)
        distance_to_go = abs(target_distance - current_distance)
        if distance_to_go < 0.1:
             return {"status": "success", "profile": {"times": [], "positions": [], "speeds": []}}
            
        profile = engine.calculate_profile(S_meters=distance_to_go, T_seconds=target_time)
        return {"status": "success", "profile": profile}
    except Exception as e:
        import traceback
        logging.error(f"Physics engine error: {e}\n{traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
