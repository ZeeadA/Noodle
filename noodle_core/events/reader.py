from threading import RLock


class EventReader:

    def __init__(
        self,
        bus,
        conversation_id,
        task_id=None,
        cursor=0,
        stream_id=None
    ):
        self.bus = bus
        self.conversation_id = conversation_id
        self.task_id = task_id
        self.cursor = cursor
        self.stream_id = stream_id
        self.lock = RLock()

    def read(self, limit=200):
        with self.lock:
            page = self.bus.replay(
                session_id=self.conversation_id,
                after_sequence=self.cursor,
                task_id=self.task_id,
                limit=limit,
                stream_id=self.stream_id
            )

            self.cursor = page["next_cursor"]
            self.stream_id = page["stream_id"]

            return page

    def checkpoint(self):
        with self.lock:
            return {
                "conversation_id": self.conversation_id,
                "task_id": self.task_id,
                "cursor": self.cursor,
                "stream_id": self.stream_id
            }
