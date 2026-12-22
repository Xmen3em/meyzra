"""Starts the engine. The desktop shell passes its settings through the environment."""

import os
import socket
import sys
import threading
import time
from dataclasses import dataclass

import psutil
import uvicorn

from meyzra_engine.api import create_api

LOOPBACK = "127.0.0.1"
HIGHEST_PORT = 65535
# The engine has 3 seconds to exit after the app is gone. Whatever is still running by this
# point is cut off.
SHUTDOWN_GRACE_SECONDS = 1.5


class StartError(Exception):
    """A reason not to start, worded for the person who sees it in the app."""


class SettingsError(StartError):
    pass


@dataclass(frozen=True)
class Settings:
    token: str
    port: int
    app_pid: int

    @classmethod
    def take_from_environment(cls) -> "Settings":
        # pop, not get: programs the engine starts later must not inherit the token.
        token = os.environ.pop("MEYZRA_ENGINE_TOKEN", "").strip()
        if not token:
            raise SettingsError("MEYZRA_ENGINE_TOKEN is not set. The engine needs an access token.")
        port = _positive_number("MEYZRA_ENGINE_PORT")
        if port > HIGHEST_PORT:
            raise SettingsError(f"MEYZRA_ENGINE_PORT must be at most {HIGHEST_PORT}.")
        return cls(token=token, port=port, app_pid=_positive_number("MEYZRA_APP_PID"))


def _positive_number(variable: str) -> int:
    value = os.environ.get(variable, "")
    if not (value.isascii() and value.isdigit() and int(value) > 0):
        raise SettingsError(f"{variable} must be a positive whole number, not {value!r}.")
    return int(value)


def _find_app(pid: int) -> psutil.Process:
    try:
        return psutil.Process(pid)
    except psutil.NoSuchProcess:
        raise StartError(f"The Meyzra app is not running (process {pid}).") from None


def _listen_on_loopback(port: int) -> socket.socket:
    listener = socket.socket()
    if sys.platform == "win32":
        # Without this, another program could bind the same port and receive the token.
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    try:
        listener.bind((LOOPBACK, port))
    except OSError as error:
        raise StartError(f"The engine could not use port {port}: {error.strerror}.") from error
    return listener


def _exit_with_app(app: psutil.Process, server: uvicorn.Server) -> None:
    """Watches the app itself, not the parent process.

    In a single-file build the parent is PyInstaller's bootloader, which outlives the app.
    """
    try:
        app.wait()
    finally:
        server.should_exit = True
        time.sleep(SHUTDOWN_GRACE_SECONDS)
        os._exit(1)


def run() -> None:
    settings = Settings.take_from_environment()
    app = _find_app(settings.app_pid)
    listener = _listen_on_loopback(settings.port)
    server = uvicorn.Server(
        uvicorn.Config(create_api(settings.token), log_level="warning", access_log=False)
    )
    threading.Thread(target=_exit_with_app, args=(app, server), daemon=True).start()
    server.run(sockets=[listener])


def main() -> None:
    try:
        run()
    except StartError as error:
        print(error, file=sys.stderr)
        sys.exit(2 if isinstance(error, SettingsError) else 1)


if __name__ == "__main__":
    main()
