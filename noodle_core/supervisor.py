"""Noodle unified application supervisor."""

import os
import sys
import time
import stat
import socket
import signal
import fcntl
import subprocess
import urllib.request

from pathlib import Path
from threading import Event

from noodle_core.gateway.client import GatewayClient


ROOT = Path(__file__).resolve().parent.parent
HOME = Path.home()

SYSTEM_PYTHON = "/usr/bin/python3"

HERMES_PYTHON = Path(os.environ.get(
    "NOODLE_HERMES_PYTHON",
    str(HOME / "Noodle-Research/hermes-agent/.venv/bin/python")
))

HERMES_HOME = Path(os.environ.get(
    "HERMES_HOME",
    str(HOME / "Noodle-Research/hermes-test-profile")
))

RUNTIME = Path(os.environ.get(
    "XDG_RUNTIME_DIR",
    f"/run/user/{os.getuid()}"
)) / "noodle"

DATA = HOME / ".local/share/noodle/integration"
LOGS = HOME / ".local/state/noodle/logs"

DESKTOP_SOCKET = RUNTIME / "desktop.sock"
CORE_SOCKET = RUNTIME / "gateway.sock"


class Supervisor:

    def __init__(self):
        self.processes = {}
        self.stop = Event()
        self.lock = None

    def log(self, message):
        print("[Noodle]", message, flush=True)

    def private_directory(self, path):
        path.mkdir(
            mode=0o700,
            parents=True,
            exist_ok=True
        )

        info = path.lstat()

        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_mode & 0o077
        ):
            raise PermissionError(
                f"Directory must be private: {path}"
            )

    def acquire_lock(self):
        fd = os.open(
            RUNTIME / "supervisor.lock",
            os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW,
            0o600
        )

        self.lock = os.fdopen(fd, "w")

        try:
            fcntl.flock(
                self.lock,
                fcntl.LOCK_EX | fcntl.LOCK_NB
            )
        except BlockingIOError:
            raise RuntimeError("Noodle is already running")

    def recover_socket(self, path):
        try:
            info = path.lstat()
        except FileNotFoundError:
            return

        if (
            not stat.S_ISSOCK(info.st_mode)
            or info.st_uid != os.getuid()
        ):
            raise RuntimeError(
                f"Unsafe socket path: {path}"
            )

        with socket.socket(
            socket.AF_UNIX,
            socket.SOCK_STREAM
        ) as client:
            client.settimeout(2)

            try:
                client.connect(str(path))
            except ConnectionRefusedError:
                pass
            except OSError as exc:
                raise RuntimeError(
                    f"Cannot establish socket status: {path}"
                ) from exc
            else:
                raise RuntimeError(
                    f"Service already running: {path}"
                )

        current = path.lstat()

        if (
            current.st_ino != info.st_ino
            or current.st_dev != info.st_dev
            or current.st_uid != os.getuid()
            or not stat.S_ISSOCK(current.st_mode)
        ):
            raise RuntimeError(
                f"Socket changed during recovery: {path}"
            )

        path.unlink()
        self.log(f"Recovered abandoned socket: {path.name}")

    def check_ollama(self):
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({})
        )

        try:
            with opener.open(
                "http://127.0.0.1:11434/api/tags",
                timeout=5
            ) as response:
                if response.status != 200:
                    raise RuntimeError("Ollama is unavailable")

        except Exception as exc:
            raise RuntimeError(
                "Ollama is not responding on localhost"
            ) from exc

        self.log("Ollama is ready")

    def start_process(self, name, command, env=None):
        self.log(f"Starting {name}")

        logfile = LOGS / f"{name}.log"

        if logfile.exists() and logfile.stat().st_size > 5_000_000:
            logfile.replace(LOGS / f"{name}.previous.log")

        fd = os.open(
            logfile,
            os.O_WRONLY | os.O_CREAT |
            os.O_APPEND | os.O_NOFOLLOW,
            0o600
        )

        with os.fdopen(fd, "a") as output:
            process = subprocess.Popen(
                command,
                cwd=ROOT,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.STDOUT,
                start_new_session=True
            )

        self.processes[name] = process
        return process

    def wait_ready(self, name, path, expected_service, timeout):
        deadline = time.monotonic() + timeout
        client = GatewayClient(path=path, timeout=1)

        while time.monotonic() < deadline:
            if self.stop.is_set():
                raise RuntimeError("Startup cancelled")

            process = self.processes[name]

            if process.poll() is not None:
                raise RuntimeError(
                    f"{name} exited during startup. "
                    f"See {LOGS / (name + '.log')}"
                )

            try:
                result = client.call("system.ping")

                if (
                    result.get("service") == expected_service
                    and result.get("status") == "ready"
                ):
                    self.log(f"{name} is ready")
                    return

            except Exception:
                pass

            self.stop.wait(0.25)

        raise RuntimeError(
            f"{name} did not become ready"
        )

    def stop_process(self, name):
        process = self.processes.get(name)

        if process is None or process.poll() is not None:
            return

        self.log(f"Stopping {name}")
        process.terminate()

        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            self.log(f"Forcing {name} shutdown")
            process.kill()
            process.wait(timeout=5)

    def shutdown(self):
        for name in ("gui", "core", "desktop"):
            try:
                self.stop_process(name)
            except Exception as exc:
                self.log(f"Shutdown error: {exc}")

        if self.lock is not None:
            self.lock.close()

    def run(self):
        os.umask(0o077)

        for directory in (RUNTIME, DATA, LOGS):
            self.private_directory(directory)

        self.acquire_lock()

        if not HERMES_PYTHON.is_file():
            raise RuntimeError("Hermes environment not found")

        if not HERMES_HOME.is_dir():
            raise RuntimeError("Hermes profile not found")

        self.check_ollama()

        for path in (DESKTOP_SOCKET, CORE_SOCKET):
            self.recover_socket(path)

        env = os.environ.copy()
        env["HERMES_HOME"] = str(HERMES_HOME)
        env["HERMES_SINGLE_QUERY_SESSION"] = "1"
        env["NOODLE_BACKEND"] = "unified"
        env["NOODLE_CORE_SOCKET"] = str(CORE_SOCKET)

        self.start_process(
            "desktop",
            [
                SYSTEM_PYTHON,
                "-m",
                "noodle_core.devices.desktop.service"
            ],
            env
        )

        self.wait_ready(
            "desktop",
            DESKTOP_SOCKET,
            "noodle.desktop",
            timeout=30
        )

        self.start_process(
            "core",
            [
                str(HERMES_PYTHON),
                "-m",
                "noodle_core.gateway.service",
                "--memory",
                str(DATA / "memory.db")
            ],
            env
        )

        self.wait_ready(
            "core",
            CORE_SOCKET,
            "noodle",
            timeout=60
        )

        gui = self.start_process(
            "gui",
            [
                SYSTEM_PYTHON,
                "-m",
                "interface.desktop"
            ],
            env
        )

        self.log("Noodle is running")

        while not self.stop.wait(0.5):
            if gui.poll() is not None:
                return gui.returncode

            for name in ("desktop", "core"):
                if self.processes[name].poll() is not None:
                    raise RuntimeError(
                        f"{name} stopped unexpectedly"
                    )

        return 0


def main():
    supervisor = Supervisor()

    def request_shutdown(signum, frame):
        supervisor.stop.set()

    signal.signal(signal.SIGINT, request_shutdown)
    signal.signal(signal.SIGTERM, request_shutdown)

    try:
        return supervisor.run()

    except Exception as exc:
        supervisor.log(f"ERROR: {exc}")
        return 1

    finally:
        supervisor.shutdown()


if __name__ == "__main__":
    sys.exit(main())
