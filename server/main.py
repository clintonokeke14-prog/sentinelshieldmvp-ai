import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Dict, Any

from ml_engine import biometric_engine
from liveness_engine import liveness_engine
import database as db

# In-memory storage for pending sessions awaiting optical step-up
pending_suspicious_sessions: Dict[str, list] = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield

app = FastAPI(
    title="SentinelShield AI — Dynamic Self-Learning Biometric Engine",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class SessionTelemetryVector(BaseModel):
    tilt_pitch_deg: float
    roll_deg: float = 0.0
    amount_flight_ms: float = 190.0
    amount_dwell_ms: float = 88.0
    pin_flight_ms: float = 175.0
    pin_dwell_ms: float = 82.0

class TransactionDetails(BaseModel):
    recipient_account: str
    amount: float
    currency: str = "NGN"

class SDKEvaluatePayload(BaseModel):
    client_app_id: str = "apex_bank_prod"
    device_fingerprint: str = "dev_tablet_01"
    user_id: str
    transaction_details: TransactionDetails
    sdk_telemetry_vector: SessionTelemetryVector

class LivenessFramePayload(BaseModel):
    user_id: str
    base64_frame: str

class IrisVerifyPayload(BaseModel):
    user_id: str
    iris_verified: bool

@app.get("/")
async def serve_mobile():
    return FileResponse(os.path.join(os.path.dirname(__file__), "mobile.html"))

@app.get("/dashboard")
async def serve_dashboard():
    return FileResponse(os.path.join(os.path.dirname(__file__), "dashboard.html"))

@app.get("/api/v1/logs")
async def get_logs(limit: int = 15):
    return db.get_recent_transactions(limit=limit)

@app.get("/api/profile/{user_id}")
async def get_profile(user_id: str):
    profile = db.get_user_profile(user_id)
    if profile:
        return {
            "user_id": user_id,
            "sample_count": profile["sample_count"],
            "is_calibrated": profile["is_calibrated"],
            "learned_mean_vector": [round(x, 1) for x in profile["mean"]]
        }
    return {"status": "uncalibrated", "sample_count": 0, "is_calibrated": False}

@app.post("/api/v1/telemetry/evaluate")
async def evaluate_sdk_telemetry(payload: SDKEvaluatePayload):
    user_id = payload.user_id
    t = payload.sdk_telemetry_vector
    
    vector = [
        t.tilt_pitch_deg, t.roll_deg,
        t.amount_flight_ms, t.amount_dwell_ms,
        t.pin_flight_ms, t.pin_dwell_ms
    ]

    profile = db.get_user_profile(user_id)
    if profile is None:
        # Dynamically create clean profile from live user input (NO hardcoding)
        profile = biometric_engine.initialize_blank_profile(vector)

    verdict, score, dist = biometric_engine.evaluate_and_update(profile, vector)

    if verdict == "STEP_UP_IRIS":
        pending_suspicious_sessions[user_id] = vector

    db.save_user_profile(user_id, profile)
    db.log_transaction(
        user_id=user_id,
        recipient=payload.transaction_details.recipient_account,
        amount=payload.transaction_details.amount,
        verdict=verdict,
        biometric_score=score,
        mahalanobis_distance=dist,
        tilt=t.tilt_pitch_deg,
        roll=t.roll_deg,
        pin_flight_ms=t.pin_flight_ms,
        pin_dwell_ms=t.pin_dwell_ms
    )

    return {
        "status": "success",
        "verdict": verdict,
        "biometric_confidence_score": score,
        "mahalanobis_distance": dist,
        "is_calibrated": profile.get("is_calibrated", False)
    }

@app.post("/api/v1/telemetry/process-liveness")
async def process_liveness_frame(payload: LivenessFramePayload):
    result = liveness_engine.analyze_frame_liveness(payload.base64_frame)
    return {
        "status": "success",
        "user_id": payload.user_id,
        "liveness_analysis": result
    }

@app.post("/api/v1/telemetry/verify-iris")
async def verify_iris_fallback(payload: IrisVerifyPayload):
    user_id = payload.user_id
    if payload.iris_verified and user_id in pending_suspicious_sessions:
        # Closed-loop learning: Teach the model this new alternate posture
        vector = pending_suspicious_sessions.pop(user_id)
        profile = db.get_user_profile(user_id)
        if profile:
            biometric_engine.incorporate_verified_session(profile, vector)
            db.save_user_profile(user_id, profile)
        return {"status": "success", "final_verdict": "ALLOW", "message": "Posture ingested into profile"}
    
    return {"status": "success", "final_verdict": "BLOCK_ATO"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=2500, reload=True)