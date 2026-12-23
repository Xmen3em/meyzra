"""Starts the real engine as a separate process, the way the desktop shell does.

Set MEYZRA_ENGINE_COMMAND to the path of a packaged engine to run the same tests against it.

Analyses use the real embedding model. The first run downloads it through the engine, about 31 MB,
and later runs reuse it from MODEL_FOLDER.
"""

import contextlib
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import httpx
import psutil
import pytest

START_TIMEOUT_SECONDS = 30
DOWNLOAD_TIMEOUT_SECONDS = 180

MODEL_FOLDER = Path(__file__).parent.parent / ".embedding-model"

# Every engine gets its own folder in here, so that no test touches real documents.
DATA_FOLDERS = tempfile.TemporaryDirectory(prefix="meyzra-tests-", ignore_cleanup_errors=True)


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
        "MEYZRA_DATA_FOLDER": str(Path(DATA_FOLDERS.name) / secrets.token_hex(8)),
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
def running_engine(
    app_pid: int | None = None, data_folder: Path | None = None, **overrides: str
) -> Iterator[Engine]:
    environment = engine_environment(MEYZRA_APP_PID=str(app_pid or os.getpid()), **overrides)
    if data_folder:
        environment["MEYZRA_DATA_FOLDER"] = str(data_folder)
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


@pytest.fixture(scope="module")
def client(engine: Engine) -> Iterator[httpx.Client]:
    with engine.client() as client:
        yield client


def paste(client: httpx.Client, text: str, kind: str = "cv", **fields: str) -> dict:
    response = client.post("/documents", json={"kind": kind, "text": text, **fields})
    assert response.status_code == 201, response.text
    return response.json()


def texts(document: dict) -> list[str]:
    return [line["text"] for line in document["lines"]]


def wait_for_download(client: httpx.Client) -> dict:
    """The status of the embedding model once its download has ended, whether well or badly."""
    deadline = time.monotonic() + DOWNLOAD_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        status = client.get("/embedding-model").json()
        if status["state"] != "downloading":
            return status
        time.sleep(0.05)
    pytest.fail(f"The download did not end within {DOWNLOAD_TIMEOUT_SECONDS} seconds")


@pytest.fixture(scope="session")
def model_folder() -> Path:
    """The real embedding model, downloaded by the engine from the real address if needed."""
    with running_engine(MEYZRA_MODEL_FOLDER=str(MODEL_FOLDER)) as engine, engine.client() as client:
        client.post("/embedding-model/download")
        status = wait_for_download(client)
        assert status["state"] == "ready", status["problem"]
    return MODEL_FOLDER


@pytest.fixture(scope="module")
def analyst(model_folder: Path) -> Iterator[httpx.Client]:
    """A client of an engine that has the embedding model."""
    with running_engine(MEYZRA_MODEL_FOLDER=str(model_folder)) as engine, engine.client() as client:
        yield client


def analyse(client: httpx.Client, cv: dict, job: dict) -> dict:
    response = client.post("/analyses", json={"cv_id": cv["id"], "job_id": job["id"]})
    assert response.status_code == 201, response.text
    return response.json()
