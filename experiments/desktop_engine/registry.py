from .query import DesktopQuery


class DesktopToolRegistry:

    def __init__(self, engine):
        self.engine = engine
        self.query = DesktopQuery(engine)

        self.tools = {
            "list_apps": {
                "description": "Discover registered desktop applications.",
                "parameters": {},
                "method": "accessibility",
                "risk": "read_only"
            },
            "inspect": {
                "description": (
                    "Query application accessibility data. "
                    "Views: tabs, controls, search, overview. "
                    "Use search to find a specific button. "
                    "Set query to empty string for other views."
                ),
                "parameters": {
                    "application": "string",
                    "view": "string",
                    "query": "string"
                },
                "method": "accessibility",
                "risk": "read_only"
            },
            "desktop_state": {
                "description": "Retrieve the latest monitored desktop state.",
                "parameters": {},
                "method": "event_monitor",
                "risk": "read_only"
            },
            "open_browser_tab": {
                "description": "Open one Firefox tab and verify the result.",
                "parameters": {},
                "method": "accessibility",
                "risk": "low"
            }
        }

    def discover(self):
        return [
            {"name": name, **spec}
            for name, spec in self.tools.items()
        ]

    def execute(self, name, arguments=None):
        arguments = {} if arguments is None else arguments

        def error(message):
            return {
                "operation": name,
                "status": "error",
                "verified": False,
                "error": message
            }

        if name not in self.tools:
            return error("Tool is not registered")

        if not isinstance(arguments, dict):
            return error("Arguments must be an object")

        schema = self.tools[name]["parameters"]

        if set(arguments) != set(schema):
            return error("Invalid tool parameters")

        for key, kind in schema.items():
            value = arguments[key]

            if kind == "string":
                if not isinstance(value, str):
                    return error(f"{key} must be a string")

                if len(value) > 150 or (
                    key != "query" and not value.strip()
                ):
                    return error(f"Invalid {key}")

        if name == "inspect":
            if arguments["application"].lower() not in (
                "firefox", "dolphin"
            ):
                return error("Application outside experimental scope")

        if name == "inspect":
            return self.query.inspect(**arguments)

        return self.engine.execute(name, **arguments)
