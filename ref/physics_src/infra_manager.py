from typing import Dict, List, Optional
import logging
from entities.infra import TrackCircuit, TrackState, Signal, SignalState, Switch, SwitchDirection, ZoneType
from utils.db_connector import get_db_session, TableTrackStatic

class InfraManager:
    def __init__(self):
        self.tracks: Dict[str, TrackCircuit] = {}
        self.signals: Dict[str, Signal] = {}
        self.switches: Dict[str, Switch] = {}

    def load_from_db(self):
        """DB 로딩 및 Redis 연동 확장"""
        self._load_from_mysql()
        # Redis 데이터가 있으면 병합/덮어쓰기 (Real-time Topology)
        try:
            self._load_from_redis()
        except Exception as e:
            logging.warning(f"Redis infra loading skipped or failed: {e}")

    def _load_from_mysql(self):
        """MySQL로부터 정적 선로 정보 로드"""
        try:
            db = get_db_session()
            db_tracks = db.query(TableTrackStatic).all()
            if db_tracks:
                for dt in db_tracks:
                    track = TrackCircuit(
                        track_circuit_id=dt.track_circuit_id,
                        track_circuit_length_m=dt.track_circuit_length_m,
                        track_circuit_gradient_permille=dt.track_circuit_gradient_permille,
                        curve_radius_m=dt.curve_radius_m,
                        speed_limit_kmh=dt.speed_limit_kmh,
                        zone_type=ZoneType(dt.zone_type),
                        connected_next_circuit_ids=dt.connected_next_circuit_ids or [],
                        connected_prev_circuit_ids=dt.connected_prev_circuit_ids or []
                    )
                    self.add_track(track)
                logging.info(f"Loaded {len(self.tracks)} tracks from MySQL.")
            db.close()
        except Exception as e:
            logging.warning(f"MySQL loading failed ({e}).")

    def _load_from_redis(self):
        """Redis (DB 2) 로부터 궤도회로 및 인접 그래프 정보 로드"""
        from utils.redis_client import redis_client
        block_keys = redis_client.client.keys("block:*")
        if not block_keys:
            return

        for key in block_keys:
            block_id = key.split(":")[-1]
            data = redis_client.hgetall(key)
            adj = redis_client.hgetall(f"adj_dir:{block_id}")
            
            # Redis 데이터를 기반으로 TrackCircuit 생성 또는 갱신
            next_ids = adj.get("right", "").split(",") if adj.get("right") else []
            prev_ids = adj.get("left", "").split(",") if adj.get("left") else []
            
            track = TrackCircuit(
                track_circuit_id=block_id,
                track_circuit_length_m=float(data.get("length_m", 0)),
                track_circuit_gradient_permille=0.0, # Redis에는 구배 정보 없음
                curve_radius_m=0.0, # Redis에는 곡률 정보 없음
                speed_limit_kmh=300.0, # 기본값
                zone_type=ZoneType.NORMAL,
                connected_next_circuit_ids=[i for i in next_ids if i],
                connected_prev_circuit_ids=[i for i in prev_ids if i]
            )
            self.add_track(track)
        
        logging.info(f"Loaded/Merged {len(block_keys)} tracks from Redis topology.")


    def _load_mock_data(self):
        """테스트를 위한 하드코딩된 선로 데이터 로드"""
        mock_tracks = [
            TrackCircuit("TRK_001", 100.0, 2.0, 0.0, 300.0, ZoneType.NORMAL, ["TRK_002"]),
            TrackCircuit("TRK_002", 150.0, -1.5, 500.0, 250.0, ZoneType.NORMAL, ["TRK_003"]),
            TrackCircuit("TRK_003", 120.0, 0.0, 0.0, 300.0, ZoneType.NORMAL, [])
        ]
        for t in mock_tracks:
            self.add_track(t)
        logging.info("Mock data loaded: TRK_001 -> TRK_002 -> TRK_003")

    def add_track(self, track: TrackCircuit):
        self.tracks[track.track_circuit_id] = track

    def get_track(self, track_id: str) -> Optional[TrackCircuit]:
        return self.tracks.get(track_id)

    def get_next_track(self, current_track_id: str, train_no: str, date_str: str = "2025-03-06") -> Optional[str]:
        """Redis의 route 정보를 우선적으로 사용하여 다음 궤도 결정"""
        from utils.redis_client import redis_client
        
        # 1. Redis에서 해당 열차의 경로 순서 조회
        route_key = f"route:{train_no}:{date_str}"
        current_score = redis_client.client.zscore(route_key, current_track_id)
        
        if current_score is not None:
            # 다음 점수(순서)를 가진 궤도 조회
            next_blocks = redis_client.client.zrangebyscore(route_key, current_score + 1, current_score + 1)
            if next_blocks:
                return next_blocks[0]

        # 2. Fallback: 정적 연결 정보 사용
        track = self.get_track(current_track_id)
        if not track or not track.connected_next_circuit_ids:
            return None
        return track.connected_next_circuit_ids[0]


    def can_proceed(self, track_id: str) -> bool:
        track = self.get_track(track_id)
        if not track: return False
        return track.state == TrackState.RELEASE

    def get_route_stations(self, train_no: str = "A0120", date_str: str = "2025-03-06") -> List[Dict]:
        """
        Get station layout with coordinate transformation for standard alignment.
        Snaps to: Daejeon(0.0) -> Osong(35.1) -> CheonanAsan(63.9) -> Gwangmyeong(137.9)
        """
        from utils.redis_client import redis_client
        
        route_key = f"route:{train_no}:{date_str}"
        blocks = redis_client.client.zrange(route_key, 0, -1)
        
        if not blocks:
            logging.warning(f"No route found for {train_no}")
            return []
            
        station_map = []
        accumulated_dist = 0.0
        last_station_name = None
        
        # Direction Detection (Odd=Up/Sang, Even=Down/Haeng)
        trn_digit_str = "".join([c for c in train_no if c.isdigit()])
        is_downward = int(trn_digit_str) % 2 == 0 if trn_digit_str else False

        for block_id in blocks:
            # 1. Get Block Info
            block_key = f"block:{block_id}"
            block_data = redis_client.client.hgetall(block_key)
            
            length = float(block_data.get("length_m", 0) or 0) / 1000.0 # to km
            st_name = block_data.get("station_name")
            st_id = block_data.get("station_id")
            
            # transform distance based on segment with Direction Awareness
            if is_downward:
                abs_raw = 137.8 - accumulated_dist
            else:
                abs_raw = 0.5 + accumulated_dist
                
            aligned_dist = self.transform_distance(abs_raw)

            # 2. Check for Station
            if st_name and st_name != "None" and st_name != last_station_name:
                if not st_name.isdigit():
                    station_map.append({
                        "name": st_name,
                        "code": st_id if st_id else block_id,
                        "distance": round(aligned_dist, 3) 
                    })
                last_station_name = st_name
                
            accumulated_dist += length
            
        # Add END point
        station_map.append({
            "name": "END",
            "code": "END",
            "distance": round(self.transform_distance(accumulated_dist), 3)
        })
            
        return station_map

    def transform_distance(self, raw_dist: float) -> float:
        """
        Maps raw cumulative distance (from Daejeon) to Aligned Distance (Daejeon=0).
        Uses A0002 as the reliable raw reference for HSR backbone.
        Segments:
        1. Daejeon -> Osong: Raw [0.5, 33.8] -> Ideal [0.0, 35.1]
        2. Osong -> Cheonan: Raw [33.8, 62.3] -> Ideal [35.1, 63.9]
        3. Cheonan -> Gwangmyeong: Raw [62.3, 137.8] -> Ideal [63.9, 137.9]
        """
        # Raw Anchors (Based on A0002 analysis)
        R_DAEJEON = 0.5
        R_OSONG = 33.8
        R_CHEONAN = 62.3
        R_GWANGMYEONG = 137.8
        
        # Ideal Anchors (from station_dist.sh, relative to Daejeon)
        I_DAEJEON = 0.0
        I_OSONG = 35.1
        I_CHEONAN = 63.9
        I_GWANGMYEONG = 137.9
        
        if raw_dist <= R_DAEJEON:
            return I_DAEJEON
        elif raw_dist <= R_OSONG:
            # Segment 1: Daejeon -> Osong
            ratio = (raw_dist - R_DAEJEON) / (R_OSONG - R_DAEJEON)
            return I_DAEJEON + ratio * (I_OSONG - I_DAEJEON)
        elif raw_dist <= R_CHEONAN:
            # Segment 2: Osong -> Cheonan
            ratio = (raw_dist - R_OSONG) / (R_CHEONAN - R_OSONG)
            return I_OSONG + ratio * (I_CHEONAN - I_OSONG)
        elif raw_dist <= R_GWANGMYEONG:
            # Segment 3: Cheonan -> Gwangmyeong
            ratio = (raw_dist - R_CHEONAN) / (R_GWANGMYEONG - R_CHEONAN)
            return I_CHEONAN + ratio * (I_GWANGMYEONG - I_CHEONAN)
        else:
            # Extrapolation beyond Gwangmyeong
            ratio = (raw_dist - R_CHEONAN) / (R_GWANGMYEONG - R_CHEONAN)
            return I_CHEONAN + ratio * (I_GWANGMYEONG - I_CHEONAN)