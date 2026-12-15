from threading import RLock


class ConversationManager:

    def __init__(self, memory, runtime):
        self.memory = memory
        self.runtime = runtime
        self.lock = RLock()

    def send(self, prompt, context):
        conversation_id = context.session_id

        with self.lock:
            self.memory.create_conversation(conversation_id)

            history = self.memory.history(
                conversation_id, limit=12
            )

            self.memory.add_message(
                conversation_id, "user", prompt
            )

            result = self.runtime.run(
                prompt,
                context,
                history=history
            )

            if result["status"] == "completed":
                self.memory.add_message(
                    conversation_id,
                    "assistant",
                    result["answer"]
                )

            return result

    def delete(self, conversation_id):
        with self.lock:
            self.memory.delete_conversation(conversation_id)
            self.runtime.events.clear_session(conversation_id)
