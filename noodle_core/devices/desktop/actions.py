"""Restricted native desktop actions."""

import time

from tools.built_in.desktop import DesktopTools
from noodle_core.devices.desktop.tabs import FirefoxTabCollector


class DesktopActions:

    def __init__(self, engine):
        self.engine = engine
        self.tabs = FirefoxTabCollector()

        # Authorization must be enforced before calling these handlers.
        self.native = DesktopTools(
            approve=lambda title, detail: False,
            routine_allowed=lambda title: True
        )

    def launch_app(self, app_id):
        result = self.native.open_app(app_id)

        return {
            "status": "error" if "error" in result else "dispatched",
            "verified": False,
            "data": result,
            "error": result.get("error")
        }

    def open_url(self, url):
        if " | " in url:
            return {
                "status": "error",
                "verified": False,
                "error": "Only a direct HTTP(S) URL is accepted"
            }

        result = self.native.open_url(url)

        return {
            "status": "error" if "error" in result else "dispatched",
            "verified": False,
            "data": result,
            "error": result.get("error")
        }

    def open_browser_tab(self):
        before = self.tabs.collect()

        if not before["complete"]:
            return {
                "status": "unavailable",
                "verified": False,
                "error": "Cannot establish a complete Firefox baseline"
            }

        snapshot = self.engine.accessibility.inspect("Firefox")

        matches = [
            control for control in snapshot["controls"]
            if control["role"] == "button"
            and control["name"].startswith("Open a new tab")
            and control["enabled"]
            and "press" in control["actions"]
        ]

        if len(matches) != 1:
            return {
                "status": "unavailable",
                "verified": False,
                "error": "New Tab button unavailable or ambiguous"
            }

        execution = self.engine.accessibility.activate(
            matches[0]["id"],
            "press"
        )

        if not execution["accepted"]:
            return {
                "status": "rejected",
                "verified": False,
                "data": execution
            }

        deadline = time.monotonic() + 3
        after = None

        while time.monotonic() < deadline:
            after = self.tabs.collect()

            if (
                after["complete"]
                and after["tab_count"] == before["tab_count"] + 1
            ):
                return {
                    "status": "success",
                    "verified": True,
                    "data": {
                        "before": before["tab_count"],
                        "after": after["tab_count"],
                        "tabs": after["tabs"]
                    }
                }

            time.sleep(0.1)

        return {
            "status": "unverified",
            "verified": False,
            "data": {
                "accepted": True,
                "before": before["tab_count"],
                "after": after["tab_count"] if after else None
            },
            "error": "Tab creation could not be verified"
        }
