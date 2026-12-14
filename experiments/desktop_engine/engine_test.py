import json
from .engine import DesktopEngine


def main():
    engine = DesktopEngine()

    for operation in (
        "capabilities",
        "list_apps",
        "desktop_state",
        "keyboard",
        "invalid_operation"
    ):
        print(json.dumps(
            engine.execute(operation),
            indent=2
        ))

    result = engine.execute(
        "inspect",
        application="Firefox"
    )

    if result["status"] == "success":
        data = result["data"]
        data["controls"] = data["controls"][:10]

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
