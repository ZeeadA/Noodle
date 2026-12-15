from time import perf_counter

from noodle_core.capabilities.registry import ExecutionResult
from noodle_core.capabilities.validation import validate_parameters
from noodle_core.security.policy import PermissionBroker


class ExecutionEngine:

    def __init__(self, registry, broker=None):
        self.registry = registry
        self.broker = broker or PermissionBroker()

    def execute(self, name, arguments, context):
        started = perf_counter()

        def response(status, verified=False, data=None, error=None):
            return {
                "capability": name,
                "status": status,
                "verified": verified,
                "data": data,
                "error": error,
                "elapsed_ms": round(
                    (perf_counter() - started) * 1000, 3
                )
            }

        try:
            capability = self.registry.get(name)

            authorization = self.broker.evaluate(
                capability, context
            )

            if not authorization.allowed:
                status = (
                    "approval_required"
                    if authorization.requires_approval
                    else "denied"
                )

                return response(
                    status, error=authorization.reason
                )

            validated = validate_parameters(
                capability.parameters, arguments
            )

            result = capability.handler(**validated)

            if isinstance(result, ExecutionResult):
                return response(
                    result.status,
                    result.verified,
                    result.data,
                    result.error
                )

            return response("completed", data=result)

        except Exception as exc:
            return response(
                "error",
                error=f"{type(exc).__name__}: {exc}"
            )
