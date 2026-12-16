import subprocess


def initialize_accessibility():
    command = [
        "gdbus",
        "call",
        "--session",
        "--dest", "org.a11y.Bus",
        "--object-path", "/org/a11y/bus",
    ]

    try:
        result = subprocess.run(
            command + [
                "--method",
                "org.freedesktop.DBus.Properties.Get",
                "org.a11y.Status",
                "IsEnabled",
            ],
            capture_output=True,
            text=True,
            timeout=5,
            check=True
        )

        if "<true>" in result.stdout:
            return {
                "enabled": True,
                "changed": False
            }

        subprocess.run(
            command + [
                "--method",
                "org.freedesktop.DBus.Properties.Set",
                "org.a11y.Status",
                "IsEnabled",
                "<true>",
            ],
            capture_output=True,
            text=True,
            timeout=5,
            check=True
        )

        result = subprocess.run(
            command + [
                "--method",
                "org.freedesktop.DBus.Properties.Get",
                "org.a11y.Status",
                "IsEnabled",
            ],
            capture_output=True,
            text=True,
            timeout=5,
            check=True
        )

        return {
            "enabled": "<true>" in result.stdout,
            "changed": True
        }

    except Exception as exc:
        return {
            "enabled": False,
            "changed": False,
            "error": str(exc)
        }
