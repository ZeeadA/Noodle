import os

from pathlib import Path

from noodle_core.gateway.client import GatewayClient
from noodle_core.capabilities.registry import (
    Capability,
    ExecutionResult
)


class RemoteDesktopAdapter:

    def __init__(self, socket_path=None):
        if socket_path is None:
            runtime = Path(
                os.environ.get(
                    "XDG_RUNTIME_DIR",
                    f"/run/user/{os.getuid()}"
                )
            )

            socket_path = runtime / "noodle" / "desktop.sock"

        self.client = GatewayClient(
            path=str(socket_path),
            timeout=10
        )

    def request(self, method, **params):
        try:
            result = self.client.call(method, **params)

            if not isinstance(result, dict):
                raise ValueError("Invalid desktop response")

            status = result.get("status", "error")

            return ExecutionResult(
                status=status,
                verified=False,
                data=result.get("data", result),
                error=result.get("error")
            )

        except Exception as exc:
            return ExecutionResult(
                status="error",
                verified=False,
                error=str(exc)
            )

    def firefox_tabs(self):
        return self.request("desktop.firefox_tabs")

    def list_apps(self):
        return self.request("desktop.list_apps")

    def inspect(self, application, view="overview", query=""):
        return self.request(
            "desktop.inspect",
            application=application,
            view=view,
            query=query
        )

    def register(self, registry):
        registry.register(Capability(
            name="desktop.firefox_tabs",
            description=(
                "Get the current Firefox browser tabs, their titles, "
                "selected tab and exact observed tab count. "
                "Always use this tool for questions about open Firefox "
                "tabs or how many tabs are open. "
                "Report tab_count exactly when complete is true. "
                "When complete is false, report the observation as incomplete. "
                "Do not count buttons or other interface controls as tabs."
            ),
            handler=self.firefox_tabs,
            provider="noodle.desktop",
            permission="read_only"
        ))

        registry.register(Capability(
            name="desktop.list_apps",
            description=(
                "Discover applications registered with "
                "the local desktop accessibility system. "
                "This is not a complete process list."
            ),
            handler=self.list_apps,
            provider="noodle.desktop",
            permission="read_only"
        ))

        registry.register(Capability(
            name="desktop.inspect",
            description=(
                "Inspect Firefox or Dolphin using desktop "
                "accessibility. Retrieve application controls, "
                "an overview, or search for a named control. "
                "Do not use this tool to count Firefox tabs. "
                "Use noodle_desktop_firefox_tabs instead. "
                "Search matches are interface controls, not tab counts. "
                "Results may be incomplete if the tree is truncated."
            ),
            handler=self.inspect,
            provider="noodle.desktop",
            permission="read_only",
            parameters={
                "application": {
                    "type": "string",
                    "required": True,
                    "enum": ["Firefox", "Dolphin"],
                    "description": "Application to inspect"
                },
                "view": {
                    "type": "string",
                    "enum": [
                        "overview", "tabs",
                        "controls", "search"
                    ],
                    "description": "Type of inspection"
                },
                "query": {
                    "type": "string",
                    "max_length": 150,
                    "description": (
                        "Control name to search for "
                        "when using the search view"
                    )
                }
            }
        ))
