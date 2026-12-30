import asyncio
import os
import unittest
from types import SimpleNamespace

os.environ["SENTINEL_API_KEY"] = "smoke-test-key"

from fastapi import HTTPException

import main
import database as db


class ApiSmokeTests(unittest.TestCase):
    def test_health_reports_detector_state(self):
        result = asyncio.run(main.health_check())
        self.assertIn(result["liveness_detector"], {
            "unavailable",
            "legacy_face_mesh",
            "tasks_face_landmarker"
        })

    def test_api_key_is_required_for_non_local_requests(self):
        request = SimpleNamespace(client=SimpleNamespace(host="192.0.2.10"))
        with self.assertRaises(HTTPException) as missing_key:
            main.require_request_access(request, None)
        self.assertEqual(missing_key.exception.status_code, 401)

        main.require_request_access(request, "smoke-test-key")

    def test_owner_decision_can_be_authorized(self):
        db.save_user_profile("owner_clinton", {
            "mean": [33.0, -4.0, 190.0, 88.0, 175.0, 82.0],
            "cov": [
                [2.5, 0, 0, 0, 0, 0],
                [0, 1.8, 0, 0, 0, 0],
                [0, 0, 30.0, 0, 0, 0],
                [0, 0, 0, 15.0, 0, 0],
                [0, 0, 0, 0, 25.0, 0],
                [0, 0, 0, 0, 0, 12.0]
            ],
            "history": [[33.0, -4.0, 190.0, 88.0, 175.0, 82.0]] * 5,
            "sample_count": 5,
            "is_calibrated": True
        })
        payload = main.SDKEvaluatePayload(
            user_id="owner_clinton",
            transaction_details=main.TransactionDetails(
                recipient_account="0123456789",
                amount=1000
            ),
            sdk_telemetry_vector=main.SessionTelemetryVector(
                tilt_pitch_deg=33,
                roll_deg=-4,
                amount_flight_ms=190,
                amount_dwell_ms=88,
                pin_flight_ms=175,
                pin_dwell_ms=82
            )
        )
        decision = asyncio.run(main.evaluate_sdk_telemetry(payload))
        self.assertEqual(decision["verdict"], "ALLOW")

        authorized = asyncio.run(
            main.authorize_transaction(
                main.TransactionAuthorizePayload(
                    user_id="owner_clinton",
                    decision_id=decision["decision_id"]
                )
            )
        )
        self.assertEqual(authorized["transaction_status"], "AUTHORIZED")

    def test_unknown_user_cannot_evaluate(self):
        payload = main.SDKEvaluatePayload(
            user_id="unknown_smoke_user",
            transaction_details=main.TransactionDetails(
                recipient_account="0123456789",
                amount=1000
            ),
            sdk_telemetry_vector=main.SessionTelemetryVector(tilt_pitch_deg=33)
        )
        with self.assertRaises(HTTPException) as enrollment:
            asyncio.run(main.evaluate_sdk_telemetry(payload))
        self.assertEqual(enrollment.exception.status_code, 409)


if __name__ == "__main__":
    unittest.main()
