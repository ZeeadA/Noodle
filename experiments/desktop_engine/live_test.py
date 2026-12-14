import json

from .events import DesktopEventMonitor
from .state import DesktopState


class LiveMonitor(DesktopEventMonitor):

    def __init__(self):
        super().__init__()
        self.state = DesktopState()

    def handle_event(self, event):
        previous = self.event_count

        super().handle_event(event)

        if self.event_count == previous:
            return

        record = self.events[-1]

        if self.state.update(record):
            print(
                "STATE:",
                json.dumps(self.state.snapshot()),
                flush=True
            )


if __name__ == "__main__":
    monitor = LiveMonitor()

    try:
        monitor.start()
    except KeyboardInterrupt:
        monitor.stop()

    print("\n=== FINAL DESKTOP STATE ===")
    print(json.dumps(
        monitor.state.snapshot(),
        indent=2
    ))
