import json
from .accessibility import AccessibilityEngine
from .verification import execute_and_verify


def main():
    engine = AccessibilityEngine()

    def tab_count(snapshot):
        return sum(
            1 for c in snapshot["controls"]
            if c["role"] == "page tab"
        )

    snapshot = engine.inspect("Firefox")
    before = tab_count(snapshot)

    target = next(
        (
            c for c in snapshot["controls"]
            if c["role"] == "button"
            and c["name"].startswith("Open a new tab")
            and c["enabled"]
            and "press" in c["actions"]
        ),
        None
    )

    if target is None:
        raise RuntimeError("New tab button not found")

    print("Tabs before:", before)
    print("Target:", target["name"])

    result = execute_and_verify(
        engine,
        target["id"],
        "press",
        lambda: tab_count(
            engine.inspect("Firefox")
        ) == before + 1
    )

    print(json.dumps(result, indent=2))
    print("Tabs after:",
          tab_count(engine.inspect("Firefox")))


if __name__ == "__main__":
    main()
