from threading import RLock

from experiments.desktop_engine.engine import DesktopEngine
from experiments.desktop_engine.registry import DesktopToolRegistry


class DesktopRouter:

    def __init__(self):
        self.engine = DesktopEngine()
        self.registry = DesktopToolRegistry(self.engine)
        self.lock = RLock()

    def dispatch(self, request):
        request_id = request.get("id")

        def success(result):
            return {
                "id": request_id,
                "ok": True,
                "result": result
            }

        def error(code, message):
            return {
                "id": request_id,
                "ok": False,
                "error": {
                    "code": code,
                    "message": message
                }
            }

        method = request.get("method")
        params = request.get("params", {})

        if not isinstance(request_id, str) or not request_id:
            return error("invalid_request", "Invalid request ID")

        if not isinstance(params, dict):
            return error("invalid_params", "Expected an object")

        try:
            with self.lock:
                if method == "system.ping":
                    if params:
                        return error("invalid_params", "Unexpected parameters")

                    return success({
                        "service": "noodle.desktop",
                        "status": "ready",
                        "protocol_version": 1
                    })

                if method == "desktop.capabilities":
                    if params:
                        return error("invalid_params", "Unexpected parameters")

                    return success({
                        "application_discovery": True,
                        "accessibility_inspection": True,
                        "supported_applications": [
                            "Firefox", "Dolphin"
                        ],
                        "inspection_views": [
                            "overview", "tabs",
                            "controls", "search"
                        ],
                        "semantic_actions": False,
                        "verified_actions": [],
                        "text_reading": False,
                        "text_writing": False,
                        "event_monitoring": False,
                        "visual_control": False,
                        "keyboard_injection": False,
                        "mode": "read_only"
                    })

                if method == "desktop.list_apps":
                    result = self.registry.execute(
                        "list_apps", params
                    )

                elif method == "desktop.inspect":
                    result = self.registry.execute(
                        "inspect",
                        {
                            "view": "overview",
                            "query": "",
                            **params
                        }
                    )

                else:
                    return error(
                        "method_not_found",
                        "Unsupported desktop operation"
                    )

                return success(result)

        except Exception as exc:
            return error("operation_failed", str(exc))
