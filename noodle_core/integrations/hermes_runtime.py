from noodle_core.integrations.hermes_progress import HermesProgressAdapter
from noodle_core.runtime.errors import TaskCancelled
from noodle_core.security.action_scope import action_scope

class HermesSession:

    def __init__(self, agent, conversation_id, memory, bridge=None):
        self.agent = agent
        self.bridge = bridge
        self.conversation_id = conversation_id
        self.memory = memory

    def chat(self, prompt):
        self.memory.create_conversation(
            self.conversation_id
        )

        history = self.memory.history(
            self.conversation_id,
            limit=40
        )

        with action_scope(self.conversation_id, prompt):
            result = self.agent.run_conversation(
                user_message=prompt,
                conversation_history=history
            )

        if isinstance(result, dict) and result.get("interrupted"):
            raise TaskCancelled("Generation interrupted")

        if not isinstance(result, dict):
            raise RuntimeError("Invalid Hermes response")

        if (
            not result.get("completed")
            or result.get("failed")
            or result.get("interrupted")
            or result.get("partial")
        ):
            raise RuntimeError(
                result.get("turn_exit_reason")
                or "Incomplete Hermes response"
            )

        answer = result.get("final_response")

        if not isinstance(answer, str) or not answer.strip():
            raise RuntimeError("Empty Hermes response")

        self.memory.add_turn(
            self.conversation_id,
            prompt,
            answer
        )

        return answer

    def interrupt(self):
        return self.agent.interrupt(hard_cancel=True)

    def close(self):
        if self.bridge is not None:
            self.bridge.unbind_parent(
                self.conversation_id,
                self.agent
            )

        self.agent.close()


class HermesRuntimeFactory:

    def __init__(
        self,
        memory,
        model="noodle-hermes:20b",
        base_url="http://127.0.0.1:11434/v1",
        bridge=None,
        permission_resolver=None,
        child_permission_resolver=None,
        enable_delegation=False,
        events=None,
        max_iterations=5,
        max_tokens=512
    ):
        self.memory = memory
        self.model = model
        self.base_url = base_url
        self.bridge = bridge
        self.permission_resolver = permission_resolver
        self.child_permission_resolver = child_permission_resolver
        self.enable_delegation = enable_delegation
        self.events = events
        self.max_iterations = max_iterations
        self.max_tokens = max_tokens

    def emit(self, conversation_id, event_type, data):
        if self.events is not None:
            self.events.publish(
                event_type,
                "hermes",
                conversation_id,
                data
            )

    def __call__(self, conversation_id):
        from run_agent import AIAgent

        agent = AIAgent(
            model=self.model,
            provider="custom",
            base_url=self.base_url,
            api_key="ollama",
            session_id=conversation_id,
            enabled_toolsets=(
                (["noodle_system"] if self.bridge is not None else [])
                + (["delegation"] if self.enable_delegation
                   and self.bridge is not None else [])
            ),
            quiet_mode=True,
            max_iterations=self.max_iterations,
            max_tokens=self.max_tokens,
            skip_memory=True,
            skip_context_files=True,
            skip_background_review=True,
            load_soul_identity=False,
            checkpoints_enabled=False,
            session_db=None,
            persistence=None,
            save_trajectories=False,
            verbose_logging=False,
            stream_delta_callback=lambda text: self.emit(
                conversation_id,
                "response.delta" if text is not None else "response.boundary",
                {"text": text} if text is not None else {}
            ),
            tool_progress_callback=HermesProgressAdapter(
                self.events,
                conversation_id
            ),
            thinking_callback=lambda text: self.emit(
                conversation_id,
                "agent.thinking",
                {"text": text}
            )
        )

        agent._persist_disabled = True

        try:
            if self.bridge is not None:
                permissions = (
                    self.permission_resolver(conversation_id)
                    if self.permission_resolver is not None
                    else frozenset()
                )

                self.bridge.bind_parent(
                    agent,
                    conversation_id,
                    permissions=permissions,
                    child_permissions=(
                        self.child_permission_resolver(conversation_id)
                        if self.child_permission_resolver is not None
                        else frozenset()
                    )
                )

            return HermesSession(
                agent,
                conversation_id,
                self.memory,
                self.bridge
            )

        except Exception:
            agent.close()
            raise
