import json
from .accessibility import AccessibilityEngine


def main():
    engine = AccessibilityEngine()

    print("=== APPLICATIONS ===")
    print(json.dumps(engine.list_apps(), indent=2))

    for name in ("Firefox", "dolphin"):
        print(f"\n=== {name.upper()} ===")

        try:
            result = engine.inspect(name)

            controls = result.pop("controls")

            print(json.dumps(result, indent=2))
            print("Named visible elements:", len(controls))

            for control in controls[:30]:
                print(
                    control["role"],
                    "|",
                    control["name"],
                    "|",
                    control["actions"]
                )

        except Exception as error:
            print(error)


if __name__ == "__main__":
    main()
