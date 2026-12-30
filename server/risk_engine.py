from typing import Dict, Any, List

class SentinelRiskEngine:
    """Evaluates combined risk from Phase 4 (Bot Detection) and Phase 5 (Behavioral Profiling)."""

    def evaluate_risk(self, bot_risk: float, match_score: float, flags: List[str]) -> Dict[str, Any]:
        """
        Decision Hierarchy:
        1. High Bot Risk (> 0.75) -> BLOCK (Bot Attack)
        2. Low Match Score (< 0.50) -> BLOCK_ATO (Account Takeover)
        3. Medium Match Score (0.50 - 0.79) -> MFA_CHALLENGE (Step-up FaceID/OTP)
        4. High Match Score (>= 0.80) & Low Bot Risk (< 0.35) -> ALLOW
        """
        risk_score = int(bot_risk * 100) if bot_risk <= 1.0 else int(bot_risk)

        # 1. Check for Bot Attack
        if bot_risk >= 0.75:
            return {
                "risk_score": risk_score,
                "action": "BLOCK",
                "reason": "BOT_ATTACK_DETECTED",
                "flags": flags + ["HIGH_RISK_MOTOR_PROFILE"]
            }

        # 2. Check for Account Takeover (Human Imposter)
        if match_score < 0.50:
            return {
                "risk_score": 85,
                "action": "BLOCK_ATO",
                "reason": "ACCOUNT_TAKEOVER_DETECTED",
                "flags": flags + ["BEHAVIORAL_MISMATCH_ATO"]
            }

        # 3. Check for Suspicious / Inconclusive Movement
        if match_score < 0.80 or bot_risk > 0.35:
            return {
                "risk_score": 50,
                "action": "MFA_CHALLENGE",
                "reason": "BEHAVIORAL_DEVIATION",
                "flags": flags + ["STEP_UP_AUTHENTICATION_REQUIRED"]
            }

        # 4. Low Risk -> Clean Transaction
        return {
            "risk_score": risk_score,
            "action": "ALLOW",
            "reason": "AUTHENTIC_USER_VERIFIED",
            "flags": flags
        }