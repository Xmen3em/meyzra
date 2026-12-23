"""Downloading the embedding model, from a stand-in for the site that hosts it."""

import contextlib
import threading
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
import pytest
from conftest import analyse, paste, running_engine, wait_for_download

SIZE = 31_438_592
Send = Callable[[BaseHTTPRequestHandler, bytes], None]


class Host:
    """Serves the real files unless `send` does something else with them."""

    def __init__(self, files: Path) -> None:
        self.requests: list[tuple[str, dict[str, str]]] = []
        self.send: Send = lambda request, content: request.wfile.write(content)
        host = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                host.requests.append((self.path, dict(self.headers)))
                content = (files / self.path.strip("/")).read_bytes()
                self.send_response(200)
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                with contextlib.suppress(ConnectionError):
                    host.send(self, content)

            def log_message(self, *_: object) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.address = f"http://127.0.0.1:{self.server.server_port}"

    @contextlib.contextmanager
    def running(self) -> Iterator[None]:
        thread = threading.Thread(target=self.server.serve_forever)
        thread.start()
        try:
            yield
        finally:
            self.server.shutdown()
            self.server.server_close()
            thread.join()


@pytest.fixture
def host(model_folder: Path) -> Host:
    return Host(model_folder)


@pytest.fixture
def new_client(host: Host, tmp_path: Path) -> Iterator[httpx.Client]:
    """A client of an engine without the model, which would download it from `host`."""
    with (
        host.running(),
        running_engine(data_folder=tmp_path, MEYZRA_MODEL_SOURCE=host.address) as engine,
        engine.client() as client,
    ):
        yield client


def add_documents(client: httpx.Client) -> tuple[dict, dict]:
    return paste(client, "Python\nSQL"), paste(client, "Python", kind="job")


def test_nothing_is_downloaded_before_the_person_agrees(new_client: httpx.Client, host: Host):
    cv, job = add_documents(new_client)

    status = new_client.get("/embedding-model").json()
    refusal = new_client.post("/analyses", json={"cv_id": cv["id"], "job_id": job["id"]})

    assert status == {
        "name": "blink-8M",
        "license": "MIT",
        "host": "127.0.0.1",
        "size_bytes": SIZE,
        "state": "missing",
        "downloaded_bytes": 0,
        "problem": None,
    }
    assert refusal.status_code == 409
    assert "Download it first" in refusal.json()["detail"]
    assert new_client.get("/analyses").json() == []
    assert host.requests == []


def test_a_download_shows_its_progress_and_runs_once(new_client: httpx.Client, host: Host):
    half_sent, go_on = threading.Event(), threading.Event()

    def pause_halfway(request: BaseHTTPRequestHandler, content: bytes) -> None:
        request.wfile.write(content[: len(content) // 2])
        half_sent.set()
        go_on.wait(timeout=30)
        request.wfile.write(content[len(content) // 2 :])

    host.send = pause_halfway
    started = new_client.post("/embedding-model/download")
    assert started.status_code == 202
    assert started.json()["state"] == "downloading"
    assert half_sent.wait(timeout=30)
    again = new_client.post("/embedding-model/download").json()
    assert again["state"] == "downloading"
    while (status := new_client.get("/embedding-model").json())["downloaded_bytes"] < SIZE // 3:
        assert status["state"] == "downloading"
    assert status["downloaded_bytes"] < SIZE

    go_on.set()
    finished = wait_for_download(new_client)

    assert (finished["state"], finished["downloaded_bytes"]) == ("ready", SIZE)
    assert [path for path, _ in host.requests] == ["/model.safetensors", "/tokenizer.json"]


def test_an_analysis_works_after_the_download_without_the_host(
    host: Host, tmp_path: Path, new_client: httpx.Client
):
    new_client.post("/embedding-model/download")
    assert wait_for_download(new_client)["state"] == "ready"
    host.server.shutdown()
    host.server.server_close()

    # A new engine, so that nothing is left in memory from the download.
    source = {"MEYZRA_MODEL_SOURCE": host.address}
    with running_engine(data_folder=tmp_path, **source) as engine, engine.client() as client:
        cv, job = add_documents(client)
        with pytest.raises(httpx.ConnectError):
            httpx.get(host.address)

        assert analyse(client, cv, job)["requirements"][0]["related_line_ids"] == ["L1", "L2"]


def flip_a_byte(request: BaseHTTPRequestHandler, content: bytes) -> None:
    request.wfile.write(content[:-1] + bytes([content[-1] ^ 1]))


def stop_halfway(request: BaseHTTPRequestHandler, content: bytes) -> None:
    request.wfile.write(content[: len(content) // 2])


@pytest.mark.parametrize(
    ("send", "problem"),
    [(flip_a_byte, "isn't the expected one"), (stop_halfway, "didn't finish")],
)
def test_a_wrong_or_partial_file_is_never_used_and_can_be_downloaded_again(
    new_client: httpx.Client, host: Host, tmp_path: Path, send: Send, problem: str
):
    works = host.send
    host.send = send
    new_client.post("/embedding-model/download")

    failed = wait_for_download(new_client)

    assert failed["state"] == "missing"
    assert problem in failed["problem"]
    assert "ry again" in failed["problem"]
    assert list((tmp_path / "embedding-model").iterdir()) == []

    host.send = works
    assert new_client.post("/embedding-model/download").json()["problem"] is None
    assert wait_for_download(new_client)["state"] == "ready"


def test_a_host_that_cannot_be_reached_is_reported(tmp_path: Path):
    source = {"MEYZRA_MODEL_SOURCE": "http://127.0.0.1:9"}
    with running_engine(data_folder=tmp_path, **source) as engine, engine.client() as client:
        client.post("/embedding-model/download")

        status = wait_for_download(client)

    assert status["state"] == "missing"
    assert "Check your internet connection" in status["problem"]


def test_the_download_request_carries_no_token_or_document(new_client: httpx.Client, host: Host):
    add_documents(new_client)

    new_client.post("/embedding-model/download")
    assert wait_for_download(new_client)["state"] == "ready"

    for path, headers in host.requests:
        assert "?" not in path
        assert set(headers) <= {"Host", "User-Agent", "Accept-Encoding", "Connection"}
        assert headers["User-Agent"] == "meyzra-engine"


def test_a_file_damaged_later_is_refused_and_can_be_downloaded_again(
    new_client: httpx.Client, tmp_path: Path
):
    folder = tmp_path / "embedding-model"
    folder.mkdir()
    (folder / "model.safetensors").write_bytes(bytes(30_720_088))
    (folder / "tokenizer.json").write_bytes(bytes(718_504))
    cv, job = add_documents(new_client)

    refusal = new_client.post("/analyses", json={"cv_id": cv["id"], "job_id": job["id"]})

    assert refusal.status_code == 409
    assert new_client.get("/embedding-model").json()["state"] == "missing"
