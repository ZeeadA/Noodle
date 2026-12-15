import shutil
import platform
from pathlib import Path

from noodle_core.capabilities.registry import (
    Capability, ExecutionResult
)


class SystemAdapter:

    def memory(self):
        values = {}

        for line in Path("/proc/meminfo").read_text().splitlines():
            key, value = line.split(":", 1)
            values[key] = int(value.split()[0])

        return ExecutionResult(
            status="success",
            verified=True,
            data={
                "total_gib": round(
                    values["MemTotal"] / 1048576, 2
                ),
                "available_gib": round(
                    values["MemAvailable"] / 1048576, 2
                ),
                "swap_total_gib": round(
                    values["SwapTotal"] / 1048576, 2
                ),
                "swap_free_gib": round(
                    values["SwapFree"] / 1048576, 2
                )
            }
        )

    def storage(self):
        usage = shutil.disk_usage("/")

        return ExecutionResult(
            status="success",
            verified=True,
            data={
                "filesystem": "/",
                "total_gib": round(usage.total / 2**30, 2),
                "used_gib": round(usage.used / 2**30, 2),
                "free_gib": round(usage.free / 2**30, 2)
            }
        )

    def battery(self):
        batteries = []

        for device in Path("/sys/class/power_supply").glob("*"):
            try:
                if (device / "type").read_text().strip() != "Battery":
                    continue

                batteries.append({
                    "device": device.name,
                    "percentage": int(
                        (device / "capacity").read_text().strip()
                    ),
                    "status": (
                        device / "status"
                    ).read_text().strip()
                })

            except (OSError, ValueError):
                continue

        return ExecutionResult(
            status="success" if batteries else "unavailable",
            verified=bool(batteries),
            data=batteries
        )

    def operating_system(self):
        return ExecutionResult(
            status="success",
            verified=True,
            data={
                "system": platform.system(),
                "kernel": platform.release(),
                "architecture": platform.machine(),
                "distribution": platform.freedesktop_os_release()
            }
        )

    def register(self, registry):
        capabilities = [
            ("system.memory", "Read current RAM and swap usage",
             self.memory),
            ("system.storage", "Read root filesystem storage usage",
             self.storage),
            ("system.battery", "Read current battery percentage and status",
             self.battery),
            ("system.os", "Identify the operating system",
             self.operating_system)
        ]

        for name, description, handler in capabilities:
            registry.register(Capability(
                name=name,
                description=description,
                handler=handler,
                provider="noodle.system",
                permission="read_only"
            ))
