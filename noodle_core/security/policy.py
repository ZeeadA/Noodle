from dataclasses import dataclass


@dataclass(frozen=True)
class Authorization:
    allowed: bool
    requires_approval: bool
    reason: str


@dataclass(frozen=True)
class ExecutionContext:
    session_id: str
    device: str = "local"
    authorized_capabilities: frozenset[str] = frozenset()
    approved_capabilities: frozenset[str] = frozenset()


class PermissionBroker:

    def evaluate(self, capability, context):
        level = capability.permission
        name = capability.name

        if capability.device != context.device:
            return Authorization(
                False, False, "Device not authorized"
            )

        if level not in ("read_only", "routine", "sensitive"):
            return Authorization(
                False, False, "Restricted or unknown permission"
            )

        if name not in context.authorized_capabilities:
            return Authorization(
                False, False, "Capability outside authorized scope"
            )

        if level in ("read_only", "routine"):
            return Authorization(
                True, False, "Authorized capability"
            )

        if name in context.approved_capabilities:
            return Authorization(
                True, False, "Explicit approval granted"
            )

        return Authorization(
            False, True, "Explicit approval required"
        )
