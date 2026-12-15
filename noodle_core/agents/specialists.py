from dataclasses import dataclass
from uuid import uuid4

from noodle_core.security.policy import ExecutionContext


@dataclass(frozen=True)
class Specialist:
    name: str
    description: str
    instructions: str
    capabilities: frozenset[str]


class SpecialistManager:

    def __init__(self, runtime):
        self.runtime = runtime
        self.specialists = {}

    def register(self, specialist):
        if specialist.name in self.specialists:
            raise ValueError("Duplicate specialist")

        self.specialists[specialist.name] = specialist

    def discover(self):
        return [
            {
                "name": agent.name,
                "description": agent.description,
                "capabilities": sorted(agent.capabilities)
            }
            for agent in self.specialists.values()
        ]

    def delegate(self, name, task, parent_context):
        if name not in self.specialists:
            raise ValueError("Unknown specialist")

        specialist = self.specialists[name]

        allowed = (
            specialist.capabilities
            & parent_context.authorized_capabilities
        )

        context = ExecutionContext(
            session_id=parent_context.session_id,
            device=parent_context.device,
            authorized_capabilities=allowed,
            approved_capabilities=frozenset()
        )

        delegation_id = uuid4().hex

        self.runtime.events.publish(
            "agent.delegated",
            "coordinator",
            context.session_id,
            {
                "agent": name,
                "delegation_id": delegation_id
            }
        )

        result = self.runtime.run(
            task,
            context,
            max_rounds=4,
            instructions=specialist.instructions
        )

        self.runtime.events.publish(
            "agent.returned",
            name,
            context.session_id,
            {
                "delegation_id": delegation_id,
                "status": result["status"]
            }
        )

        return result
