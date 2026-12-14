import time
from collections import deque


class DesktopState:

    def __init__(self):
        self.active_app = None
        self.active_window = None
        self.focused_role = None
        self.selected_tabs = {}
        self.recent_events = deque(maxlen=100)

        self.received = 0
        self.duplicates = 0
        self.last_key = None
        self.last_time = 0
        self.updated_at = None

    def update(self, event):
        self.received += 1

        kind = event["event"]
        app = event["application"]
        role = event["role"]
        name = event["name"]

        now = time.monotonic()

        key = (kind, app, role, name)

        if kind == "window:activate":
            if key == self.last_key:
                if now - self.last_time < 0.05:
                    self.duplicates += 1
                    return False

        self.last_key = key
        self.last_time = now

        if kind == "window:activate":
            self.active_app = app
            self.active_window = name
            self.focused_role = None

        elif kind in (
            "window:deactivate",
            "window:destroy"
        ):
            if (
                self.active_app == app
                and self.active_window == name
            ):
                self.active_app = None
                self.active_window = None
                self.focused_role = None

        elif kind == "object:state-changed:focused":
            if self.active_app != app:
                self.active_window = None

            self.active_app = app
            self.focused_role = role

        elif kind == "object:state-changed:selected":
            if role == "page tab":
                self.selected_tabs[app] = name

        self.recent_events.append(event)
        self.updated_at = time.time()

        return True

    def snapshot(self):
        return {
            "active_application": self.active_app,
            "active_window": self.active_window,
            "focused_role": self.focused_role,
            "selected_tabs": dict(self.selected_tabs),
            "events_received": self.received,
            "duplicates_filtered": self.duplicates,
            "last_update": self.updated_at
        }
