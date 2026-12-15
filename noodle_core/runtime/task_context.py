from contextvars import ContextVar
from contextlib import contextmanager
from dataclasses import dataclass


@dataclass(frozen=True)
class TaskIdentity:
    task_id: str
    conversation_id: str


_current_task = ContextVar(
    "noodle_current_task",
    default=None
)


def current_task():
    return _current_task.get()


@contextmanager
def task_scope(task_id, conversation_id):
    identity = TaskIdentity(
        task_id=task_id,
        conversation_id=conversation_id
    )

    token = _current_task.set(identity)

    try:
        yield identity
    finally:
        _current_task.reset(token)
