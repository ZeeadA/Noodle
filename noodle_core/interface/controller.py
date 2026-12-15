from uuid import uuid4
from threading import RLock

from noodle_core.events.reader import EventReader
from noodle_core.events.activity import ActivityState


class InterfaceController:

    ACTIVE_STATES = {
        "queued",
        "running",
        "cancelling"
    }

    def __init__(self, memory, runtime, scheduler, events):
        self.memory = memory
        self.runtime = runtime
        self.scheduler = scheduler
        self.events = events

        self.readers = {}
        self.activities = {}
        self.lock = RLock()

    def require_conversation(self, conversation_id):
        if not self.memory.conversation_exists(conversation_id):
            raise KeyError("Unknown conversation")

    def new_conversation(self):
        with self.lock:
            conversation_id = uuid4().hex

            self.memory.create_conversation(
                conversation_id
            )

            return conversation_id

    def list_conversations(self):
        with self.lock:
            return self.memory.list_conversations()

    def rename_conversation(self, conversation_id, title):
        with self.lock:
            self.require_conversation(conversation_id)

            self.memory.rename_conversation(
                conversation_id,
                title
            )

    def history(self, conversation_id, limit=200):
        with self.lock:
            self.require_conversation(conversation_id)

            return self.memory.history(
                conversation_id,
                limit=limit
            )

    def send(self, conversation_id, prompt):
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("Empty prompt")

        with self.lock:
            self.require_conversation(conversation_id)

            active = [
                task
                for task in self.scheduler.list_tasks(
                    conversation_id
                )
                if task["status"] in self.ACTIVE_STATES
            ]

            if active:
                raise RuntimeError(
                    "Conversation already has an active task"
                )

            return self.scheduler.submit(
                conversation_id,
                prompt
            )

    def task_status(self, conversation_id, task_id):
        with self.lock:
            self.require_conversation(conversation_id)

            task = self.scheduler.status(task_id)

            if task["conversation_id"] != conversation_id:
                raise PermissionError("Task scope mismatch")

            return task

    def cancel(self, conversation_id, task_id):
        with self.lock:
            self.task_status(conversation_id, task_id)
            return self.scheduler.cancel(task_id)

    def activity(self, conversation_id):
        with self.lock:
            self.require_conversation(conversation_id)

            if conversation_id not in self.readers:
                self.readers[conversation_id] = EventReader(
                    self.events,
                    conversation_id
                )

                self.activities[conversation_id] = ActivityState(
                    conversation_id
                )

            reader = self.readers[conversation_id]
            state = self.activities[conversation_id]

            gap_detected = False
            reset_required = False

            # Bound work per interface refresh.
            for _ in range(10):
                page = reader.read(limit=200)

                if page["reset_required"]:
                    state.reset()
                    reset_required = True

                if page["gap_detected"]:
                    gap_detected = True

                for event in page["events"]:
                    state.apply(event)

                if not page["has_more"]:
                    break

            snapshot = state.snapshot()

            snapshot["gap_detected"] = gap_detected
            snapshot["reset_required"] = reset_required
            snapshot["has_more"] = page["has_more"]

            return snapshot
