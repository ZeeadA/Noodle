import json

from .accessibility import AccessibilityEngine
from .verified_actions import VerifiedActions


def main():
    engine = AccessibilityEngine()
    actions = VerifiedActions(engine)

    snapshot = engine.inspect("Firefox")

    matches = [
        c for c in snapshot["controls"]
        if c["role"] == "button"
        and c["name"].startswith("Open a new tab")
        and c["enabled"]
        and "press" in c["actions"]
    ]

    if len(matches) != 1:
        raise RuntimeError(
            f"Expected one new tab button, found {len(matches)}"
        )

    print("Opening one Firefox tab and verifying the result.")

    result = actions.activate_and_verify(
        application="Firefox",
        target_role="button",
        target_name=matches[0]["name"],
        action="press",
        expected_role="page tab",
        expected_delta=1
    )

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
