import argparse
import signal
import os

from pathlib import Path
from threading import Thread, Event

from noodle_core.gateway.server import GatewayServer
from noodle_core.devices.desktop.router import DesktopRouter


def default_socket():
    runtime = Path(
        os.environ.get(
            "XDG_RUNTIME_DIR",
            f"/run/user/{os.getuid()}"
        )
    )

    return str(runtime / "noodle" / "desktop.sock")


def main():
    parser = argparse.ArgumentParser(
        description="Noodle Desktop Service"
    )

    parser.add_argument(
        "--socket",
        default=default_socket()
    )

    args = parser.parse_args()
    stop = Event()

    def shutdown(signum, frame):
        stop.set()

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    from noodle_core.devices.desktop.accessibility import (
        initialize_accessibility
    )

    accessibility = initialize_accessibility()

    print(
        "Accessibility:",
        accessibility,
        flush=True
    )

    if not accessibility["enabled"]:
        raise RuntimeError(
            "Desktop accessibility could not be enabled"
        )

    from noodle_core.security.desktop_auth import initialize_key

    initialize_key()

    router = DesktopRouter()
    server = GatewayServer(router, args.socket)

    worker = Thread(
        target=server.serve_forever,
        daemon=True
    )

    worker.start()

    try:
        print("\n=== NOODLE DESKTOP SERVICE ===", flush=True)
        print("Socket:", server.path, flush=True)
        print("Mode: authenticated actions", flush=True)
        print("Status: READY", flush=True)

        while not stop.wait(0.5):
            if not worker.is_alive():
                raise RuntimeError("Desktop gateway stopped")

    finally:
        server.shutdown()
        worker.join(timeout=5)
        server.server_close()
        router.engine.stop_awareness()

        print("Desktop service stopped.", flush=True)


if __name__ == "__main__":
    main()
