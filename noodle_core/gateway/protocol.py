import json
import struct


MAX_MESSAGE_SIZE = 8 * 1024 * 1024


class ProtocolError(Exception):
    pass


def receive_exact(connection, size):
    data = bytearray()

    while len(data) < size:
        chunk = connection.recv(
            min(size - len(data), 65536)
        )

        if not chunk:
            raise EOFError("Connection closed")

        data.extend(chunk)

    return bytes(data)


def send_message(connection, message):
    if not isinstance(message, dict):
        raise ProtocolError("Message must be an object")

    payload = json.dumps(
        message,
        ensure_ascii=False,
        allow_nan=False
    ).encode("utf-8")

    if len(payload) > MAX_MESSAGE_SIZE:
        raise ProtocolError("Message too large")

    header = struct.pack("!I", len(payload))

    connection.sendall(header + payload)


def receive_message(connection):
    header = receive_exact(connection, 4)
    size = struct.unpack("!I", header)[0]

    if size == 0 or size > MAX_MESSAGE_SIZE:
        raise ProtocolError("Invalid message size")

    payload = receive_exact(connection, size)

    try:
        message = json.loads(payload.decode("utf-8"))
    except (ValueError, UnicodeError) as exc:
        raise ProtocolError("Invalid JSON message") from exc

    if not isinstance(message, dict):
        raise ProtocolError("Message must be an object")

    return message
