"""Temporary, target-bound authorization for routine actions."""

import re

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from threading import Lock
from urllib.parse import urlsplit

from core.permissions import PREFIX, instructional
from noodle_core.runtime.task_context import current_task


@dataclass
class ActionGrant:
    capability: str
    target: str
    used: bool = False


class ActionScope:

    def __init__(self, conversation_id, grants):
        self.conversation_id = conversation_id
        self.task = current_task()
        self.grants = grants
        self.active = True
        self.lock = Lock()

    def close(self):
        with self.lock:
            self.active = False

    def consume(self, conversation_id, capability, target):
        with self.lock:
            if self.task != current_task():
                return False

            if not self.active:
                return False

            if conversation_id != self.conversation_id:
                return False

            for grant in self.grants:
                if (
                    not grant.used
                    and grant.capability == capability
                    and grant.target == target
                ):
                    grant.used = True
                    return True

            return False


_current = ContextVar("noodle_action_scope", default=None)


def resolve_grants(prompt):
    text = prompt.strip()

    if instructional(text):
        return []

    if re.fullmatch(
        PREFIX + r"(?:open|create)\s+(?:a\s+|one\s+)?"
        r"new\s+(?:firefox\s+)?tab(?:\s+in\s+firefox)?[.!]?",
        text,
        re.I
    ):
        return [
            ActionGrant("desktop.open_browser_tab", "Firefox")
        ]

    match = re.fullmatch(
        PREFIX + r"(?:open|visit)\s+(https?://\S+)",
        text,
        re.I
    )

    if match:
        url = match.group(1)

        try:
            parsed = urlsplit(url)

            if (
                parsed.scheme in ("http", "https")
                and parsed.hostname
                and parsed.username is None
                and parsed.password is None
                and "\\" not in url
                and not any(ord(c) < 32 for c in url)
            ):
                return [ActionGrant("desktop.open_url", url)]

        except ValueError:
            pass

        return []

    match = re.fullmatch(
        PREFIX + r"(?:open|launch|start)\s+"
        r"([a-zA-Z0-9][a-zA-Z0-9 ._-]{0,79})",
        text,
        re.I
    )

    if match:
        from tools.built_in.desktop import apps

        target = match.group(1).strip().casefold()

        matches = [
            item for item in apps().values()
            if target in (
                item["name"].casefold(),
                item["id"].casefold()
            )
        ]

        if len(matches) == 1:
            return [
                ActionGrant(
                    "desktop.launch_app",
                    matches[0]["id"]
                )
            ]

    return []


@contextmanager
def action_scope(conversation_id, prompt):
    scope = ActionScope(
        conversation_id,
        resolve_grants(prompt)
    )

    token = _current.set(scope)

    try:
        yield scope
    finally:
        scope.close()
        _current.reset(token)


def authorize_action(conversation_id, capability, target):
    scope = _current.get()

    if scope is None:
        return False

    return scope.consume(
        conversation_id,
        capability,
        target
    )
