"""Starts the engine. The desktop shell passes its settings through the environment."""

import contextlib
import os
import socket
import sys
import threading
from dataclasses import dataclass
from pathlib import Path

import psutil

LOOPBACK = "127.0.0.1"
HIGHEST_PORT = 65535
ZOMBIE_CHECK_SECONDS = 0.5


class StartError(Exception):
    """A reason not to start, worded for the person who sees it in the app."""


class SettingsError(StartError):
    pass


@dataclass(frozen=True)
class Settings:
    token: str
    port: int
    app_pid: int
    data_folder: Path
    model_folder: Path
    model_source: str | None

    @classmethod
    def take_from_environment(cls) -> "Settings":
        # pop, not get: programs the engine starts later must not inherit the token.
        token = os.environ.pop("MEYZRA_ENGINE_TOKEN", "").strip()
        if not token:
            raise SettingsError("MEYZRA_ENGINE_TOKEN is not set. The engine needs an access token.")
        port = _positive_number("MEYZRA_ENGINE_PORT")
        if port > HIGHEST_PORT:
            raise SettingsError(f"MEYZRA_ENGINE_PORT must be at most {HIGHEST_PORT}.")
        data_folder = os.environ.get("MEYZRA_DATA_FOLDER", "").strip()
        if not data_folder:
            raise SettingsError(
                "MEYZRA_DATA_FOLDER is not set. The engine needs a folder for documents."
            )
        return cls(
            token=token,
            port=port,
            app_pid=_positive_number("MEYZRA_APP_PID"),
            data_folder=Path(data_folder),
            # Only tests set these two. The checksums are fixed, so they can't bring another model.
            model_folder=Path(
                os.environ.get("MEYZRA_MODEL_FOLDER") or Path(data_folder) / "embedding-model"
            ),
            model_source=os.environ.get("MEYZRA_MODEL_SOURCE") or None,
        )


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


def _exit_with_app(app: psutil.Process) -> None:
    """Ends the engine as soon as the app is gone, however the app ended.

    This watches the app itself, not the parent process, because a launcher in between (such as
    uv or a virtual environment's Python) outlives the app. Nobody is left to wait for an answer,
    so running requests are cut off.
    """
    try:
        # Outside Windows, an app that has ended keeps its process ID until its parent collects it,
        # and wait() alone would go on waiting for that.
        while app.status() != psutil.STATUS_ZOMBIE:
            with contextlib.suppress(psutil.TimeoutExpired):
                app.wait(timeout=ZOMBIE_CHECK_SECONDS)
                break
    finally:
        os._exit(0)


def run() -> None:
    settings = Settings.take_from_environment()
    app = _find_app(settings.app_pid)
    threading.Thread(target=_exit_with_app, args=(app,), daemon=True).start()

    # Imported here because it takes over a second, and the app can be closed during that time.
    import uvicorn

    from meyzra_engine.api import create_api
    from meyzra_engine.store import Store, StoreError
    from meyzra_engine.weights import SOURCE, EmbeddingWeights

    try:
        store = Store(settings.data_folder)
    except StoreError as error:
        raise StartError(str(error)) from error
    weights = EmbeddingWeights(settings.model_folder, settings.model_source or SOURCE)
    api = create_api(settings.token, store, weights)
    listener = _listen_on_loopback(settings.port)
    config = uvicorn.Config(api, log_level="warning", access_log=False)
    uvicorn.Server(config).run(sockets=[listener])


def main() -> None:
    try:
        run()
    except StartError as error:
        print(error, file=sys.stderr)
        sys.exit(2 if isinstance(error, SettingsError) else 1)


if __name__ == "__main__":
    main()
