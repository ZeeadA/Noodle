import socket

from uuid import uuid4
from pathlib import Path

from noodle_core.gateway.server import default_socket_path
from noodle_core.gateway.protocol import (
    send_message,
    receive_message,
    ProtocolError
)


class GatewayError(Exception):

    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


class GatewayClient:

    def __init__(self, path=None, timeout=10):
        self.path = Path(path or default_socket_path())
        self.timeout = timeout

    def call(self, method, **params):
        request_id = uuid4().hex

        request = {
            "id": request_id,
            "method": method,
            "params": params
        }

        with socket.socket(
            socket.AF_UNIX,
            socket.SOCK_STREAM
        ) as connection:

            connection.settimeout(self.timeout)
            connection.connect(str(self.path))

            send_message(connection, request)

            response = receive_message(connection)

        if response.get("id") != request_id:
            raise ProtocolError(
                "Response ID mismatch"
            )

        if response.get("ok") is True:
            if "result" not in response:
                raise ProtocolError("Missing result")

            return response["result"]

        if response.get("ok") is not False:
            raise ProtocolError("Invalid response status")

        error = response.get("error")

        if not isinstance(error, dict):
            raise ProtocolError("Invalid error response")

        raise GatewayError(
            error.get("code", "unknown_error"),
            error.get("message", "Unknown gateway error")
        )
