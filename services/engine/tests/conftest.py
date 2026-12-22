"""Starts the real engine as a separate process, the way the desktop shell does.

Set MEYZRA_ENGINE_COMMAND to the path of a packaged engine to run the same tests against it.
"""

import contextlib
import os
import secrets
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from dataclasses import dataclass

import httpx
import psutil
import pytest

START_TIMEOUT_SECONDS = 30


def engine_command() -> list[str]:
    packaged = os.environ.get("MEYZRA_ENGINE_COMMAND")
    return [packaged] if packaged else [sys.executable, "-m", "meyzra_engine"]


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def engine_environment(**overrides: str | None) -> dict[str, str]:
    """The environment the shell gives the engine. Pass None to leave a variable out."""
    values = {
        **os.environ,
        "MEYZRA_ENGINE_TOKEN": secrets.token_hex(32),
        "MEYZRA_ENGINE_PORT": str(free_port()),
        "MEYZRA_APP_PID": str(os.getpid()),
        **overrides,
    }
    return {name: value for name, value in values.items() if value is not None}


@dataclass
class Engine:
    process: subprocess.Popen
    port: int
    token: str

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def client(self, token: str | None = None) -> httpx.Client:
        return httpx.Client(
            base_url=self.base_url, headers={"Authorization": f"Bearer {token or self.token}"}
        )

    def process_tree(self) -> list[psutil.Process]:
        """The launched process and its children: a virtual environment's Python starts a second."""
        launched = psutil.Process(self.process.pid)
        return [launched, *launched.children(recursive=True)]

    def wait_until_ready(self) -> None:
        deadline = time.monotonic() + START_TIMEOUT_SECONDS
        with self.client() as client:
            while time.monotonic() < deadline:
                if self.process.poll() is not None:
                    pytest.fail(f"The engine exited with code {self.process.returncode}")
                with contextlib.suppress(httpx.TransportError):
                    client.get("/health")
                    return
                time.sleep(0.05)
        pytest.fail(f"The engine did not answer within {START_TIMEOUT_SECONDS} seconds")


@contextlib.contextmanager
def running_engine(app_pid: int | None = None) -> Iterator[Engine]:
    environment = engine_environment(MEYZRA_APP_PID=str(app_pid or os.getpid()))
    engine = Engine(
        process=subprocess.Popen(engine_command(), env=environment),
        port=int(environment["MEYZRA_ENGINE_PORT"]),
        token=environment["MEYZRA_ENGINE_TOKEN"],
    )
    try:
        engine.wait_until_ready()
        yield engine
    finally:
        with contextlib.suppress(psutil.NoSuchProcess):
            for process in engine.process_tree():
                with contextlib.suppress(psutil.NoSuchProcess):
                    process.kill()
        engine.process.wait()


@pytest.fixture(scope="module")
def engine() -> Iterator[Engine]:
    with running_engine() as started:
        yield started
