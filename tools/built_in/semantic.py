"""Local semantic desktop integration."""

import re
from core.attachments import unpack


class SemanticDesktop:
    def __init__(self, session):
        self.session = session
        self.engine = None
        self.registry = None
        self.action_prompt = None

    def initialize(self):
        if self.registry is None:
            from experiments.desktop_engine.engine import DesktopEngine
            from experiments.desktop_engine.registry import DesktopToolRegistry

            self.engine = DesktopEngine()
            self.registry = DesktopToolRegistry(self.engine)

    def inspect(self, query):
        if not self.session.desktop_enabled:
            return {"error": "Desktop access disabled"}

        if not self.session.screen_intent:
            return {"error": "No desktop inspection requested"}

        parts = query.split("|", 2)

        # The search field is optional for non-search views.
        if len(parts) == 2:
            parts.append("")

        if len(parts) != 3:
            return {
                "error": "Expected application|view|search"
            }

        application, view, search = [
            part.strip() for part in parts
        ]

        if application.lower() not in ("firefox", "dolphin"):
            return {"error": "Application not supported yet"}

        view = view.lower()

        if view == "search" and not search:
            return {"error": "Search requires a target, e.g. Firefox|search|new tab"}

        if view not in ("tabs", "controls", "search", "overview"):
            return {"error": "Invalid inspection view"}

        self.initialize()

        return self.registry.execute("inspect", {
            "application": application,
            "view": view,
            "query": search
        })

    def list_apps(self, query):
        if not self.session.desktop_enabled:
            return {"error": "Desktop access disabled"}

        if not self.session.screen_intent:
            return {"error": "No desktop inspection requested"}

        self.initialize()
        result = self.registry.execute("list_apps")

        if result["status"] == "success":
            result["data"] = [
                app for app in result["data"]
                if app["name"].lower() in (
                    "firefox", "dolphin", "konsole"
                )
            ]

            result["scope"] = (
                "Supported accessible applications only; "
                "not a complete process list."
            )

        return result

    def open_tab(self, query):
        if not self.session.desktop_enabled:
            return {"error": "Desktop access disabled"}

        if self.session.external_evidence:
            return {"error": "External evidence cannot authorize actions"}

        prompt = unpack(self.session.last_prompt)[0].strip()

        if not re.fullmatch(
            r"(?:(?:please|can you|could you)\s+)*"
            r"open\s+(?:a|one|exactly one)\s+"
            r"new\s+(?:firefox\s+)?tab"
            r"(?:\s+in\s+firefox)?[.!?]?",
            prompt,
            re.I
        ):
            return {
                "error": "Explicit request to open one Firefox tab required"
            }

        if self.action_prompt == prompt:
            return {"error": "Action already attempted"}

        self.action_prompt = prompt

        self.initialize()
        return self.registry.execute("open_browser_tab")

    def register(self, registry):
        registry.register(
            "desktop_semantic_apps",
            "List supported accessible desktop applications. "
            "Pass 'list' as query.",
            self.list_apps
        )

        registry.register(
            "desktop_semantic_inspect",
            "Inspect Firefox or Dolphin locally without screenshots. "
            "List tabs: Firefox|tabs. "
            "Find a specific button: Firefox|search|new tab. "
            "List controls: Firefox|controls. "
            "Application overview: Firefox|overview. "
            "Use search rather than listing controls when finding a specific element.",
            self.inspect
        )

        registry.register(
            "desktop_semantic_open_tab",
            "Open exactly one Firefox tab and verify the result. "
            "Only for an explicit user request. Pass 'open' as query.",
            self.open_tab
        )
