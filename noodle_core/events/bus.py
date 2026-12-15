from noodle_core.runtime.task_context import current_task
from dataclasses import dataclass
from collections import deque
from threading import RLock
from time import time
from uuid import uuid4
from copy import deepcopy


@dataclass(frozen=True)
class Event:
    id: str
    type: str
    source: str
    session_id: str
    timestamp: float
    data: dict
    sequence: int = 0
    task_id: str | None = None


class EventBus:

    def __init__(self, history_limit=500):
        self._history = deque(maxlen=history_limit)
        self._subscribers = {}
        self._lock = RLock()
        self.delivery_errors = 0
        self._sequence = 0
        self._stream_id = uuid4().hex
        self._discarded_through = 0

    def subscribe(self, callback, event_type=None,
                  session_id=None):
        token = uuid4().hex

        with self._lock:
            self._subscribers[token] = (
                callback, event_type, session_id
            )

        return token

    def unsubscribe(self, token):
        with self._lock:
            self._subscribers.pop(token, None)

    def publish(self, event_type, source,
                session_id, data=None):

        identity = current_task()

        task_id = (
            identity.task_id
            if identity is not None
            and identity.conversation_id == session_id
            else None
        )

        with self._lock:
            self._sequence += 1

            event = Event(
                id=uuid4().hex,
                type=event_type,
                source=source,
                session_id=session_id,
                timestamp=time(),
                data=deepcopy(data or {}),
                sequence=self._sequence,
                task_id=task_id
            )

            if self._history.maxlen == 0:
                self._discarded_through = event.sequence
            elif len(self._history) == self._history.maxlen:
                self._discarded_through = max(
                    self._discarded_through,
                    self._history[0].sequence
                )

            self._history.append(event)
            subscribers = list(self._subscribers.values())

        for callback, kind, session in subscribers:
            if kind is not None and kind != event.type:
                continue

            if session is not None and session != event.session_id:
                continue

            try:
                callback(deepcopy(event))
            except Exception:
                with self._lock:
                    self.delivery_errors += 1

        return deepcopy(event)

    def history(self, session_id, limit=50):
        if limit <= 0:
            return []

        with self._lock:
            events = [
                event for event in self._history
                if event.session_id == session_id
            ]

            return deepcopy(events[-limit:])

    def replay(
        self,
        session_id,
        after_sequence=0,
        task_id=None,
        limit=200,
        stream_id=None
    ):
        if type(after_sequence) is not int or after_sequence < 0:
            raise ValueError("Invalid sequence cursor")

        if type(limit) is not int or not 1 <= limit <= 5000:
            raise ValueError("Invalid replay limit")

        with self._lock:
            reset_required = (
                stream_id is not None
                and stream_id != self._stream_id
            ) or after_sequence > self._sequence

            cursor = 0 if reset_required else after_sequence

            matching = [
                event for event in self._history
                if event.sequence > cursor
                and event.session_id == session_id
                and (
                    task_id is None
                    or event.task_id == task_id
                )
            ]

            page = matching[:limit]
            has_more = len(matching) > limit

            next_cursor = (
                page[-1].sequence
                if has_more
                else self._sequence
            )

            return {
                "stream_id": self._stream_id,
                "events": deepcopy(page),
                "next_cursor": next_cursor,
                "latest_sequence": self._sequence,
                "discarded_through": self._discarded_through,
                "gap_detected": cursor < self._discarded_through,
                "reset_required": reset_required,
                "has_more": has_more
            }

    def clear_session(self, session_id):
        with self._lock:
            removed = [
                event.sequence
                for event in self._history
                if event.session_id == session_id
            ]

            if removed:
                self._discarded_through = max(
                    self._discarded_through,
                    max(removed)
                )

            self._history = deque(
                (
                    event for event in self._history
                    if event.session_id != session_id
                ),
                maxlen=self._history.maxlen
            )
