import asyncio
import base64
import unittest

import cv2
import numpy as np
from fastapi import HTTPException

import main
from liveness_engine import OpticalLivenessEngine


class SecuritySmokeTests(unittest.TestCase):
    def test_liveness_fails_closed_without_detector(self):
        engine = OpticalLivenessEngine()
        engine.face_mesh = None
        ok, encoded = cv2.imencode(".jpg", np.zeros((8, 8, 3), dtype=np.uint8))
        self.assertTrue(ok)

        result = engine.analyze_frame_liveness(
            base64.b64encode(encoded.tobytes()).decode("ascii")
        )

        self.assertFalse(result["is_live"])
        self.assertEqual(result["status"], "UNAVAILABLE")

    def test_step_up_rejects_forged_token_and_is_single_use(self):
        decision_id = "decision-smoke-123456789012345"
        main.transaction_decisions[decision_id] = {
            "user_id": "smoke_user",
            "verdict": "STEP_UP_IRIS",
            "status": "PENDING",
            "created_at": 0
        }
        challenge = asyncio.run(
            main.create_liveness_challenge(
                main.LivenessChallengePayload(
                    user_id="smoke_user",
                    decision_id=decision_id
                )
            )
        )
        challenge_id = challenge["challenge_id"]

        with self.assertRaises(HTTPException) as forged:
            asyncio.run(
                main.verify_iris_fallback(
                    main.IrisVerifyPayload(
                        user_id="smoke_user",
                        challenge_id=challenge_id,
                        liveness_token="forged-token-123456789"
                    )
                )
            )
        self.assertEqual(forged.exception.status_code, 403)

        main.liveness_challenges[challenge_id]["liveness_token"] = "valid-token-123456789"
        result = asyncio.run(
            main.verify_iris_fallback(
                main.IrisVerifyPayload(
                    user_id="smoke_user",
                    challenge_id=challenge_id,
                    liveness_token="valid-token-123456789"
                )
            )
        )
        self.assertEqual(result["final_verdict"], "ALLOW")

        authorized = asyncio.run(
            main.authorize_transaction(
                main.TransactionAuthorizePayload(
                    user_id="smoke_user",
                    decision_id=decision_id
                )
            )
        )
        self.assertEqual(authorized["transaction_status"], "AUTHORIZED")

        with self.assertRaises(HTTPException) as replay:
            asyncio.run(
                main.verify_iris_fallback(
                    main.IrisVerifyPayload(
                        user_id="smoke_user",
                        challenge_id=challenge_id,
                        liveness_token="valid-token-123456789"
                    )
                )
            )
        self.assertEqual(replay.exception.status_code, 403)

    def test_unknown_users_cannot_auto_enroll(self):
        payload = main.SDKEvaluatePayload(
            user_id="not_enrolled",
            transaction_details=main.TransactionDetails(
                recipient_account="0123456789",
                amount=1000.0
            ),
            sdk_telemetry_vector=main.SessionTelemetryVector(tilt_pitch_deg=33.0)
        )

        with self.assertRaises(HTTPException) as enrollment:
            asyncio.run(main.evaluate_sdk_telemetry(payload))
        self.assertEqual(enrollment.exception.status_code, 409)


if __name__ == "__main__":
    unittest.main()