from collections import Counter


class DesktopQuery:

    def __init__(self, engine):
        self.engine = engine

    def inspect(self, application, view, query):
        result = self.engine.execute(
            "inspect",
            application=application
        )

        if result["status"] != "success":
            return result

        snapshot = result["data"]
        controls = snapshot["controls"]

        if view == "tabs":
            selected = [
                c for c in controls
                if c["role"] == "page tab"
            ]

        elif view == "controls":
            selected = [
                c for c in controls
                if c["enabled"] and c["actions"]
            ]

        elif view == "search":
            if not query.strip():
                return {
                    "status": "error",
                    "error": "Search requires a query"
                }

            selected = [
                c for c in controls
                if query.lower() in (
                    c["name"] + " " + c["role"]
                ).lower()
            ]

        elif view == "overview":
            return {
                "status": "success",
                "application": application,
                "roles": dict(Counter(
                    c["role"] for c in controls
                )),
                "tree_truncated": snapshot["node_limit_reached"]
            }

        else:
            return {
                "status": "error",
                "error": "Unknown inspection view"
            }

        limit = 20 if view == "tabs" else 12

        return {
            "status": "success",
            "application": application,
            "view": view,
            "matches": len(selected),
            "tree_truncated": snapshot["node_limit_reached"],
            "results_truncated": len(selected) > limit,
            "controls": [
                {
                    "name": c["name"][:120],
                    "role": c["role"],
                    "actions": c["actions"][:5]
                }
                for c in selected[:limit]
            ]
        }
