"""Authentication for local desktop action requests."""

import os
import stat
import secrets
import hmac

from pathlib import Path


def key_path():
    runtime = Path(os.environ.get(
        "XDG_RUNTIME_DIR",
        f"/run/user/{os.getuid()}"
    ))

    return runtime / "noodle" / "desktop-action.key"


def load_key():
    path = key_path()

    fd = os.open(
        path,
        os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    )

    with os.fdopen(fd, "rb") as handle:
        info = os.fstat(handle.fileno())

        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_mode & 0o077
        ):
            raise PermissionError("Unsafe desktop authentication key")

        key = handle.read(33)

    if len(key) != 32:
        raise ValueError("Invalid desktop authentication key")

    return key


def initialize_key():
    path = key_path()

    path.parent.mkdir(
        mode=0o700,
        parents=True,
        exist_ok=True
    )

    info = path.parent.lstat()

    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.getuid()
        or info.st_mode & 0o077
    ):
        raise PermissionError("Unsafe runtime directory")

    try:
        fd = os.open(
            path,
            os.O_WRONLY | os.O_CREAT |
            os.O_EXCL | os.O_NOFOLLOW,
            0o600
        )

    except FileExistsError:
        return load_key()

    with os.fdopen(fd, "wb") as handle:
        handle.write(secrets.token_bytes(32))

    return load_key()


def action_token():
    return load_key().hex()


def verify_token(token):
    if not isinstance(token, str) or len(token) != 64:
        return False

    try:
        return hmac.compare_digest(
            action_token(),
            token
        )
    except (OSError, ValueError, TypeError):
        return False
