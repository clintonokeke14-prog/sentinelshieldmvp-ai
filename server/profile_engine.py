import numpy as np
from typing import Dict, Any, Tuple
from database import get_user_profile, save_or_update_profile

class SentinelProfileEngine:
    """Calculates behavioral distance between real-time sessions and stored user profiles."""
    
    def __init__(self, ema_alpha: float = 0.15):
        # Alpha controls how fast the profile updates (15% new data, 85% historic)
        self.ema_alpha = ema_alpha

    def extract_vector(self, telemetry: Dict[str, Any]) -> np.ndarray:
        """Extracts normalized 8D kinematic feature array from telemetry."""
        # Key fields with default fallbacks
        flight_mean = telemetry.get("keystroke_flight_mean", 150.0)
        flight_std = telemetry.get("keystroke_flight_std", 30.0)
        dwell_mean = telemetry.get("keystroke_dwell_mean", 80.0)
        dwell_std = telemetry.get("keystroke_dwell_std", 15.0)
        
        swipe_vel = telemetry.get("swipe_velocity_mean", 450.0)
        swipe_curv = telemetry.get("swipe_curvature_mean", 0.12)
        pressure = telemetry.get("touch_pressure_mean", 0.65)
        tilt = telemetry.get("device_tilt_mean", 15.0)

        return np.array([
            flight_mean, flight_std, dwell_mean, dwell_std,
            swipe_vel, swipe_curv, pressure, tilt
        ], dtype=float)

    def calculate_similarity(self, user_id: str, telemetry: Dict[str, Any]) -> Tuple[float, str]:
        """
        Compares session vector against user profile.
        Returns: (match_score: float [0.0 - 1.0], status: str)
        """
        session_vec = self.extract_vector(telemetry)
        profile = get_user_profile(user_id)

        # Cold Start: First time user is seen -> Register baseline
        if profile is None:
            new_profile_data = {
                "flight_time_mean": float(session_vec[0]),
                "flight_time_std": float(session_vec[1]),
                "dwell_time_mean": float(session_vec[2]),
                "dwell_time_std": float(session_vec[3]),
                "swipe_velocity_mean": float(session_vec[4]),
                "swipe_curvature_mean": float(session_vec[5]),
                "touch_pressure_mean": float(session_vec[6]),
                "device_tilt_mean": float(session_vec[7]),
                "sample_count": 1
            }
            save_or_update_profile(user_id, new_profile_data)
            print(f"🆕 [PROFILE ENGINE] Cold start: Initialized new baseline for User '{user_id}'.")
            return 1.0, "PROFILE_INITIALIZED"

        # Construct vector from DB profile
        baseline_vec = np.array([
            profile["flight_time_mean"], profile["flight_time_std"],
            profile["dwell_time_mean"], profile["dwell_time_std"],
            profile["swipe_velocity_mean"], profile["swipe_curvature_mean"],
            profile["touch_pressure_mean"], profile["device_tilt_mean"]
        ], dtype=float)

        # 1. Cosine Similarity Calculation
        dot_product = np.dot(session_vec, baseline_vec)
        norm_a = np.linalg.norm(session_vec)
        norm_b = np.linalg.norm(baseline_vec)
        
        cosine_sim = dot_product / (norm_a * norm_b) if (norm_a * norm_b) != 0 else 0.0

        # 2. Normalized Vector Distance Penalty
        # Relative difference across features
        relative_diff = np.abs(session_vec - baseline_vec) / (np.abs(baseline_vec) + 1e-5)
        avg_diff_penalty = np.mean(relative_diff)

        # Combined Match Score (0.0 to 1.0 scale)
        match_score = float(np.clip((0.6 * cosine_sim) + (0.4 * (1.0 - min(avg_diff_penalty, 1.0))), 0.0, 1.0))

        # 3. EMA Baseline Update Loop (Only update if match confidence is strong >= 80%)
        if match_score >= 0.80:
            updated_vec = (self.ema_alpha * session_vec) + ((1.0 - self.ema_alpha) * baseline_vec)
            updated_profile_data = {
                "flight_time_mean": float(updated_vec[0]),
                "flight_time_std": float(updated_vec[1]),
                "dwell_time_mean": float(updated_vec[2]),
                "dwell_time_std": float(updated_vec[3]),
                "swipe_velocity_mean": float(updated_vec[4]),
                "swipe_curvature_mean": float(updated_vec[5]),
                "touch_pressure_mean": float(updated_vec[6]),
                "device_tilt_mean": float(updated_vec[7]),
                "sample_count": profile["sample_count"] + 1
            }
            save_or_update_profile(user_id, updated_profile_data)
            print(f"🔄 [PROFILE ENGINE] High match confidence ({match_score:.2f}). Updated EMA profile for User '{user_id}'.")

        return round(match_score, 4), "PROFILE_MATCHED"

if __name__ == "__main__":
    # Quick Test
    engine = SentinelProfileEngine()
    
    # Fake session data for user 'clinton'
    sample_telemetry = {
        "keystroke_flight_mean": 120.0,
        "keystroke_dwell_mean": 75.0,
        "swipe_velocity_mean": 500.0,
        "touch_pressure_mean": 0.70,
        "device_tilt_mean": 12.0
    }
    
    score, status = engine.calculate_similarity("clinton_test_user", sample_telemetry)
    print(f"Test Result -> Score: {score}, Status: {status}")