import json

from .engine import DesktopEngine
from .registry import DesktopToolRegistry


engine = DesktopEngine()
registry = DesktopToolRegistry(engine)

print("=== AVAILABLE TOOLS ===")
print(json.dumps(registry.discover(), indent=2))

print("\n=== VALIDATION TESTS ===")

cases = [
    ("keyboard", {}, "error"),
    ("activate", {}, "error"),
    ("inspect", {}, "error"),
    ("inspect", {"application": 123}, "error"),
    ("inspect", {"application": "kwalletd"}, "error"),
    ("list_apps", {"unexpected": True}, "error"),
    ("desktop_state", {}, "success")
]

for name, arguments, expected in cases:
    result = registry.execute(name, arguments)
    passed = result["status"] == expected

    print(
        "PASS" if passed else "FAIL",
        name,
        arguments
    )

    assert passed, result

print("\nAll registry validation tests passed.")
