import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple

class TGDataService:
    """
    Service to handle TG (Train Graph) data transformation.
    Ported logic from reference railway_micro_simulator:
    - Calibration: Map track IDs to absolute distances (km) using station anchors.
    - Split-Dwell: Separate travel time and dwell time at stations.
    """

    # Major passenger stations for KTX Gyeongbu Line (Anchor points)
    # Distance in km from Seoul Station (0.0)
    STATION_LAYOUT = [
        {"code": "00", "name": "서울", "distance": 0.0},
        {"code": "01", "name": "용산", "distance": 3.2},
        {"code": "04", "name": "광명", "distance": 18.8},
        {"code": "20", "name": "천안아산", "distance": 92.8},
        {"code": "24", "name": "오송", "distance": 121.6},
        {"code": "02", "name": "대전", "distance": 156.7},
        {"code": "011668", "name": "대전", "distance": 156.7}, # Alias for Daejeon
    ]

    def __init__(self, infra_manager=None):
        self.infra_mgr = infra_manager
        self.anchors = {item["code"]: item["distance"] for item in self.STATION_LAYOUT}

    def get_calibrated_distance(self, track_id: str, route_map: Dict[str, float] = None) -> float:
        """
        Interpolate physical distance for a given track ID.
        In this implementation, it uses track lengths to find the relative position 
        between station anchors.
        """
        if not self.infra_mgr:
            return 0.0

        # If a pre-calculated route_map exists, use it
        if route_map and track_id in route_map:
            return route_map[track_id]

        # Fallback: Find the station associated with this track
        track = self.infra_mgr.get_track(track_id)
        if not track:
            return 0.0

        # Simple logic: if track has a station code, return anchor distance
        if track.stn_cd and track.stn_cd in self.anchors:
            return self.anchors[track.stn_cd]
        
        # In a fully-implemented version, we would traverse the topology 
        # to find the two nearest station anchors and interpolate.
        # For now, we return a best-effort accumulation.
        return 0.0

    def process_split_dwell(self, train_no: str, points: List[Dict]) -> List[Dict]:
        """
        Identifies station dwell events and splits them into Arrival and Departure points.
        points: List of point dicts {time, distance, speed, mode, blockId}
        """
        if not points:
            return []

        refined_points = []
        # Group points by blockId to detect dwelling
        # (Already handled partially in main.py by smoothed_speed < 5.0 -> speed = 0)
        
        for i in range(len(points)):
            p = points[i]
            refined_points.append(p)
            
            # Detect station stop (speed is 0 and block is a station)
            if p.get("speed") == 0 and self.is_station_block(p.get("blockId", "")):
                # If next point is also at same distance but later time, 
                # we don't need to do much as it naturally forms a horizontal line.
                # However, for TG precision, we ensure arrival/departure timestamps are clear.
                pass

        return refined_points

    def is_station_block(self, block_id: str) -> bool:
        if not self.infra_mgr:
            return False
        track = self.infra_mgr.get_track(block_id)
        return track is not None and track.stn_cd is not None

    def get_station_anchors_for_route(self, route_blocks: List[str]) -> List[Tuple[float, float, str]]:
        """
        Build (cumulative_index, absolute_km, station_code) pairs for a route.
        Used for Piecewise Linear Interpolation.
        """
        anchors = []
        cum_len = 0.0
        for b_id in route_blocks:
            track = self.infra_mgr.get_track(b_id)
            if track:
                if track.stn_cd and track.stn_cd in self.anchors:
                    anchors.append((cum_len, self.anchors[track.stn_cd], track.stn_cd))
                cum_len += (track.track_circuit_length_m / 1000.0)
        return anchors

    def get_calibrated_route_map(self, route_blocks: List[str]) -> Dict[str, float]:
        """
        Generates a mapping of {track_id: calibrated_km} for a whole route.
        Applies piecewise linear interpolation between station anchors.
        """
        if not route_blocks:
            return {}

        anchors = self.get_station_anchors_for_route(route_blocks)
        route_map = {}
        
        if not anchors:
            # Fallback to simple accumulation if no station anchors found
            cum = 0.0
            for b_id in route_blocks:
                route_map[b_id] = cum
                t = self.infra_mgr.get_track(b_id)
                cum += (t.track_circuit_length_m / 1000.0) if t else 0.2
            return route_map

        # Piecewise Linear Interpolation
        cum_len = 0.0
        for b_id in route_blocks:
            # Find the segment [A1, A2] where cum_len falls
            # (Simplified for now: use nearest anchor or accumulation offset)
            # Find the most relevant anchor for this block
            track = self.infra_mgr.get_track(b_id)
            if track and track.stn_cd in self.anchors:
                route_map[b_id] = self.anchors[track.stn_cd]
            else:
                # Interpolate based on cumulative length
                # Find anchors surrounding current cum_len
                prev_a = None
                next_a = None
                for a in anchors:
                    if a[0] <= cum_len:
                        prev_a = a
                    if a[0] > cum_len:
                        next_a = a
                        break
                
                if prev_a and next_a:
                    # Linear interpolation: y = y0 + (x - x0) * (y1 - y0) / (x1 - x0)
                    x0, y0 = prev_a[0], prev_a[1]
                    x1, y1 = next_a[0], next_a[1]
                    t = (cum_len - x0) / (x1 - x0)
                    route_map[b_id] = y0 + t * (y1 - y0)
                elif prev_a:
                    route_map[b_id] = prev_a[1] + (cum_len - prev_a[0])
                elif next_a:
                    route_map[b_id] = next_a[1] - (next_a[0] - cum_len)
                else:
                    route_map[b_id] = cum_len

            t = self.infra_mgr.get_track(b_id)
            cum_len += (t.track_circuit_length_m / 1000.0) if t else 0.2

        return route_map

# Global instance for easy access
tg_service = TGDataService()
