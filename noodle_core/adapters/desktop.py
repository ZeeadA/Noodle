from noodle_core.capabilities.registry import (
    Capability, ExecutionResult
)


class DesktopAdapter:

    def __init__(self):
        self._engine = None

    def engine(self):
        if self._engine is None:
            from experiments.desktop_engine.engine import (
                DesktopEngine
            )
            self._engine = DesktopEngine()

        return self._engine

    def list_apps(self):
        result = self.engine().execute("list_apps")

        return ExecutionResult(
            status=result["status"],
            verified=False,
            data=result.get("data"),
            error=result.get("error")
        )

    def inspect(self, application, view="overview", query=""):
        from experiments.desktop_engine.registry import (
            DesktopToolRegistry
        )

        registry = DesktopToolRegistry(self.engine())

        result = registry.execute(
            "inspect",
            {
                "application": application,
                "view": view,
                "query": query
            }
        )

        return ExecutionResult(
            status=result["status"],
            verified=False,
            data=result.get("data"),
            error=result.get("error")
        )

    def register(self, registry):
        registry.register(Capability(
            name="desktop.inspect",
            description="Inspect accessible application controls",
            handler=self.inspect,
            provider="noodle.desktop",
            permission="read_only",
            parameters={
                "application": {
                    "type": "string",
                    "required": True,
                    "enum": ["Firefox", "Dolphin"]
                },
                "view": {
                    "type": "string",
                    "enum": ["overview", "tabs", "controls", "search"]
                },
                "query": {
                    "type": "string",
                    "max_length": 150
                }
            }
        ))
