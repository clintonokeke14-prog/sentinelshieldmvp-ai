from simulate_ato import authorize, evaluate


def run():
    _, bot = evaluate(0.0, 0.0, 10.0, 10.0)
    print("bot decision:", bot)
    blocked_status, blocked_body = authorize(bot["decision_id"])
    print("bot authorization:", blocked_status, blocked_body)
    assert bot["verdict"] == "STEP_UP_IRIS"
    assert blocked_status == 403


if __name__ == "__main__":
    run()
