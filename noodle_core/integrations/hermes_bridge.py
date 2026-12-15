import json

from noodle_core.capabilities.registry import CapabilityRegistry
from noodle_core.execution.engine import ExecutionEngine
from noodle_core.security.policy import ExecutionContext
from noodle_core.adapters.system import SystemAdapter


class HermesBridge:

    TOOLSET = "noodle_system"

    TOOLS = {
        "noodle_system_memory": "system.memory",
        "noodle_system_storage": "system.storage",
    }

    def __init__(self, session_id="hermes-test"):
        self.registry = CapabilityRegistry()
        SystemAdapter().register(self.registry)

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
                    "parameters": {
                        "type": "object",
                        "properties": {},
                        "required": [],
                        "additionalProperties": False
                    }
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
