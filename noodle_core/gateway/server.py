import os
import socket
import socketserver
import stat
import struct

from pathlib import Path
from threading import BoundedSemaphore

from noodle_core.gateway.protocol import (
    receive_message,
    send_message,
    ProtocolError
)


def default_socket_path():
    directory = os.environ.get(
        "XDG_RUNTIME_DIR",
        f"/run/user/{os.getuid()}"
    )

    return Path(directory) / "noodle" / "gateway.sock"


class GatewayHandler(socketserver.BaseRequestHandler):

    def handle(self):
        connection = self.request
        connection.settimeout(10)

        try:
            credentials = connection.getsockopt(
                socket.SOL_SOCKET,
                socket.SO_PEERCRED,
                struct.calcsize("3i")
            )

            pid, uid, gid = struct.unpack(
                "3i", credentials
            )

            if uid != os.getuid():
                return

            request = receive_message(connection)

            response = self.server.router.dispatch(
                request
            )

            send_message(connection, response)

        except (
            EOFError,
            OSError,
            ProtocolError
        ):
            return


class GatewayServer(socketserver.ThreadingUnixStreamServer):

    daemon_threads = True
    request_queue_size = 16

    def __init__(self, router, path=None):
        self.router = router
        self.path = Path(path or default_socket_path())
        self.capacity = BoundedSemaphore(16)

        self.path.parent.mkdir(
            mode=0o700,
            parents=True,
            exist_ok=True
        )

        info = self.path.parent.lstat()

        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_mode & 0o077
        ):
            raise PermissionError(
                "Gateway directory must be private"
            )

        if self.path.exists() or self.path.is_symlink():
            raise FileExistsError(
                f"Gateway socket already exists: {self.path}"
            )

        super().__init__(
            str(self.path),
            GatewayHandler
        )

        os.chmod(self.path, 0o600)

        self.socket_inode = self.path.lstat().st_ino

    def process_request(self, request, client_address):
        if not self.capacity.acquire(blocking=False):
            self.shutdown_request(request)
            return

        try:
            super().process_request(
                request,
                client_address
            )
        except BaseException:
            self.capacity.release()
            raise

    def process_request_thread(
        self, request, client_address
    ):
        try:
            super().process_request_thread(
                request,
                client_address
            )
        finally:
            self.capacity.release()

    def server_close(self):
        super().server_close()

        try:
            info = self.path.lstat()

            if (
                stat.S_ISSOCK(info.st_mode)
                and info.st_ino == self.socket_inode
                and info.st_uid == os.getuid()
            ):
                self.path.unlink()

        except FileNotFoundError:
            pass
