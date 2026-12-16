import json

from noodle_core.integrations.tool_schema import build_tool_schema

from noodle_core.capabilities.registry import CapabilityRegistry
from noodle_core.execution.engine import ExecutionEngine
from noodle_core.security.policy import ExecutionContext
from noodle_core.adapters.system import SystemAdapter
from noodle_core.adapters.remote_desktop import RemoteDesktopAdapter


class HermesBridge:

    TOOLSET = "noodle_system"

    TOOLS = {
        "noodle_media_discover": "media.discover",
        "noodle_media_pause": "media.pause",
        "noodle_media_play": "media.play",
        "noodle_system_memory": "system.memory",
        "noodle_system_storage": "system.storage",
        "noodle_desktop_list_apps": "desktop.list_apps",
        "noodle_desktop_inspect": "desktop.inspect",
        "noodle_desktop_firefox_tabs": "desktop.firefox_tabs",
        "noodle_desktop_find_apps": "desktop.find_apps",
        "noodle_desktop_launch_app": "desktop.launch_app",
        "noodle_desktop_open_url": "desktop.open_url",
        "noodle_desktop_open_browser_tab": "desktop.open_browser_tab",
    }

    def __init__(self, session_id="hermes-test"):
        self.registry = CapabilityRegistry()
        SystemAdapter().register(self.registry)
        RemoteDesktopAdapter().register(self.registry)

        self.engine = ExecutionEngine(self.registry)

        self.context = ExecutionContext(
            session_id=session_id,
            authorized_capabilities=frozenset(
                self.TOOLS.values()
            )
        )

        self.calls = []
        self.registered = []

    def execute(self, capability, arguments):
        result = self.engine.execute(
            capability,
            arguments,
            self.context
        )

        self.calls.append(result)

        print(
            "[NOODLE]",
            capability,
            result["status"],
            result["elapsed_ms"],
            "ms",
            flush=True
        )

        return json.dumps(result)

    def make_handler(self, capability):
        def handler(args, **kwargs):
            return self.execute(capability, args)

        return handler

    def register(self):
        from tools.registry import registry

        existing = set(registry.get_all_tool_names())

        for name, capability in self.TOOLS.items():
            if name in existing:
                raise RuntimeError(f"Tool already exists: {name}")

        for name, capability in self.TOOLS.items():
            definition = self.registry.get(capability)

            registry.register(
                name=name,
                toolset=self.TOOLSET,
                schema={
                    "name": name,
                    "description": definition.description,
                    "parameters": build_tool_schema(definition)
                },
                handler=self.make_handler(capability),
                emoji="💻"
            )

            self.registered.append(name)

    def close(self):
        from tools.registry import registry

        for name in self.registered:
            registry.deregister(name)

        self.registered.clear()
