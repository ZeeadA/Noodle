from noodle_core.devices.desktop.tabs import FirefoxTabCollector
from threading import RLock
from noodle_core.devices.desktop.media import MediaController
from noodle_core.devices.desktop.actions import DesktopActions
from noodle_core.security.desktop_auth import verify_token
from noodle_core.capabilities.validation import validate_parameters
from tools.built_in.desktop import find_app

from experiments.desktop_engine.engine import DesktopEngine
from experiments.desktop_engine.registry import DesktopToolRegistry


class DesktopRouter:

    def __init__(self):
        self.engine = DesktopEngine()
        self.registry = DesktopToolRegistry(self.engine)
        self.actions = DesktopActions(self.engine)
        self.media = MediaController()
        self.lock = RLock()
        self.engine.start_awareness()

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
                        "semantic_actions": True,
                        "verified_actions": [
                            "open_browser_tab",
                            "media.pause",
                            "media.play"
                        ],
                        "media_discovery": True,
                        "text_reading": False,
                        "text_writing": False,
                        "event_monitoring": self.engine.awareness.running,
                        "recent_events": True,
                        "visual_control": False,
                        "keyboard_injection": False,
                        "mode": "authenticated_actions"
                    })

                if method == "desktop.state":
                    if params:
                        return error(
                            "invalid_params",
                            "Unexpected parameters"
                        )

                    return success(
                        self.engine.execute("desktop_state")
                    )

                if method == "desktop.recent_events":
                    if params:
                        return error(
                            "invalid_params",
                            "Unexpected parameters"
                        )

                    awareness = self.engine.awareness

                    with awareness.lock:
                        return success({
                            "status": "success",
                            "data": {
                                "monitor_running": awareness.running,
                                "monitor_errors": awareness.errors,
                                "events": list(
                                    awareness.state.recent_events
                                )[-30:]
                            }
                        })

                if method == "media.discover":
                    if params:
                        return error(
                            "invalid_params",
                            "Unexpected parameters"
                        )
                    return success(self.media.discover())

                player_schema = {
                    "player": {
                        "type": "string",
                        "required": True,
                        "max_length": 255
                    }
                }

                action_methods = {
                    "media.pause": (
                        lambda player: self.media.control(player, "pause"),
                        player_schema
                    ),
                    "media.play": (
                        lambda player: self.media.control(player, "play"),
                        player_schema
                    ),
                    "desktop.launch_app": (
                        self.actions.launch_app,
                        {
                            "app_id": {
                                "type": "string",
                                "required": True,
                                "max_length": 250
                            }
                        }
                    ),
                    "desktop.open_url": (
                        self.actions.open_url,
                        {
                            "url": {
                                "type": "string",
                                "required": True,
                                "max_length": 4096
                            }
                        }
                    ),
                    "desktop.open_browser_tab": (
                        self.actions.open_browser_tab,
                        {}
                    )
                }

                if method in action_methods:
                    arguments = dict(params)
                    token = arguments.pop("_auth", None)

                    if not verify_token(token):
                        return error(
                            "unauthorized",
                            "Desktop action authentication required"
                        )

                    handler, schema = action_methods[method]

                    try:
                        validated = validate_parameters(
                            schema, arguments
                        )
                    except ValueError as exc:
                        return error("invalid_params", str(exc))

                    return success(handler(**validated))

                if method == "desktop.find_apps":
                    query = params.get("query")

                    if (
                        set(params) != {"query"}
                        or not isinstance(query, str)
                        or len(query) > 150
                    ):
                        return error(
                            "invalid_params",
                            "Expected application search query"
                        )

                    return success({
                        "status": "success",
                        "data": find_app(query)
                    })

                if method == "desktop.firefox_tabs":
                    if params:
                        return error(
                            "invalid_params",
                            "Unexpected parameters"
                        )

                    return success(
                        FirefoxTabCollector().collect()
                    )

                if method == "desktop.list_apps":
                    result = self.registry.execute(
                        "list_apps", params
                    )

                elif method == "desktop.inspect":
                    if (
                        params.get("application") == "Firefox"
                        and params.get("view") == "tabs"
                        and not params.get("query")
                        and set(params) <= {"application", "view", "query"}
                    ):
                        result = FirefoxTabCollector().collect()
                        result["view"] = "tabs"
                        result["observation_note"] = (
                            "tab_count is the number of observed Firefox tabs. "
                            "If complete is true, report that count exactly. "
                            "If complete is false, the total is uncertain."
                        )
                    else:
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
