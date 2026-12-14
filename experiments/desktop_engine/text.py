import pyatspi


class TextController:

    def __init__(self, engine):
        self.engine = engine

    def resolve(self, element_id):
        node = self.engine.elements.get(element_id)

        if node is None:
            raise LookupError("Unknown or stale element")

        state = node.getState()

        if state.contains(pyatspi.STATE_DEFUNCT):
            raise RuntimeError("Element no longer exists")

        if not state.contains(pyatspi.STATE_SHOWING):
            raise RuntimeError("Element is not showing")

        if node.getRoleName() == "password text":
            raise PermissionError("Password fields excluded")

        return node

    def read(self, element_id, limit=4000):
        node = self.resolve(element_id)
        text = node.queryText()

        count = min(text.characterCount, limit)

        return text.getText(0, count)

    def write(self, element_id, value):
        node = self.resolve(element_id)
        state = node.getState()

        if not state.contains(pyatspi.STATE_ENABLED):
            raise RuntimeError("Element disabled")

        if not state.contains(pyatspi.STATE_EDITABLE):
            raise RuntimeError("Element not editable")

        try:
            editable = node.queryEditableText()
            accepted = editable.setTextContents(value)

            text = node.queryText()
            actual = text.getText(0, text.characterCount)

            return {
                "accepted": bool(accepted),
                "verified": actual == value,
                "characters_written": len(value)
            }

        finally:
            self.engine.elements.clear()
            self.engine.snapshot_id = None
