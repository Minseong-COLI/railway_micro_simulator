import uuid
from typing import Dict, Optional
import logging
import datetime
from .event_manager import EventManager, EventNode, EventKind
from .simulator import Simulator
from .processor import EventProcessor
from utils.db_connector import get_db_session, TableRunPlan
from utils.redis_client import redis_client

class SimulationManager:
    def __init__(self, infra_manager, prediction_model):
        self.infra_mgr = infra_manager
        self.pred_model = prediction_model
        self.active_simulations: Dict[str, dict] = {}

    def execute(self, sim_id: str):
        if sim_id in self.active_simulations:
            context = self.active_simulations[sim_id]
            context["status"] = "RUNNING"
            try:
                # Limit specialized simulations for responsiveness
                max_t = None
                if context["engine"].current_time > 1000000:
                    max_t = context["engine"].current_time + 7200
                
                context["engine"].run(max_time=max_t)
                context["status"] = "COMPLETED"
                logging.info(f">>> Simulation {sim_id} completed successfully.")
            except Exception as e:
                logging.error(f">>> Simulation {sim_id} crashed: {e}")
                context["status"] = "FAILED"

    def create_simulation(self, mode: str, schedule_id: str, custom_id: Optional[str] = None, date_suffix: str = "2025-03-06") -> str:
        simulation_master_id = custom_id or str(uuid.uuid4())
        evt_mgr = EventManager()
        processor = EventProcessor(evt_mgr, self.infra_mgr, self.pred_model)
        simulator = Simulator(evt_mgr, processor)
        
        self.active_simulations[simulation_master_id] = {
            "mode": mode,
            "schedule_id": schedule_id,
            "date_suffix": date_suffix,
            "engine": simulator,
            "status": "READY"
        }
        return simulation_master_id


    def start_from_schedule(self, simulation_master_id: str, date_str: str = "2025-03-06"):
        context = self.active_simulations.get(simulation_master_id)
        if not context: return
        
        # 1. Redis에서 해당 일자의 전체 열차 목록 가져오기
        trains = redis_client.smembers(f"trains:{date_str}")
        if not trains:
            logging.warning(f"No trains found in Redis for {date_str}. Falling back to DB/Mock.")
            # 기존 DB/Mock 로직 (백업용)
            try:
                db = get_db_session()
                plan = db.query(TableRunPlan).filter(TableRunPlan.run_id == context["schedule_id"]).first()
                train_nos = [plan.train_no] if plan else ["MOCK_TRN_01"]
                db.close()
            except:
                train_nos = ["MOCK_TRN_01"]
        else:
            train_nos = list(trains)

        # 2. 각 열차별 첫 번째 궤도 조회 및 진입 이벤트 생성
        count = 0
        for trn in train_nos:
            route_key = f"route:{trn}:{date_str}"
            first_block = redis_client.client.zrange(route_key, 0, 0)
            
            if first_block:
                block_id = first_block[0]
                # Use beginning of day as Unix timestamp
                base_dt = datetime.datetime.strptime(date_str, "%Y-%m-%d")
                start_evt = EventNode(
                    time=base_dt.timestamp(),
                    kind=EventKind.TRAIN_ENTRY,
                    entity_id=block_id,
                    data={"train_no": trn, "run_id": simulation_master_id, "date": date_str}
                )
                context["engine"].evt_mgr.push(start_evt)
                context["engine"].current_time = base_dt.timestamp()
                count += 1

        logging.info(f">>> Started simulation {simulation_master_id} with {count} trains from Redis.")
        self.execute(simulation_master_id)


    def start_advanced_test(self, simulation_master_id: str):
        """[test_real_data_simulation.py] 고도화 로직을 메인 엔진에 통합"""
        context = self.active_simulations.get(simulation_master_id)
        if not context: return
        
        # 1. 강제 이벤트 주입 (열차진입: TRAIN_ENTRY)
        # Train 00003 enters Track 1 at T=0.0
        start_event = EventNode(
            time=0.0,
            kind=EventKind.TRAIN_ENTRY,
            entity_id="1", # Sync with track ID 1
            data={'train_no': '00003', 'run_id': simulation_master_id}
        )
        context["engine"].evt_mgr.push(start_event)
        
        logging.info(f">>> UI-Triggered Advanced Test Started (ID: {simulation_master_id})")
        self.execute(simulation_master_id)

    def initialize_from_snapshot(self, simulation_master_id: str, snapshot_time: float, date_suffix: str = "2025-03-06"):
        """Redis의 실적 데이터를 기반으로 특정 시점의 시뮬레이션 상태 초기화"""
        context = self.active_simulations.get(simulation_master_id)
        if not context: return

        # 1. 일자별 실적 열차 목록 조회
        train_nos = redis_client.smembers(f"actual_trains:{date_suffix}")
        
        base_dt = datetime.datetime.strptime(date_suffix, "%Y-%m-%d")
        # snapshot_time is seconds from midnight, convert to Unix
        actual_snapshot_time = base_dt.timestamp() + snapshot_time

        count = 0
        for trn in train_nos:
            # 2. 해당 시각(actual_snapshot_time) 이전의 가장 최근 점유 정보 조회
            recent_logs = redis_client.client.zrevrangebyscore(
                f"actual_occupy:{trn}:{date_suffix}", 
                actual_snapshot_time, 0, 
                start=0, num=1
            )
            
            if recent_logs:
                # recent_logs returned as list of (member, score) when withscores=True
                # But here we used start=0, num=1.
                # Let's ensure we get the score.
                # Standard zrevrangebyscore in redis-py returns list of items.
                # If we want scores, we must ask for them.
                # Re-querying with withscores=True is cleaner or just assume consistent data.
                # Ideally, we should use range with scores.
                
                # Correction: redis_client.client points to redis.Redis. 
                # zrevrangebyscore(name, max, min, start=None, num=None, withscores=False, score_cast_func=float)
                
                recent_logs_with_score = redis_client.client.zrevrangebyscore(
                    f"actual_occupy:{trn}:{date_suffix}", 
                    actual_snapshot_time, 0, 
                    start=0, num=1,
                    withscores=True
                )
                
                if recent_logs_with_score:
                    block_id = recent_logs_with_score[0][0]
                    entry_ts = recent_logs_with_score[0][1]
                    
                    elapsed = actual_snapshot_time - entry_ts
                    
                    # 3. 해당 위치에서 TRAIN_ENTRY 이벤트 생성 (elapsed 전달)
                    entry_evt = EventNode(
                        time=actual_snapshot_time,
                        kind=EventKind.TRAIN_ENTRY,
                        entity_id=block_id,
                        data={
                            'train_no': trn, 
                            'run_id': simulation_master_id,
                            'initial_elapsed': elapsed # Already occupied for this long
                        }
                    )
                    context["engine"].evt_mgr.push(entry_evt)
                    count += 1

        context["engine"].current_time = actual_snapshot_time
        logging.info(f">>> Initialized simulation {simulation_master_id} from snapshot at {actual_snapshot_time} ({count} trains)")
        self.execute(simulation_master_id)
