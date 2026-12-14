import pyatspi
import time
import uuid


class AccessibilityEngine:

    def __init__(self):
        self.desktop = pyatspi.Registry.getDesktop(0)
        self.elements = {}
        self.snapshot_id = None

    def list_apps(self):
        apps = []

        for app in self.desktop:
            try:
                apps.append({
                    "name": app.name,
                    "windows": app.childCount
                })
            except Exception:
                continue

        return apps

    def get_app(self, name):
        matches = [
            app for app in self.desktop
            if app.name.lower() == name.lower()
        ]

        if not matches:
            raise LookupError(f"Application not found: {name}")

        if len(matches) > 1:
            raise LookupError(f"Ambiguous application: {name}")

        return matches[0]

    def inspect(self, app_name, max_depth=20, max_nodes=500):
        app = self.get_app(app_name)

        self.elements.clear()
        self.snapshot_id = uuid.uuid4().hex[:12]

        controls = []
        visited = 0
        start = time.perf_counter()

        def walk(node, depth=0):
            nonlocal visited

            if depth > max_depth or visited >= max_nodes:
                return

            visited += 1

            try:
                role = node.getRoleName()
                name = node.name or ""
                state = node.getState()

                visible = state.contains(
                    pyatspi.STATE_SHOWING
                )

                enabled = state.contains(
                    pyatspi.STATE_ENABLED
                )

                actions = []

                try:
                    action = node.queryAction()
                    actions = [
                        action.getName(i)
                        for i in range(action.nActions)
                    ]
                except Exception:
                    pass

                if visible and name:
                    element_id = (
                        f"{self.snapshot_id}:{len(controls)}"
                    )

                    self.elements[element_id] = node

                    controls.append({
                        "id": element_id,
                        "role": role,
                        "name": name[:200],
                        "enabled": enabled,
                        "actions": actions
                    })

                for child in node:
                    if visited >= max_nodes:
                        break
                    walk(child, depth + 1)

            except Exception:
                pass

        walk(app)

        return {
            "application": app_name,
            "snapshot": self.snapshot_id,
            "nodes_visited": visited,
            "controls": controls,
            "node_limit_reached": visited >= max_nodes,
            "elapsed_ms": round(
                (time.perf_counter() - start) * 1000, 2
            )
        }

    def activate(self, element_id, action_name):
        if element_id not in self.elements:
            raise LookupError("Unknown or stale element")

        node = self.elements[element_id]
        state = node.getState()

        if (
            state.contains(pyatspi.STATE_DEFUNCT)
            or not state.contains(pyatspi.STATE_ENABLED)
            or not state.contains(pyatspi.STATE_SHOWING)
        ):
            raise RuntimeError("Element is unavailable")

        action = node.queryAction()

        for i in range(action.nActions):
            if action.getName(i).lower() == action_name.lower():
                start = time.perf_counter()

                try:
                    accepted = action.doAction(i)
                    return {
                        "accepted": bool(accepted),
                        "verified": False,
                        "action": action_name,
                        "elapsed_ms": round(
                            (time.perf_counter() - start) * 1000,
                            2
                        )
                    }
                finally:
                    self.elements.clear()
                    self.snapshot_id = None

        raise LookupError("Unsupported action")
