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


class EventBus:

    def __init__(self, history_limit=500):
        self._history = deque(maxlen=history_limit)
        self._subscribers = {}
        self._lock = RLock()
        self.delivery_errors = 0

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

        event = Event(
            id=uuid4().hex,
            type=event_type,
            source=source,
            session_id=session_id,
            timestamp=time(),
            data=deepcopy(data or {})
        )

        with self._lock:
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

    def clear_session(self, session_id):
        with self._lock:
            self._history = deque(
                (
                    event for event in self._history
                    if event.session_id != session_id
                ),
                maxlen=self._history.maxlen
            )
