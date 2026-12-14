import time

from .accessibility import AccessibilityEngine
from .text import TextController
from .verified_actions import VerifiedActions
from .awareness import DesktopAwareness
from .verification import execute_and_verify


class DesktopEngine:

    def __init__(self):
        self.accessibility = AccessibilityEngine()
        self.text = TextController(self.accessibility)
        self.verified_actions = VerifiedActions(self.accessibility)
        self.awareness = DesktopAwareness()

    def start_awareness(self):
        self.awareness.start()

    def stop_awareness(self):
        self.awareness.stop()

    def capabilities(self):
        return {
            "application_discovery": True,
            "accessibility": True,
            "semantic_actions": True,
            "verified_actions": ["open_browser_tab"],
            "text_reading": True,
            "text_writing": False,
            "event_monitoring": self.awareness.running,
            "visual_control": "not_connected",
            "keyboard_injection": False
        }

    def execute(self, operation, **params):
        start = time.perf_counter()

        result = {
            "operation": operation,
            "status": "success",
            "verified": False,
            "data": None,
            "error": None
        }

        try:
            if operation == "capabilities":
                result["data"] = self.capabilities()

            elif operation == "list_apps":
                result["data"] = self.accessibility.list_apps()

            elif operation == "inspect":
                result["data"] = self.accessibility.inspect(
                    params["application"]
                )

            elif operation == "activate":
                action = self.accessibility.activate(
                    params["element_id"],
                    params["action"]
                )
                result["data"] = action
                result["status"] = (
                    "unverified" if action["accepted"]
                    else "rejected"
                )

            elif operation == "open_browser_tab":
                snapshot = self.accessibility.inspect("Firefox")

                matches = [
                    c for c in snapshot["controls"]
                    if c["role"] == "button"
                    and c["name"].startswith("Open a new tab")
                    and c["enabled"]
                    and "press" in c["actions"]
                ]

                if len(matches) != 1:
                    raise LookupError("New tab target is ambiguous or unavailable")

                action = self.verified_actions.activate_and_verify(
                    application="Firefox",
                    target_role="button",
                    target_name=matches[0]["name"],
                    action="press",
                    expected_role="page tab",
                    expected_delta=1
                )

                result["data"] = action
                result["status"] = action["status"]
                result["verified"] = action["verified"]
                result["error"] = action["error"]

            elif operation == "read_text":
                result["data"] = self.text.read(
                    params["element_id"]
                )

            elif operation == "desktop_state":
                result["data"] = self.awareness.snapshot()

            elif operation in ("type", "keyboard", "shortcut", "write_text"):
                raise PermissionError(
                    "Experimental text input is disabled"
                )

            else:
                raise ValueError(
                    f"Unsupported operation: {operation}"
                )

        except Exception as error:
            result["status"] = "error"
            result["error"] = {
                "type": type(error).__name__,
                "message": str(error)
            }

        result["elapsed_ms"] = round(
            (time.perf_counter() - start) * 1000, 2
        )

        return result
