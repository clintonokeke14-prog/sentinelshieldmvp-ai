import os
import json
from typing import Dict, Any

class ThreatCopilotEngine:
    def __init__(self, model_name: str = "llama3-8b-instruct"):
        self.model_name = model_name
        self.api_key = os.getenv("OPENAI_API_KEY", None)

    def analyze_session_threat(self, payload: Dict[str, Any], learned_mean: list, mahalanobis_dist: float, verdict: str) -> Dict[str, Any]:
        """
        Synthesizes raw 6D telemetry into an executive security narrative.
        """
        vec = payload.get("sdk_telemetry_vector", {})
        tilt = vec.get("tilt_pitch_deg", 0.0)
        roll = vec.get("roll_deg", 0.0)
        amt_flight = vec.get("amount_flight_ms", 0.0)
        pin_flight = vec.get("pin_flight_ms", 0.0)
        
        # Calculate metric variance deltas if baseline exists
        tilt_delta = round(tilt - learned_mean[0], 1) if len(learned_mean) > 0 else 0.0
        flight_delta = round(pin_flight - learned_mean[4], 1) if len(learned_mean) > 4 else 0.0

        if verdict == "ALLOW":
            summary = "Session matches authentic neuromuscular profile."
            analysis = (
                f"Device posture (Tilt: {tilt}°, Roll: {roll}°) aligns with learned baseline. "
                f"Keystroke flight latency of {pin_flight}ms reflects natural human rhythm. "
                f"Mahalanobis distance ({mahalanobis_dist}σ) is within safety boundaries."
            )
            risk_level = "LOW"
            action = "PASS_TRANSACTION"
        else:
            summary = "Anomalous motor dynamics detected — Potential ATO / Account Takeover attempt."
            analysis = (
                f"Session posture diverged by {tilt_delta}° from baseline (Current: {tilt}° vs. Mean: {learned_mean[0]}°). "
                f"Key-flight timing shifted by {flight_delta}ms. "
                f"Statistical variance distance ({mahalanobis_dist}σ) breached the 2.8σ threshold, indicating an unauthorized operator or automated input."
            )
            risk_level = "CRITICAL" if mahalanobis_dist > 4.5 else "HIGH"
            action = "TRIGGER_ACTIVE_IRIS_LIVENESS"

        return {
            "threat_summary": summary,
            "ai_copilot_analysis": analysis,
            "risk_level": risk_level,
            "recommended_action": action,
            "primary_divergent_feature": "Tilt Angle Pitch" if abs(tilt_delta) > 10 else "Keystroke Cadence"
        }

copilot = ThreatCopilotEngine()