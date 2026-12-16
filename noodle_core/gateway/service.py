import argparse
import signal

from threading import Thread, Event

from noodle_core.memory.store import MemoryStore
from noodle_core.events.bus import EventBus
from noodle_core.runtime.manager import RuntimeManager
from noodle_core.runtime.scheduler import TaskScheduler
from noodle_core.integrations.hermes_runtime import HermesRuntimeFactory
from noodle_core.integrations.shared_hermes_bridge import SharedHermesBridge
from noodle_core.interface.controller import InterfaceController
from noodle_core.gateway.router import RequestRouter
from noodle_core.gateway.server import GatewayServer


def main():
    parser = argparse.ArgumentParser(
        description="Noodle Core Service"
    )

    parser.add_argument("--socket", default=None)
    parser.add_argument("--memory", default=None)
    parser.add_argument(
        "--model",
        default="noodle-hermes:20b"
    )

    args = parser.parse_args()

    stop = Event()

    def request_shutdown(signum, frame):
        stop.set()

    signal.signal(signal.SIGINT, request_shutdown)
    signal.signal(signal.SIGTERM, request_shutdown)

    memory = None
    bridge = None
    runtime = None
    scheduler = None
    server = None
    worker = None

    try:
        memory = MemoryStore(args.memory)
        events = EventBus(history_limit=5000)

        bridge = SharedHermesBridge(events)
        bridge.register()

        factory = HermesRuntimeFactory(
            memory,
            model=args.model,
            bridge=bridge,
            permission_resolver=lambda sid: frozenset({
                "media.discover",
                "media.pause",
                "media.play",
                "system.memory",
                "system.storage",
                "desktop.list_apps",
                "desktop.inspect",
                "desktop.firefox_tabs",
                "desktop.find_apps",
                "desktop.launch_app",
                "desktop.open_url",
                "desktop.open_browser_tab"
            }),
            child_permission_resolver=lambda sid: frozenset({
                "system.storage"
            }),
            enable_delegation=True,
            events=events,
            max_iterations=10,
            max_tokens=2048
        )

        runtime = RuntimeManager(factory, events)
        scheduler = TaskScheduler(runtime, events)

        controller = InterfaceController(
            memory,
            runtime,
            scheduler,
            events
        )

        router = RequestRouter(controller)
        server = GatewayServer(router, args.socket)

        worker = Thread(
            target=server.serve_forever,
            daemon=True
        )

        worker.start()

        print("\n=== NOODLE CORE SERVICE ===", flush=True)
        print("Model:", args.model, flush=True)
        print("Socket:", server.path, flush=True)
        print("Status: READY", flush=True)

        while not stop.wait(0.5):
            if not worker.is_alive():
                raise RuntimeError("Gateway stopped unexpectedly")

    finally:
        print("Noodle shutting down...", flush=True)

        if server is not None:
            if worker is not None and worker.is_alive():
                server.shutdown()
                worker.join(timeout=5)

            server.server_close()

        if scheduler is not None:
            scheduler.close()

        if runtime is not None:
            print(
                "Runtime shutdown errors:",
                runtime.close(),
                flush=True
            )

        if bridge is not None:
            bridge.close()

        if memory is not None:
            memory.close()

        print("Noodle service stopped.", flush=True)


if __name__ == "__main__":
    main()
