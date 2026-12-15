from noodle_core.runtime.task_context import task_scope
from uuid import uuid4
from noodle_core.runtime.errors import TaskCancelled
from dataclasses import dataclass, field
from threading import RLock, BoundedSemaphore


@dataclass
class ManagedSession:
    agent: object
    lock: object = field(default_factory=RLock)
    closed: bool = False


class RuntimeManager:

    def __init__(self, factory, events, max_concurrent=1):
        self.factory = factory
        self.events = events

        self.sessions = {}
        self.active_tasks = {}
        self.lock = RLock()
        self.capacity = BoundedSemaphore(max_concurrent)
        self.closed = False

    def get_session(self, conversation_id):
        with self.lock:
            if self.closed:
                raise RuntimeError("Runtime is closed")

            if conversation_id not in self.sessions:
                self.sessions[conversation_id] = ManagedSession(
                    agent=self.factory(conversation_id)
                )

            return self.sessions[conversation_id]

    def send(self, conversation_id, prompt, task_id=None, cancel_event=None):
        task_id = task_id or uuid4().hex

        with task_scope(task_id, conversation_id):
            return self._send(
                conversation_id,
                prompt,
                task_id,
                cancel_event
            )

    def _send(self, conversation_id, prompt, task_id, cancel_event):
        session = self.get_session(conversation_id)

        with session.lock:
            if session.closed:
                raise RuntimeError("Session is closed")

            self.events.publish(
                "task.queued", "runtime", conversation_id
            )

            with self.capacity:
                self.events.publish(
                    "task.started", "runtime", conversation_id
                )

                try:
                    with self.lock:
                        if cancel_event is not None and cancel_event.is_set():
                            raise TaskCancelled("Cancelled before execution")

                        if task_id is not None:
                            self.active_tasks[task_id] = session.agent

                    try:
                        answer = session.agent.chat(prompt)
                    finally:
                        with self.lock:
                            self.active_tasks.pop(task_id, None)


                    result = {
                        "status": "completed",
                        "answer": answer
                    }

                    self.events.publish(
                        "task.completed",
                        "runtime",
                        conversation_id,
                        {"answer": answer}
                    )

                    return result

                except TaskCancelled:
                    self.events.publish(
                        "task.cancelled",
                        "runtime",
                        conversation_id
                    )

                    return {"status": "cancelled"}

                except Exception as exc:
                    self.events.publish(
                        "task.failed",
                        "runtime",
                        conversation_id,
                        {"error": str(exc)}
                    )

                    return {
                        "status": "error",
                        "error": str(exc)
                    }

    def interrupt_task(self, task_id):
        with self.lock:
            agent = self.active_tasks.get(task_id)

            if agent is None:
                return False

            return bool(agent.interrupt())

    def active_sessions(self):
        with self.lock:
            return list(self.sessions)

    def close_session(self, conversation_id):
        with self.lock:
            session = self.sessions.get(conversation_id)

        if session is None:
            return False

        with session.lock:
            if session.closed:
                return False

            session.closed = True

            try:
                session.agent.close()
            finally:
                with self.lock:
                    if self.sessions.get(conversation_id) is session:
                        self.sessions.pop(conversation_id)

        self.events.publish(
            "session.closed", "runtime", conversation_id
        )

        return True

    def close(self):
        with self.lock:
            self.closed = True
            ids = list(self.sessions)

        errors = []

        for conversation_id in ids:
            try:
                self.close_session(conversation_id)
            except Exception as exc:
                errors.append(str(exc))

        return errors
