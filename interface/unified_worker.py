import threading

from PySide6.QtCore import QThread, Signal

from noodle_core.gateway.client import GatewayClient


class UnifiedWorker(QThread):

    stream_event = Signal(str, object)
    outcome = Signal(object)
    approval = Signal(object)
    visibility = Signal(object)

    ACTIVE_STATES = {
        "queued",
        "running",
        "cancelling"
    }

    def __init__(self, cid, prompt, socket_path=None):
        super().__init__()

        self.cid = cid
        self.prompt = prompt
        self.socket_path = socket_path
        self.cancel = threading.Event()
        self.task_id = None

    def run(self):
        result = {
            "done": "interrupted",
            "error": "",
            "thinking": "",
            "sources": [],
            "history": [],
            "saved": False,
            "prompt": self.prompt
        }

        client = GatewayClient(
            path=self.socket_path,
            timeout=5
        )

        last_response = ""
        last_thinking = ""
        reported = {}
        activity_log = []
        cancel_sent = False

        def activity(key, text):
            if reported.get(key) == text:
                return

            reported[key] = text
            activity_log.append(text)
            self.stream_event.emit("activity", text)

        try:
            if self.cancel.is_set():
                raise InterruptedError("Request stopped")

            self.stream_event.emit(
                "activity",
                "Connecting to unified core"
            )

            self.task_id = client.call(
                "task.submit",
                conversation_id=self.cid,
                prompt=self.prompt
            )

            while True:
                if self.cancel.is_set() and not cancel_sent:
                    client.call(
                        "task.cancel",
                        conversation_id=self.cid,
                        task_id=self.task_id
                    )

                    cancel_sent = True

                    activity(
                        "cancel",
                        "Stopping active task"
                    )

                snapshot = client.call(
                    "conversation.activity",
                    conversation_id=self.cid
                )

                task = snapshot.get(
                    "tasks", {}
                ).get(self.task_id, {})

                thinking = task.get("thinking", "")

                if thinking != last_thinking:
                    self.stream_event.emit(
                        "thinking_replace",
                        thinking
                    )
                    last_thinking = thinking

                for execution_id, tool in task.get(
                    "tools", {}
                ).items():
                    name = tool.get(
                        "capability", "Unknown tool"
                    )
                    status = tool.get(
                        "status", "running"
                    )

                    verified = (
                        " · verified"
                        if tool.get("verified")
                        else ""
                    )

                    activity(
                        execution_id,
                        f"{name} · {status}{verified}"
                    )

                for specialist_id, specialist in task.get(
                    "specialists", {}
                ).items():
                    status = specialist.get(
                        "status", "working"
                    )

                    goal = specialist.get(
                        "goal", "Delegated task"
                    )

                    activity(
                        specialist_id,
                        f"Specialist · {status} · {goal}"
                    )

                response = task.get("response", "")

                if response != last_response:
                    self.stream_event.emit(
                        "text_replace",
                        response
                    )
                    last_response = response

                status = client.call(
                    "task.status",
                    conversation_id=self.cid,
                    task_id=self.task_id
                )

                state = status["status"]

                if state in self.ACTIVE_STATES:
                    self.msleep(250)
                    continue

                final = status.get("result") or {}
                answer = final.get("answer")

                if (
                    state in ("completed", "success")
                    and isinstance(answer, str)
                    and answer.strip()
                ):
                    self.stream_event.emit(
                        "text_replace",
                        answer
                    )

                    result["done"] = "stop"
                    result["saved"] = True

                elif state == "cancelled":
                    result["error"] = (
                        "Stopped. Partial responses are not retained."
                    )

                else:
                    result["error"] = (
                        final.get("error")
                        or f"Task ended with status: {state}"
                    )

                break

        except InterruptedError as exc:
            result["error"] = str(exc)

        except Exception as exc:
            result["error"] = str(exc)

            if self.task_id:
                try:
                    client.call(
                        "task.cancel",
                        conversation_id=self.cid,
                        task_id=self.task_id
                    )
                except Exception:
                    result["error"] += (
                        " — remote task status unknown"
                    )

        finally:
            result["thinking"] = "\n".join(activity_log)
            self.outcome.emit(result)
