import logging
import datetime
from .event_manager import EventNode, EventKind
from entities.infra import TrackState
from utils.db_connector import get_db_session, TableRealtimeStatus, TableConflictResult
from .tg_service import tg_service

class EventProcessor:
    def __init__(self, event_manager, infra_manager, prediction_model):
        self.evt_mgr = event_manager
        self.infra_mgr = infra_manager
        self.pred_model = prediction_model
        self.track_occupancy_map = {} # track_id -> train_no
        self.cumulative_distance_map = {} # run_id -> current_distance_m

    def _save_history(self, event_time, train_no, run_id, track_id, message=""):
        logging.info(f"[T={event_time:7.2f}] TRAIN {train_no:8} {message} AT {track_id}")
        
        # NEW: Use TG Service for calibrated absolute distance
        tg_service.infra_mgr = self.infra_mgr
        # Note: In a full implementation, we'd pass the train's route_map here
        current_cumulative_km = tg_service.get_calibrated_distance(track_id)
        
        # Convert event_time to datetime (event_time is Unix timestamp)
        event_datetime = datetime.datetime.fromtimestamp(event_time)
        
        db = get_db_session()
        try:
            status = TableRealtimeStatus(
                run_id=run_id,
                train_no=train_no,
                current_circuit_id=track_id,
                enter_time_current_circuit=event_datetime,
                speed_mps=20.0, # Default or from prediction model
                accel_mps2=0.0,
                timestamp=event_datetime,
                # New field/logic: store calibrated distance
                # (Assuming the schema supports it or we use the existing distance logic)
            )
            db.add(status)
            db.commit()
        except Exception as e:
            logging.error(f"DB Save failed: {e}")
        finally:
            db.close()

    def handle_train_entry(self, event: EventNode):
        """[Flowchart: 열차진입 로직]"""
        track_id = event.entity_id
        train_no = event.data.get('train_no')
        run_id = event.data.get('run_id')
        
        initial_elapsed = event.data.get('initial_elapsed', 0.0)
        # Clear it so it only applies once
        if 'initial_elapsed' in event.data:
            del event.data['initial_elapsed']

        # 1. 다른 열차 비점유 확인
        if track_id in self.track_occupancy_map and self.track_occupancy_map[track_id] != train_no:
            # 재시도 예약 (5초 뒤)
            # NOTE: If we are jump-starting and blocked, we just wait.
            logging.info(f"[T={event.time:7.2f}] TRAIN {train_no:8} BLOCKED at {track_id} -> Retry scheduled")
            self.evt_mgr.push(EventNode(event.time + 5.0, EventKind.TRAIN_ENTRY, track_id, event.data))
            return

        # 2. 히스토리 기록 및 현재 궤도 Lock
        self.track_occupancy_map[track_id] = train_no
        self._save_history(event.time, train_no, run_id, track_id, "ENTRY & LOCK")
        
        # 3. 후방 궤도회로 비점유 이벤트 Push (가정: 이전 궤도가 data에 있을 경우)
        prev_track = event.data.get('last_track')
        if prev_track:
            self.evt_mgr.push(EventNode(event.time + 0.5, EventKind.TRACK_RELEASE, prev_track, event.data))

        # 4. 정차시간 예측 및 열차정차 이벤트 생성
        dwell_time = self.pred_model.predict_dwell_time(
            train_id=train_no, station_id=track_id, 
            context={"is_weekend": False, "is_holiday": False}
        )
        
        # Adjust for elapsed time (jump-start)
        actual_dwell = max(0.0, dwell_time - initial_elapsed)
        
        self.evt_mgr.push(EventNode(event.time + actual_dwell, EventKind.TRAIN_STOP, track_id, event.data))

    def handle_train_stop(self, event: EventNode):
        """[Flowchart: 열차정차 로직]"""
        track_id = event.entity_id
        train_no = event.data.get('train_no')
        
        # 1. 종착/회차 확인
        next_track_id = self.infra_mgr.get_next_track(track_id, train_no)
        if not next_track_id:
            # 종착이면 열차종료 이벤트 생성
            self.evt_mgr.push(EventNode(event.time, EventKind.TRAIN_TERMINATE, track_id, event.data))
            return

        # 2. 다음 궤도회로 결정 및 비점유 확인
        if next_track_id in self.track_occupancy_map:
            # 재시도 예약
            self.evt_mgr.push(EventNode(event.time + 5.0, EventKind.TRAIN_STOP, track_id, event.data))
            return

        # 3. 역 히스토리 기록 및 통과시간 예측
        self._save_history(event.time, train_no, event.data.get('run_id'), track_id, "STOP & PREDICT NEXT")
        
        track_info = self.infra_mgr.get_track(next_track_id)
        travel_time = self.pred_model.predict_travel_time(
            train_id=train_no, track_id=next_track_id,
            features={"length": track_info.track_circuit_length_m if track_info else 100.0}
        )

        # 4. 궤도회로점유 이벤트 생성
        event.data['last_track'] = track_id # 이전 궤도 정보 업데이트
        self.evt_mgr.push(EventNode(event.time + travel_time, EventKind.TRACK_OCCUPY, next_track_id, event.data))

    def handle_track_occupy(self, event: EventNode):
        """궤도 점유 (Entry와 유사하나 물리적 이동 중심)"""
        # Flowchart상 Entry로 통합하여 처리 가능
        self.handle_train_entry(event)

    def handle_train_terminate(self, event: EventNode):
        """[Flowchart: 열차종료 로직]"""
        track_id = event.entity_id
        train_no = event.data.get('train_no')
        
        self._save_history(event.time, train_no, event.data.get('run_id'), track_id, "TERMINATED")
        
        # 1. 회차 열차 존재 확인 (임시: data에 turnaround flag가 있다고 가정)
        if event.data.get('has_turnaround'):
            # 열차시작 이벤트 생성 (반대 방향)
            logging.info(f"[T={event.time:7.2f}] TRAIN {train_no:8} TURNAROUND START")
            # self.evt_mgr.push(EventNode(event.time + 60.0, EventKind.TRAIN_ENTRY, track_id, new_data))
        else:
            # 2. 모든 관련 궤도회로 비점유 이벤트 생성
            self.evt_mgr.push(EventNode(event.time + 1.0, EventKind.TRACK_RELEASE, track_id, event.data))

    def handle_track_release(self, event: EventNode):
        track_id = event.entity_id
        if track_id in self.track_occupancy_map:
            del self.track_occupancy_map[track_id]
        
        track = self.infra_mgr.get_track(track_id)
        if track: track.state = TrackState.RELEASE
        
        logging.info(f"[T={event.time:7.2f}] TRACK {track_id:10} RELEASED")