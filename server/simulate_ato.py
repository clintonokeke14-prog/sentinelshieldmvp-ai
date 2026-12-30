import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen


BASE_URL = "http://127.0.0.1:2500"
USER_ID = "owner_clinton"


def evaluate(tilt, roll, flight, dwell):
    return post_json(
        "/api/v1/telemetry/evaluate",
        {
            "client_app_id": "ato_simulator",
            "device_fingerprint": "simulator_device",
            "user_id": USER_ID,
            "transaction_details": {
                "recipient_account": "0123456789",
                "amount": 100000.0,
                "currency": "NGN"
            },
            "sdk_telemetry_vector": {
                "tilt_pitch_deg": tilt,
                "roll_deg": roll,
                "amount_flight_ms": 190.0,
                "amount_dwell_ms": 88.0,
                "pin_flight_ms": flight,
                "pin_dwell_ms": dwell
            }
        }
    )


def authorize(decision_id):
    return post_json(
        "/api/v1/transactions/authorize",
        {"user_id": USER_ID, "decision_id": decision_id}
    )


def post_json(path, payload):
    request = Request(
        f"{BASE_URL}{path}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    try:
        with urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read())
    except HTTPError as error:
        return error.code, json.loads(error.read())


def run():
    _, owner = evaluate(33.0, -4.0, 175.0, 82.0)
    print("owner:", owner)
    if owner.get("verdict") == "ALLOW":
        print("owner authorization:", authorize(owner["decision_id"]))

    _, imposter = evaluate(2.0, 0.0, 85.0, 35.0)
    print("imposter:", imposter)
    blocked_status, blocked_body = authorize(imposter["decision_id"])
    print("imposter authorization:", blocked_status, blocked_body)
    assert imposter["verdict"] == "STEP_UP_IRIS"
    assert blocked_status == 403


if __name__ == "__main__":
    run()
