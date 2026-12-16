import time

from collections import Counter, deque
from threading import RLock
from copy import deepcopy


class DesktopChanges:

    def __init__(self, history_limit=100):
        self.snapshots = {}
        self.changes = deque(maxlen=history_limit)
        self.lock = RLock()
        self.sequence = 0

    def observe(self, source, items, complete=True):
        if not isinstance(items, list):
            raise ValueError("Items must be a list")

        if not all(isinstance(item, str) for item in items):
            raise ValueError("Items must contain strings")

        with self.lock:
            now = time.time()
            previous = self.snapshots.get(source)

            current = {
                "source": source,
                "items": list(items),
                "complete": bool(complete),
                "timestamp": now
            }

            self.snapshots[source] = current

            if previous is None:
                return {
                    "status": "baseline",
                    "snapshot": deepcopy(current)
                }

            before = Counter(previous["items"])
            after = Counter(items)

            added = list((after - before).elements())
            removed = list((before - after).elements())

            reliable = (
                previous["complete"]
                and current["complete"]
            )

            if not added and not removed:
                return {
                    "status": "unchanged",
                    "complete": reliable
                }

            self.sequence += 1

            record = {
                "sequence": self.sequence,
                "source": source,
                "timestamp": now,
                "previous_timestamp": previous["timestamp"],
                "added": added,
                "removed": removed,
                "before_count": len(previous["items"]),
                "after_count": len(items),
                "complete": reliable,
                "confidence": (
                    "complete_comparison"
                    if reliable
                    else "partial_comparison"
                )
            }

            self.changes.append(record)

            return {
                "status": "changed",
                "change": deepcopy(record)
            }

    def snapshot(self, source):
        with self.lock:
            return deepcopy(self.snapshots.get(source))

    def recent(self, source=None, limit=20):
        if not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("Limit must be between 1 and 100")

        with self.lock:
            records = [
                record for record in self.changes
                if source is None or record["source"] == source
            ]

            return deepcopy(records[-limit:])

    def clear(self):
        with self.lock:
            self.snapshots.clear()
            self.changes.clear()
