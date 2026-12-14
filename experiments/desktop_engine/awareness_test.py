import json
import time

from .engine import DesktopEngine


def main():
    engine = DesktopEngine()

    try:
        engine.start_awareness()

        print("Monitoring for 30 seconds.")
        print("Switch between Firefox and Dolphin.")
        print("Change tabs and select different controls.")
        print("No keyboard or mouse injection is used.")

        previous = None
        deadline = time.monotonic() + 30

        while time.monotonic() < deadline:
            result = engine.execute("desktop_state")
            state = result["data"]

            if state != previous:
                print(json.dumps(state, indent=2))
                previous = state

            time.sleep(0.25)

    except KeyboardInterrupt:
        pass

    finally:
        engine.stop_awareness()

        print("\n=== FINAL STATE ===")
        print(json.dumps(
            engine.execute("desktop_state"),
            indent=2
        ))


if __name__ == "__main__":
    main()
