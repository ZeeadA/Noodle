from concurrent.futures import ThreadPoolExecutor
from threading import RLock, Event
from uuid import uuid4
from time import time


class TaskScheduler:

    def __init__(self, runtime, events, max_workers=1):
        self.runtime = runtime
        self.events = events
        self.executor = ThreadPoolExecutor(
            max_workers=max_workers,
            thread_name_prefix="noodle-task"
        )
        self.control_executor = ThreadPoolExecutor(
            max_workers=1,
            thread_name_prefix="noodle-control"
        )
        self.tasks = {}
        self.lock = RLock()
        self.closed = False

    def submit(self, conversation_id, prompt):
        with self.lock:
            if self.closed:
                raise RuntimeError("Scheduler closed")

            task_id = uuid4().hex

            self.tasks[task_id] = {
                "id": task_id,
                "conversation_id": conversation_id,
                "status": "queued",
                "created_at": time(),
                "cancel_event": Event(),
                "result": None
            }

            self.tasks[task_id]["future"] = (
                self.executor.submit(
                    self._run,
                    task_id,
                    conversation_id,
                    prompt
                )
            )

            return task_id

    def _run(self, task_id, conversation_id, prompt):
        with self.lock:
            task = self.tasks[task_id]

            if task["cancel_event"].is_set():
                task["status"] = "cancelled"
                task["finished_at"] = time()
                return {"status": "cancelled"}

            task["status"] = "running"
            self.tasks[task_id]["started_at"] = time()

        try:
            result = self.runtime.send(
                conversation_id,
                prompt,
                task_id=task_id,
                cancel_event=task["cancel_event"]
            )
            status = result.get("status", "error")

        except Exception as exc:
            status = "error"
            result = {
                "status": "error",
                "error": str(exc)
            }

        with self.lock:
            self.tasks[task_id].update({
                "status": status,
                "result": result,
                "finished_at": time()
            })

        return result

    def status(self, task_id):
        with self.lock:
            task = self.tasks[task_id]

            return {
                key: value
                for key, value in task.items()
                if key not in ("future", "cancel_event")
            }

    def cancel(self, task_id):
        with self.lock:
            task = self.tasks[task_id]
            status = task["status"]

            if status == "queued":
                task["cancel_event"].set()

                if task["future"].cancel():
                    task["status"] = "cancelled"
                    task["finished_at"] = time()
                    task["result"] = {"status": "cancelled"}

                return True

            if status != "running":
                return False

            task["cancel_event"].set()
            task["status"] = "cancelling"

            self.control_executor.submit(
                self._interrupt,
                task_id
            )

            return True

    def _interrupt(self, task_id):
        try:
            self.runtime.interrupt_task(task_id)
        except Exception as exc:
            with self.lock:
                self.tasks[task_id]["cancel_error"] = str(exc)

    def list_tasks(self, conversation_id=None):
        with self.lock:
            return [
                self.status(task_id)
                for task_id, task in self.tasks.items()
                if conversation_id is None
                or task["conversation_id"] == conversation_id
            ]

    def close(self):
        with self.lock:
            self.closed = True

            for task_id in self.tasks:
                self.cancel(task_id)

        self.executor.shutdown(wait=True)
        self.control_executor.shutdown(wait=True)
