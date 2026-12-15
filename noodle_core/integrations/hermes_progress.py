class HermesProgressAdapter:

    EVENT_TYPES = {
        "subagent.spawn_requested": "specialist.requested",
        "subagent.start": "specialist.started",
        "subagent.complete": "specialist.finished",
        "subagent.progress": "specialist.progress",
        "subagent.tool": "specialist.tool"
    }

    METADATA = (
        "subagent_id",
        "parent_id",
        "child_session_id",
        "delegation_id",
        "depth",
        "model",
        "task_index",
        "task_count",
        "tool_count",
        "status",
        "duration_seconds",
        "failure_reason"
    )

    def __init__(self, events, conversation_id):
        self.events = events
        self.conversation_id = conversation_id

    def __call__(
        self,
        event_type,
        tool_name=None,
        preview=None,
        args=None,
        **kwargs
    ):
        if self.events is None:
            return

        kind = self.EVENT_TYPES.get(event_type)

        if kind is None:
            return

        data = {
            key: kwargs[key]
            for key in self.METADATA
            if key in kwargs
        }

        if isinstance(kwargs.get("goal"), str):
            data["goal"] = kwargs["goal"][:1000]

        if isinstance(tool_name, str):
            data["tool_name"] = tool_name

        self.events.publish(
            kind,
            "hermes",
            self.conversation_id,
            data
        )
