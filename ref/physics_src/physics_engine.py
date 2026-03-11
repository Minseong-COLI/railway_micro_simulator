import math
import numpy as np
from typing import Dict, List, Tuple

# Constants matching original phy_core_20260202.py
CONVERSION_SPEED = 5 / 18  # km/h to m/s
CONVERSION_KGF = 0.0098    # kgf to N

# Constants
CONVERSION_SPEED = 5 / 18  # km/h to m/s
CONVERSION_KGF = 0.0098    # kgf to N

class PhysicsEngine:
    """
    Dynamic Physics Engine (Time-Step Kinematic Simulator)
    
    Replaces the algebraic 0-to-0 solver with a forward integrator.
    Capable of receiving a target Distance (S) and target Time (T) and adjusting
    acceleration dynamically from any initial speed (v_start) to hit the target.
    """
    def __init__(self, train_spec: Dict = None):
        self.dt = 1.0  # Time step resolution in seconds
        
        # Load specifications from DB or use fallbacks for KTX
        spec = train_spec or {}
        
        self.max_speed_kmh = float(spec.get('max_speed_kmh', 300))
        self.MAX_SPEED = self.max_speed_kmh * CONVERSION_SPEED
        
        # Determine Torque/Power regions
        l_kmh = spec.get('constant_torque_region_max_speed_kmh')
        self.L_SPEED = float(l_kmh if l_kmh and l_kmh != "NULL" else 150) * CONVERSION_SPEED
        
        h_kmh = spec.get('constant_power_region_max_speed_kmh')
        self.H_SPEED = float(h_kmh if h_kmh and h_kmh != "NULL" else 300) * CONVERSION_SPEED
        
        self.ATRAC = float(spec.get('max_accel_mps2', 3.5 * CONVERSION_SPEED))
        self.DCC = float(spec.get('max_decel_mps2', 2.5 * CONVERSION_SPEED))
        
        # Mass calculation (Tons to kg)
        m_traction = float(spec.get('traction_empty_mass_ton', 67))
        m_trailer = float(spec.get('trailer_empty_mass_ton', 33.6)) # use 33.6 as safe default
        num_cars = int(spec.get('num_cars', 20))
        self.mass_kg = (m_traction * 2 + m_trailer * max(0, num_cars - 2)) * 1000
        
        # Davis Resistance Constants (daN)
        self.davis_a = float(spec.get('davis_a', 328.728))
        self.davis_b = float(spec.get('davis_b', 5.608))
        self.davis_c = float(spec.get('davis_c', 0.08561))
        
    def get_resistance_accel(self, v_ms: float) -> float:
        """Calculate running resistance acceleration penalty in m/s^2."""
        v_kmh = v_ms / CONVERSION_SPEED
        # R = A + Bv + Cv^2 (in daN)
        r_dan = self.davis_a + self.davis_b * v_kmh + self.davis_c * (v_kmh**2)
        # Convert daN to Newtons (1 daN = 10 N)
        r_n = r_dan * 10 
        # a = F/m (Acceleration penalty in m/s^2)
        return r_n / self.mass_kg

    def _calculate_max_acceleration(self, v: float) -> float:
        """Physical limit of acceleration at current speed."""
        if v <= self.L_SPEED:
            return self.ATRAC
        elif v <= self.H_SPEED:
            # Power region (tractive effort drops off)
            return self.ATRAC * (self.L_SPEED / max(0.1, v))
        else:
            # Characteristic region
            return self.ATRAC * (self.L_SPEED * self.H_SPEED) / max(0.1, v**2)

    def calculate_profile(self, dist_m: float, dur_s: float, v_start_kmh: float = 0.0, is_stopping: bool = False) -> Dict[str, List[float]]:
        """
        Calculates a dynamic trajectory to cover `dist_m` within `dur_s`.
        
        Args:
            dist_m: Distance to cover in meters (S)
            dur_s: Target time to reach distance in seconds (T)
            v_start_kmh: Initial kinetic speed (km/h)
            is_stopping: If True, the engine will force v_end to be 0 at the end of `dur_s`.
            
        Returns:
            Dict containing lists of 'times', 'positions', 'speeds' (km/h).
        """
        # Edge Cases
        if dur_s <= 0 or dist_m <= 0:
            return {"times": [0], "positions": [0], "speeds": [0]}
            
        v_start = v_start_kmh * CONVERSION_SPEED
        v_current = v_start
        s_current = 0.0
        
        times = [0.0]
        positions = [0.0]
        speeds = [v_start_kmh]
        
        # Simulation Loop
        # We need to reach S in exactly T seconds. 
        
        steps = int(math.ceil(dur_s / self.dt))
        remaining_s = dist_m
        remaining_t = dur_s
        
        for step in range(1, steps + 1):
            if remaining_t <= 0:
                break
                
            # Kinematic Goal Analysis
            v_req = remaining_s / max(0.1, remaining_t)
            
            # Predict stopping distance
            stopping_dist = (v_current**2) / (2 * self.DCC * 0.8) # 80% braking power margin
            
            # Decide Actuator Mode
            a_cmd = 0.0
            resist = self.get_resistance_accel(v_current)
            
            if is_stopping and remaining_s <= stopping_dist + 10:
                # Must brake now to hit the station!
                a_cmd = -self.DCC
            elif remaining_t < 2.0:
                 # Final approach snapping
                 a_cmd = (v_req - v_current) / remaining_t
            elif v_current < v_req and v_current < self.MAX_SPEED:
                # Need to hurry up to meet the schedule (Powering)
                max_accel = self._calculate_max_acceleration(v_current)
                # Apply proportional gain to acceleration based on deficit
                deficit = v_req - v_current
                a_cmd = min(max_accel, deficit * 0.5) - resist
            elif v_current > v_req * 1.2:
                # Extremely early, heavy braking needed
                deficit = v_current - v_req
                a_cmd = -min(self.DCC, deficit * 0.5)
            else:
                # Coasting (drifting due to resistance)
                a_cmd = -resist
                
            # Clamp accelerations to physical limits
            a_cmd = max(-self.DCC, min(self.ATRAC, a_cmd))
            
            # Apply Kinematics
            v_next = v_current + a_cmd * self.dt
            if v_next < 0:
                 v_next = 0.0
                 a_cmd = -v_current / self.dt # Adjust accel to perfectly stop
                 
            s_step = v_current * self.dt + 0.5 * a_cmd * (self.dt**2)
            
            # Integrate
            s_current += s_step
            v_current = v_next
            
            remaining_s -= s_step
            remaining_t -= self.dt
            
            # Record state
            times.append(step * self.dt)
            positions.append(s_current)
            speeds.append(v_current / CONVERSION_SPEED)
            
        # Ensure final position hits target precisely to prevent visual teleportation
        if positions and positions[-1] != dist_m:
            if dist_m - positions[-1] < dist_m * 0.15: # if within 15% missing
                 positions[-1] = dist_m
            
        return {
            "times": times,
            "positions": positions,
            "speeds": speeds
        }
