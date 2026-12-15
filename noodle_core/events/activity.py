from copy import deepcopy
from threading import RLock


class ActivityState:

    def __init__(self, conversation_id):
        self.conversation_id = conversation_id
        self.tasks = {}
        self.last_sequence = 0
        self.lock = RLock()

    def apply(self, event):
        with self.lock:
            if event.session_id != self.conversation_id:
                return False

            if event.sequence <= self.last_sequence:
                return False

            self.last_sequence = event.sequence

            if not event.task_id:
                return False

            task = self.tasks.setdefault(
                event.task_id,
                {
                    "id": event.task_id,
                    "status": "unknown",
                    "response": "",
                    "thinking": "",
                    "tools": {},
                    "specialists": {},
                    "error": None,
                    "started_at": None,
                    "finished_at": None
                }
            )

            kind = event.type
            data = event.data

            terminal = task["status"] in (
                "completed",
                "cancelled",
                "failed"
            )

            if terminal and (
                kind.startswith("response.")
                or kind.startswith("agent.")
                or kind.startswith("task.")
            ):
                return False

            if kind == "task.queued":
                task["status"] = "queued"

            elif kind == "task.started":
                task["status"] = "running"
                task["started_at"] = event.timestamp

            elif kind in (
                "task.completed",
                "task.cancelled",
                "task.failed"
            ):
                task["status"] = kind.split(".")[1]
                task["finished_at"] = event.timestamp
                task["error"] = data.get("error")
                task["thinking"] = ""

                if kind == "task.completed":
                    answer = data.get("answer")

                    if isinstance(answer, str):
                        task["response"] = answer

            elif kind == "response.delta":
                task["response"] += data.get("text") or ""

            elif kind == "response.boundary":
                task["response"] = ""

            elif kind == "agent.thinking":
                task["thinking"] = data.get("text") or ""

            elif kind.startswith("tool."):
                execution_id = data.get("execution_id")

                if execution_id:
                    tool = task["tools"].setdefault(
                        execution_id,
                        {}
                    )

                    tool.update(deepcopy(data))

                    if kind == "tool.started":
                        tool["status"] = "running"

            elif kind.startswith("specialist."):
                specialist_id = data.get("subagent_id")

                if specialist_id:
                    specialist = task["specialists"].setdefault(
                        specialist_id,
                        {}
                    )

                    specialist.update(deepcopy(data))

                    if kind == "specialist.requested":
                        specialist["status"] = "requested"

                    elif kind == "specialist.started":
                        specialist["status"] = "running"

                    elif kind == "specialist.finished":
                        specialist["status"] = data.get(
                            "status",
                            "completed"
                        )

            return True

    def snapshot(self):
        with self.lock:
            return deepcopy({
                "conversation_id": self.conversation_id,
                "last_sequence": self.last_sequence,
                "tasks": self.tasks
            })

    def reset(self):
        with self.lock:
            self.tasks.clear()
            self.last_sequence = 0
