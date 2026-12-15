from dataclasses import dataclass, field
from typing import Callable, Any


@dataclass(frozen=True)
class Capability:
    name: str
    description: str
    handler: Callable
    provider: str = "native"
    device: str = "local"
    permission: str = "restricted"
    parameters: dict = field(default_factory=dict)


@dataclass
class ExecutionResult:
    status: str
    verified: bool = False
    data: Any = None
    error: str | None = None


class CapabilityRegistry:
    def __init__(self):
        self._capabilities = {}

    def register(self, capability: Capability):
        if capability.name in self._capabilities:
            raise ValueError(
                f"Duplicate capability: {capability.name}"
            )
        self._capabilities[capability.name] = capability

    def get(self, name):
        if name not in self._capabilities:
            raise KeyError(f"Unknown capability: {name}")
        return self._capabilities[name]

    def discover(self, provider=None, device=None):
        return [
            {
                "name": c.name,
                "description": c.description,
                "provider": c.provider,
                "device": c.device,
                "permission": c.permission,
                "parameters": c.parameters,
            }
            for c in self._capabilities.values()
            if (provider is None or c.provider == provider)
            and (device is None or c.device == device)
        ]

    def unregister(self, name):
        self._capabilities.pop(name)
