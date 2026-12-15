"""User intent and routine desktop permission policy."""

import re
from urllib.parse import quote

PREFIX = (
    r"^(?:(?:please|can you|could you|would you|"
    r"i want you to)\s+)*"
)


def instructional(prompt):
    return bool(re.match(
        PREFIX + r"(?:how\b|explain\b|teach me\b|"
        r"show me how\b|tell me how\b|"
        r"what are the steps\b)",
        prompt.strip(), re.I
    ))


def search_destination(prompt):
    text = prompt.strip()

    if instructional(text):
        return None

    match = re.match(
        PREFIX + r"(?:play|put on)\s+(.+)$",
        text, re.I
    )
    if match:
        return (
            "https://open.spotify.com/search/"
            + quote(match.group(1).strip(), safe="")
        )

    match = re.match(
        PREFIX + r"(?:search for|look up)\s+(.+)$",
        text, re.I
    )
    if match:
        return (
            "https://www.google.com/search?q="
            + quote(match.group(1).strip(), safe="")
        )

    return None


def allowed_tools(prompt, tools):
    allowed = set(tools)

    if instructional(prompt):
        allowed = {
            name for name in allowed
            if not name.startswith("desktop_")
        }

    return allowed
