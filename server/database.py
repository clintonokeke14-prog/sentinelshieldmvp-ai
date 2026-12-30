import sqlite3
import json
import os
from typing import Dict, Any, List, Optional
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "sentinel_shield.db")

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # User Learned Profile Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_profiles (
            user_id TEXT PRIMARY KEY,
            profile_data TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Audit Transaction Stream Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            recipient TEXT,
            amount REAL,
            verdict TEXT,
            biometric_score REAL,
            mahalanobis_distance REAL,
            tilt REAL,
            roll REAL,
            pin_flight_ms REAL,
            pin_dwell_ms REAL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()

def get_user_profile(user_id: str) -> Optional[Dict[str, Any]]:
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT profile_data FROM user_profiles WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return json.loads(row[0])
    return None

def save_user_profile(user_id: str, profile_dict: Dict[str, Any]):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO user_profiles (user_id, profile_data, updated_at)
        VALUES (?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(user_id) DO UPDATE SET
            profile_data = excluded.profile_data,
            updated_at = CURRENT_TIMESTAMP
    """, (user_id, json.dumps(profile_dict)))
    conn.commit()
    conn.close()

def log_transaction(user_id: str, recipient: str, amount: float, verdict: str,
                    biometric_score: float, mahalanobis_distance: float,
                    tilt: float, roll: float, pin_flight_ms: float, pin_dwell_ms: float):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        INSERT INTO audit_logs (
            user_id, recipient, amount, verdict, biometric_score,
            mahalanobis_distance, tilt, roll, pin_flight_ms, pin_dwell_ms, timestamp
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (user_id, recipient, amount, verdict, biometric_score,
          mahalanobis_distance, tilt, roll, pin_flight_ms, pin_dwell_ms, now_str))
    conn.commit()
    conn.close()

def get_recent_transactions(limit: int = 15) -> List[Dict[str, Any]]:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]