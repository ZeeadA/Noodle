import time
import pyatspi


class FirefoxTabCollector:

    SKIP_ROLES = {
        "document web",
        "document frame",
        "document text",
        "document email",
        "document spreadsheet",
        "document presentation",
    }

    def collect(self, max_nodes=1000, max_depth=30):
        start = time.perf_counter()

        desktop = pyatspi.Registry.getDesktop(0)

        tabs = []
        visited = 0
        tab_lists = 0
        errors = 0
        truncated = False

        def walk(node, depth=0, inside_tab_list=False):
            nonlocal visited, tab_lists, errors, truncated

            if depth > max_depth or visited >= max_nodes:
                truncated = True
                return

            visited += 1

            try:
                role = node.getRoleName()

                if role in self.SKIP_ROLES:
                    return

                if role == "page tab list":
                    tab_lists += 1
                    inside_tab_list = True

                if role == "page tab" and inside_tab_list:
                    state = node.getState()

                    if state.contains(pyatspi.STATE_DEFUNCT):
                        errors += 1
                        return

                    tabs.append({
                        "name": node.name or "",
                        "selected": state.contains(
                            pyatspi.STATE_SELECTED
                        )
                    })

                    return

                for child in node:
                    if visited >= max_nodes:
                        truncated = True
                        break

                    walk(
                        child,
                        depth + 1,
                        inside_tab_list
                    )

            except Exception:
                errors += 1

        apps = []

        for app in desktop:
            try:
                if app.name.lower() == "firefox":
                    apps.append(app)
            except Exception:
                errors += 1

        for app in apps:
            walk(app)

        complete = (
            bool(apps)
            and tab_lists > 0
            and not truncated
            and errors == 0
        )

        return {
            "status": "success" if apps else "unavailable",
            "application": "Firefox",
            "timestamp": time.time(),
            "tabs": tabs,
            "tab_count": len(tabs),
            "tab_lists_found": tab_lists,
            "nodes_visited": visited,
            "truncated": truncated,
            "errors": errors,
            "complete": complete,
            "elapsed_ms": round(
                (time.perf_counter() - start) * 1000,
                2
            )
        }
