import json
from threading import RLock

from noodle_core.integrations.hermes_bridge import HermesBridge
from noodle_core.security.policy import ExecutionContext


class TrackedHermesBridge(HermesBridge):

    def __init__(self, session_id="hermes-test"):
        super().__init__(session_id)
        self.lock = RLock()
        self.agent_contexts = {}

    def make_handler(self, capability):

        def handler(args, **kwargs):
            session = kwargs.get("session_id")
            task = kwargs.get("task_id")
            conversation = kwargs.get("conversation_id")

            if not isinstance(session, str) or not session:
                return json.dumps({
                    "status": "denied",
                    "error": "Missing runtime session identity"
                })

            identity = (session, task)

            with self.lock:
                if identity not in self.agent_contexts:
                    self.agent_contexts[identity] = ExecutionContext(
                        session_id=session,
                        authorized_capabilities=(
                            self.context.authorized_capabilities
                        )
                    )

                context = self.agent_contexts[identity]

            result = self.engine.execute(
                capability,
                args,
                context
            )

            result["agent"] = {
                "session_id": session,
                "task_id": task,
                "conversation_id": conversation,
                "role": (
                    "subagent"
                    if isinstance(task, str)
                    and task.startswith("sa-")
                    else "unknown"
                )
            }

            with self.lock:
                self.calls.append(result)

            print(
                "[NOODLE]",
                json.dumps(result),
                flush=True
            )

            return json.dumps(result)

        return handler
