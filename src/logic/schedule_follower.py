from __future__ import annotations
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Optional, Dict
if TYPE_CHECKING:
    from src.models.train import Train
    from src.runtime.infra_manager import InfraManager

class ScheduleFollower:
    def __init__(self, infra_mgr: InfraManager):
        self.infra_mgr = infra_mgr
        self._cache: Dict[str, Dict[str, datetime]] = {}

    def get_target_time(self, train: Train, target_lncr: str, current_time: datetime) -> Optional[float]:
        if not train.schedule or not train.schedule.stops: return None
        if train.trn_no not in self._cache: self._interpolate_train_schedule(train)
        target_dt = self._cache.get(train.trn_no, {}).get(target_lncr)
        if target_dt:
            return max(0.5, (target_dt - current_time).total_seconds())
        return None

    def _interpolate_train_schedule(self, train: Train):
        route = list(train.schedule.route_track_list)
        if not route: return
        tc_times, stn_indices = {}, {}
        for i, lncr in enumerate(route):
            tc = self.infra_mgr.get_track_circuit(lncr)
            if tc and tc.stn_cd:
                if tc.stn_cd not in stn_indices or tc.is_stop_tc: stn_indices[tc.stn_cd] = i
        stops = train.schedule.stops
        for i in range(len(stops) - 1):
            s_a, s_b = stops[i], stops[i+1]
            idx_a, idx_b = stn_indices.get(s_a.stn_cd), stn_indices.get(s_b.stn_cd)
            if idx_a is None or idx_b is None or idx_a >= idx_b: continue
            t_start, t_end = s_a.departure or s_a.arrival, s_b.arrival or s_b.departure
            if not t_start or not t_end: continue
            dur, seg_tcs = (t_end - t_start).total_seconds(), route[idx_a + 1 : idx_b + 1]
            seg_lens = [(self.infra_mgr.get_track_circuit(l).length if self.infra_mgr.get_track_circuit(l) else 200.0) for l in seg_tcs]
            tot_dist = sum(seg_lens)
            if tot_dist <= 0: continue
            cum_dist = 0.0
            for j, lncr in enumerate(seg_tcs):
                cum_dist += seg_lens[j]
                tc_times[lncr] = t_start + timedelta(seconds=dur * (cum_dist / tot_dist))
        f_idx = stn_indices.get(stops[0].stn_cd, 0)
        t_f = stops[0].departure or stops[0].arrival
        if t_f:
            for k in range(f_idx + 1): tc_times[route[k]] = t_f
        self._cache[train.trn_no] = tc_times
