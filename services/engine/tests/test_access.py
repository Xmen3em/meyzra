import subprocess

import httpx
import psutil
import pytest
from conftest import Engine, engine_command, engine_environment

from meyzra_engine import __version__


def test_health_returns_status_and_version(engine: Engine):
    with engine.client() as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": __version__}


@pytest.mark.parametrize("method", ["GET", "POST", "OPTIONS"])
@pytest.mark.parametrize("path", ["/health", "/docs", "/openapi.json", "/no-such-path"])
def test_request_without_a_token_is_refused(engine: Engine, method: str, path: str):
    response = httpx.request(method, engine.base_url + path)

    assert response.status_code == 401
    assert "version" not in response.text


@pytest.mark.parametrize(
    "authorization",
    [
        "Bearer wrong",
        "Bearer",
        "Basic {token}",
        "{token}",
        "Bearer {token}x",
        b"Bearer \xff\xfe",
    ],
)
def test_request_with_a_wrong_token_is_refused(engine: Engine, authorization: str | bytes):
    if isinstance(authorization, str):
        authorization = authorization.format(token=engine.token)

    response = httpx.get(engine.base_url + "/health", headers={"Authorization": authorization})

    assert response.status_code == 401


def test_engine_listens_only_on_the_loopback_address(engine: Engine):
    listening = {
        (connection.laddr.ip, connection.laddr.port)
        for process in engine.process_tree()
        for connection in process.net_connections(kind="inet")
        if connection.status == psutil.CONN_LISTEN
    }

    assert listening == {("127.0.0.1", engine.port)}


@pytest.mark.parametrize("token", [None, "", "   "])
def test_engine_refuses_to_start_without_a_token(token: str | None):
    result = subprocess.run(
        engine_command(),
        env=engine_environment(MEYZRA_ENGINE_TOKEN=token),
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert result.returncode == 2
    assert "MEYZRA_ENGINE_TOKEN" in result.stderr
