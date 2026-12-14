import json
import subprocess
import sys
import threading

from .state import DesktopState


class DesktopAwareness:

    def __init__(self):
        self.state = DesktopState()
        self.process = None
        self.thread = None
        self.lock = threading.RLock()
        self.errors = 0

    @property
    def running(self):
        return (
            self.process is not None
            and self.process.poll() is None
        )

    def start(self):
        if self.running:
            return

        self.process = subprocess.Popen(
            [
                sys.executable,
                "-u",
                "-m",
                "experiments.desktop_engine.events"
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1
        )

        self.thread = threading.Thread(
            target=self.consume,
            args=(self.process,),
            daemon=True
        )

        self.thread.start()

    def consume(self, process):
        for line in process.stdout:
            try:
                record = json.loads(line)

                if not isinstance(record, dict):
                    continue

                required = {
                    "timestamp",
                    "event",
                    "application",
                    "role",
                    "name"
                }

                if not required.issubset(record):
                    continue

                with self.lock:
                    self.state.update(record)

            except json.JSONDecodeError:
                if line.startswith("Event error:"):
                    with self.lock:
                        self.errors += 1

            except Exception:
                with self.lock:
                    self.errors += 1

    def snapshot(self):
        with self.lock:
            result = self.state.snapshot()
            result["monitor_running"] = self.running
            result["monitor_errors"] = self.errors
            result["monitored_apps"] = [
                "Firefox",
                "Dolphin"
            ]
            return result

    def stop(self):
        process = self.process

        if process is None:
            return

        if process.poll() is None:
            process.terminate()

            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

        if self.thread is not None:
            self.thread.join(timeout=3)

        if process.stdout is not None:
            process.stdout.close()

        self.process = None
        self.thread = None
