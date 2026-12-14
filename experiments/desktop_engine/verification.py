import time


def execute_and_verify(engine, element_id, action,
                       condition, timeout=3.0):
    start = time.perf_counter()
    result = engine.activate(element_id, action)

    result["verified"] = False
    result["status"] = "rejected"

    if result["accepted"]:
        result["status"] = "unverified"
        deadline = time.monotonic() + timeout

        while time.monotonic() < deadline:
            if condition():
                result["verified"] = True
                result["status"] = "success"
                break

            time.sleep(0.1)

    result["total_ms"] = round(
        (time.perf_counter() - start) * 1000, 2
    )

    return result
