import json
from threading import RLock

from noodle_core.integrations.hermes_bridge import HermesBridge
from noodle_core.security.policy import ExecutionContext


class AuthorizedHermesBridge(HermesBridge):

    def __init__(self):
        super().__init__()
        self.parent = None
        self.lock = RLock()

        self.parent_permissions = frozenset({
            "system.memory",
            "system.storage"
        })

        self.child_permissions = frozenset({
            "system.storage"
        })

    def bind_parent(self, agent):
        with self.lock:
            if self.parent is not None:
                raise RuntimeError("Parent already bound")
            self.parent = agent

    def resolve_identity(self, metadata):
        from agent.delegation_context import (
            is_delegated_child_context
        )
        from agent.subagents import registry as live

        session = metadata.get("session_id")
        task = metadata.get("task_id")
        conversation = metadata.get("conversation_id")

        if self.parent is None:
            raise PermissionError("No trusted parent")

        root = self.parent.session_id

        if not session or conversation != root:
            raise PermissionError("Invalid conversation identity")

        if not is_delegated_child_context():
            if session != root:
                raise PermissionError("Unknown parent session")

            return "parent", self.parent_permissions

        with live._active_subagents_lock:
            record = live._active_subagents.get(task)

            if not record:
                raise PermissionError("Child is not active")

            child = record.get("agent")

            if getattr(child, "session_id", None) != session:
                raise PermissionError("Child session mismatch")

            if record.get("owner_agent_session_id") != root:
                raise PermissionError("Child ownership mismatch")

            ref = getattr(child, "_delegate_parent_ref", None)

            if not callable(ref) or ref() is not self.parent:
                raise PermissionError("Untrusted parent lineage")

        return (
            "subagent",
            self.parent_permissions & self.child_permissions
        )

    def make_handler(self, capability):

        def handler(args, **kwargs):
            try:
                role, permissions = self.resolve_identity(kwargs)

                context = ExecutionContext(
                    session_id=kwargs["session_id"],
                    authorized_capabilities=permissions
                )

                result = self.engine.execute(
                    capability, args, context
                )

            except PermissionError as exc:
                role = "untrusted"
                result = {
                    "capability": capability,
                    "status": "denied",
                    "verified": False,
                    "error": str(exc),
                    "data": None
                }

            result["agent"] = {
                "role": role,
                "session_id": kwargs.get("session_id"),
                "task_id": kwargs.get("task_id"),
                "conversation_id": kwargs.get("conversation_id")
            }

            with self.lock:
                self.calls.append(result)

            print("[NOODLE]", json.dumps(result), flush=True)

            return json.dumps(result)

        return handler
