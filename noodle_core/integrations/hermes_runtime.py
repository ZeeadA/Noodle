class HermesSession:

    def __init__(self, agent, conversation_id, memory):
        self.agent = agent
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

        result = self.agent.run_conversation(
            user_message=prompt,
            conversation_history=history
        )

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

    def close(self):
        self.agent.close()


class HermesRuntimeFactory:

    def __init__(
        self,
        memory,
        model="noodle-hermes:20b",
        base_url="http://127.0.0.1:11434/v1"
    ):
        self.memory = memory
        self.model = model
        self.base_url = base_url

    def __call__(self, conversation_id):
        from run_agent import AIAgent

        agent = AIAgent(
            model=self.model,
            provider="custom",
            base_url=self.base_url,
            api_key="ollama",
            session_id=conversation_id,
            enabled_toolsets=[],
            quiet_mode=True,
            max_iterations=5,
            max_tokens=512,
            skip_memory=True,
            skip_context_files=True,
            skip_background_review=True,
            load_soul_identity=False,
            checkpoints_enabled=False,
            session_db=None,
            persistence=None,
            save_trajectories=False,
            verbose_logging=False
        )

        agent._persist_disabled = True

        return HermesSession(
            agent,
            conversation_id,
            self.memory
        )
