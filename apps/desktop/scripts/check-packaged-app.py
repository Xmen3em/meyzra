"""Starts a packaged app, waits for its engine to listen, then kills the app.

Run it in the engine's environment, which has psutil, with the path of the app's program:

    uv run python ../../apps/desktop/scripts/check-packaged-app.py <path>

An engine that listens shows that the window opened, the interface loaded, and the shell found the
engine among the app's files. It doesn't show what the window looks like.
"""

import contextlib
import subprocess
import sys
import time

import psutil

START_LIMIT_SECONDS = 60
EXIT_LIMIT_SECONDS = 3


def listening_engine(app: psutil.Process) -> psutil.Process | None:
    for process in app.children(recursive=True):
        with contextlib.suppress(psutil.NoSuchProcess):
            if process.name().startswith("meyzra-engine") and any(
                connection.status == psutil.CONN_LISTEN
                for connection in process.net_connections(kind="tcp")
            ):
                return process
    return None


def wait_for_engine(app: psutil.Popen) -> psutil.Process:
    deadline = time.monotonic() + START_LIMIT_SECONDS
    while time.monotonic() < deadline:
        if app.poll() is not None:
            sys.exit(f"The app ended with code {app.returncode} before its engine was ready.")
        if engine := listening_engine(app):
            return engine
        time.sleep(0.1)
    sys.exit(f"No engine was listening within {START_LIMIT_SECONDS} seconds.")


def main() -> None:
    app = psutil.Popen([sys.argv[1]], stdin=subprocess.DEVNULL)
    try:
        engine = wait_for_engine(app)
        print(f"The app started its engine: {engine.exe()}")
    finally:
        with contextlib.suppress(psutil.NoSuchProcess):
            app.kill()
    _, still_running = psutil.wait_procs([engine], timeout=EXIT_LIMIT_SECONDS)
    if still_running:
        engine.kill()
        sys.exit(f"The engine was still running {EXIT_LIMIT_SECONDS} seconds after the app.")
    print("The engine ended with the app.")


if __name__ == "__main__":
    main()
