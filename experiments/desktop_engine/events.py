import pyatspi
import time
import json
from collections import deque


class DesktopEventMonitor:

    EVENT_TYPES = (
        "window:activate",
        "window:deactivate",
        "window:create",
        "window:destroy",
        "object:state-changed:focused",
        "object:state-changed:selected",
    )

    def __init__(self):
        self.events = deque(maxlen=200)
        self.active_app = None
        self.active_window = None
        self.event_count = 0
        self.running = False

    def handle_event(self, event):
        try:
            source = event.source
            app = source.getApplication()
            app_name = app.name if app else "unknown"

            # Restrict initial monitoring to test applications.
            if app_name.lower() not in ("firefox", "dolphin"):
                return

            event_type = event.type

            if (
                event_type.startswith("object:state-changed")
                and not event.detail1
            ):
                return

            role = source.getRoleName()

            # Avoid collecting text field contents.
            name = ""
            if role in ("frame", "window", "page tab"):
                name = (source.name or "")[:150]

            if event_type == "window:activate":
                self.active_app = app_name
                self.active_window = name

            elif event_type in (
                "window:deactivate",
                "window:destroy"
            ):
                if self.active_app == app_name:
                    self.active_app = None
                    self.active_window = None

            record = {
                "timestamp": round(time.time(), 3),
                "event": event_type,
                "application": app_name,
                "role": role,
                "name": name
            }

            self.events.append(record)
            self.event_count += 1

            print(json.dumps(record), flush=True)

        except Exception as error:
            print("Event error:", error, flush=True)

    def start(self):
        self.running = True

        pyatspi.Registry.registerEventListener(
            self.handle_event,
            *self.EVENT_TYPES
        )

        print("Desktop monitoring started.")
        print("Monitoring Firefox and Dolphin.")
        print("Press Ctrl+C to stop.", flush=True)

        try:
            pyatspi.Registry.start()
        finally:
            self.stop()

    def stop(self):
        if not self.running:
            return

        self.running = False

        pyatspi.Registry.deregisterEventListener(
            self.handle_event,
            *self.EVENT_TYPES
        )

        pyatspi.Registry.stop()

        print("\nEvents received:", self.event_count)


if __name__ == "__main__":
    monitor = DesktopEventMonitor()

    try:
        monitor.start()
    except KeyboardInterrupt:
        monitor.stop()
