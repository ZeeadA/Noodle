from noodle_core.capabilities.registry import (
    Capability, ExecutionResult
)


class Coordinator:

    def __init__(self, runtime, specialists):
        self.runtime = runtime
        self.specialists = specialists

    def run(self, prompt, context):
        from noodle_core.capabilities.registry import (
            CapabilityRegistry
        )
        from noodle_core.execution.engine import ExecutionEngine
        from noodle_core.agents.runtime import AgentRuntime

        registry = CapabilityRegistry()

        def delegate(agent, task):
            result = self.specialists.delegate(
                agent, task, context
            )

            return ExecutionResult(
                status=result["status"],
                verified=False,
                data=result
            )

        agents = self.specialists.discover()

        registry.register(Capability(
            name="agent.delegate",
            description=(
                "Delegate a task to a specialist. "
                "Available specialists: " +
                "; ".join(
                    a["name"] + ": " + a["description"]
                    for a in agents
                )
            ),
            handler=delegate,
            permission="routine",
            parameters={
                "agent": {
                    "type": "string",
                    "required": True,
                    "enum": [a["name"] for a in agents]
                },
                "task": {
                    "type": "string",
                    "required": True,
                    "max_length": 2000
                }
            }
        ))

        coordinator = AgentRuntime(
            self.runtime.model,
            registry,
            ExecutionEngine(
                registry, self.runtime.engine.broker
            ),
            self.runtime.events
        )

        return coordinator.run(
            prompt,
            context,
            max_rounds=4,
            instructions=(
                "You are the coordinating agent. "
                "Delegate specialist work to the appropriate "
                "agent and summarize its findings. "
                "Do not invent specialist results."
            )
        )
