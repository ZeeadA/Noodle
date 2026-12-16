from noodle_core.security.action_scope import resolve_authorized_target
from uuid import uuid4

from noodle_core.security.action_scope import authorize_action
from noodle_core.capabilities.validation import validate_parameters
import json

from dataclasses import dataclass
from threading import RLock

from noodle_core.integrations.hermes_bridge import HermesBridge
from noodle_core.security.policy import ExecutionContext


@dataclass(frozen=True)
class AgentBinding:
    agent: object
    conversation_id: str
    permissions: frozenset
    child_permissions: frozenset


class SharedHermesBridge(HermesBridge):

    def __init__(self, events):
        super().__init__()

        self.events = events
        self.lock = RLock()
        self.bindings = {}
        self.closed = False

    def bind_parent(
        self,
        agent,
        conversation_id,
        permissions,
        child_permissions=()
    ):
        permissions = frozenset(permissions)
        child_permissions = frozenset(child_permissions)

        available = frozenset(self.TOOLS.values())

        if not permissions <= available:
            raise ValueError("Unknown capability")

        if not child_permissions <= permissions:
            raise ValueError("Child permissions exceed parent scope")

        if agent.session_id != conversation_id:
            raise ValueError("Session identity mismatch")

        with self.lock:
            if self.closed:
                raise RuntimeError("Bridge closed")

            if conversation_id in self.bindings:
                raise RuntimeError("Conversation already registered")

            self.bindings[conversation_id] = AgentBinding(
                agent,
                conversation_id,
                permissions,
                child_permissions
            )

    def unbind_parent(self, conversation_id, agent):
        with self.lock:
            binding = self.bindings.get(conversation_id)

            if binding is None or binding.agent is not agent:
                return False

            self.bindings.pop(conversation_id)
            return True

    def resolve_identity(self, metadata):
        from agent.delegation_context import (
            is_delegated_child_context
        )
        from agent.subagents import registry as live

        session = metadata.get("session_id")
        task = metadata.get("task_id")
        conversation = metadata.get("conversation_id")

        if self.closed:
            raise PermissionError("Bridge closed")

        binding = self.bindings.get(conversation)

        if binding is None or not session:
            raise PermissionError("Unknown conversation")

        if not is_delegated_child_context():
            if session != binding.agent.session_id:
                raise PermissionError("Parent session mismatch")

            return binding, "parent", binding.permissions

        with live._active_subagents_lock:
            record = live._active_subagents.get(task)

            if not record:
                raise PermissionError("Child is not active")

            child = record.get("agent")

            if getattr(child, "session_id", None) != session:
                raise PermissionError("Child session mismatch")

            if record.get("owner_agent_session_id") != conversation:
                raise PermissionError("Child ownership mismatch")

            ref = getattr(child, "_delegate_parent_ref", None)

            if not callable(ref) or ref() is not binding.agent:
                raise PermissionError("Invalid child lineage")

        return (
            binding,
            "subagent",
            binding.permissions & binding.child_permissions
        )

    def execute(self, capability, arguments):
        raise PermissionError("Agent identity required")

    def make_handler(self, capability):

        def handler(args, **kwargs):
            with self.lock:
                try:
                    binding, role, permissions = (
                        self.resolve_identity(kwargs)
                    )

                    context = ExecutionContext(
                        session_id=kwargs["session_id"],
                        authorized_capabilities=permissions
                    )

                    action_targets = {
                        "media.pause": "player",
                        "media.play": "player",
                        "desktop.launch_app": "app_id",
                        "desktop.open_url": "url",
                        "desktop.open_browser_tab": None
                    }

                    if capability in action_targets:
                        if role != "parent":
                            raise PermissionError(
                                "Desktop actions require the parent agent"
                            )

                        definition = self.registry.get(capability)

                        decision = self.engine.broker.evaluate(
                            definition, context
                        )

                        if not decision.allowed:
                            raise PermissionError(decision.reason)

                        try:
                            args = validate_parameters(
                                definition.parameters, args
                            )
                        except Exception as exc:
                            raise PermissionError(
                                "Invalid action parameters"
                            ) from exc

                        target_key = action_targets[capability]

                        target = (
                            args[target_key]
                            if target_key is not None
                            else "Firefox"
                        )

                        target = resolve_authorized_target(
                            binding.conversation_id,
                            capability,
                            target
                        )

                        if target_key is not None:
                            args[target_key] = target

                        authorized = authorize_action(
                            binding.conversation_id,
                            capability,
                            target
                        )

                        print(
                            "[ACTION AUTH]",
                            capability,
                            repr(target)[:300],
                            "allowed" if authorized else "denied",
                            flush=True
                        )

                        if not authorized:
                            raise PermissionError(
                                "Action not authorized by the current request"
                            )

                    execution_id = uuid4().hex

                    self.events.publish(
                        "tool.started",
                        "hermes",
                        binding.conversation_id,
                        {
                            "execution_id": execution_id,
                            "capability": capability,
                            "role": role,
                            "agent_session_id": kwargs["session_id"],
                            "agent_task_id": kwargs.get("task_id")
                        }
                    )

                    result = self.engine.execute(
                        capability, args, context
                    )

                except PermissionError as exc:
                    return json.dumps({
                        "capability": capability,
                        "status": "denied",
                        "verified": False,
                        "error": str(exc),
                        "data": None
                    })

                result["agent"] = {
                    "role": role,
                    "session_id": kwargs["session_id"],
                    "task_id": kwargs.get("task_id"),
                    "conversation_id": binding.conversation_id
                }

                self.events.publish(
                    "tool.finished",
                    "hermes",
                    binding.conversation_id,
                    {
                        "execution_id": execution_id,
                        "agent_session_id": kwargs["session_id"],
                        "agent_task_id": kwargs.get("task_id"),
                        "elapsed_ms": result.get("elapsed_ms"),
                        "capability": capability,
                        "status": result["status"],
                        "verified": result["verified"],
                        "role": role
                    }
                )

                return json.dumps(result)

        return handler

    def close(self):
        with self.lock:
            self.closed = True
            self.bindings.clear()
            super().close()
