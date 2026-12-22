import subprocess
import sys
import time

import httpx
import psutil
import pytest
from conftest import engine_command, engine_environment, running_engine

EXIT_LIMIT_SECONDS = 3


@pytest.fixture
def app_process():
    """Stands in for the desktop app. It is not the engine's parent; this test process is."""
    process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(300)"])
    yield process
    process.kill()
    process.wait()


def test_engine_exits_when_the_app_process_disappears(app_process: subprocess.Popen):
    with running_engine(app_pid=app_process.pid) as engine:
        engine_processes = engine.process_tree()

        app_process.kill()
        _, still_running = psutil.wait_procs(engine_processes, timeout=EXIT_LIMIT_SECONDS)

        assert still_running == []


def test_engine_exits_on_time_with_a_connection_still_open(app_process: subprocess.Popen):
    with (
        running_engine(app_pid=app_process.pid) as engine,
        httpx.stream("GET", engine.base_url + "/health") as _,
    ):
        engine_processes = engine.process_tree()

        app_process.kill()
        _, still_running = psutil.wait_procs(engine_processes, timeout=EXIT_LIMIT_SECONDS)

        assert still_running == []


def test_engine_exits_when_the_app_process_disappears_during_startup(
    app_process: subprocess.Popen,
):
    environment = engine_environment(MEYZRA_APP_PID=str(app_process.pid))
    launched = psutil.Popen(engine_command(), env=environment)

    app_process.kill()
    app_process.wait()
    killed_at = time.monotonic()
    launched.wait(timeout=30)

    assert time.monotonic() - killed_at <= EXIT_LIMIT_SECONDS


def test_engine_keeps_running_while_the_app_process_is_alive(app_process: subprocess.Popen):
    with running_engine(app_pid=app_process.pid) as engine, engine.client() as client:
        time.sleep(EXIT_LIMIT_SECONDS + 1)

        assert client.get("/health").status_code == 200


def test_engine_does_not_start_when_the_app_is_already_gone(app_process: subprocess.Popen):
    app_process.kill()
    app_process.wait()

    result = subprocess.run(
        engine_command(),
        env=engine_environment(MEYZRA_APP_PID=str(app_process.pid)),
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert result.returncode != 0
    assert "app is not running" in result.stderr


@pytest.mark.parametrize("variable", ["MEYZRA_APP_PID", "MEYZRA_ENGINE_PORT"])
@pytest.mark.parametrize("value", [None, "not-a-number", "0"])
def test_engine_refuses_to_start_without_a_usable_number(variable: str, value: str | None):
    result = subprocess.run(
        engine_command(),
        env=engine_environment(**{variable: value}),
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert result.returncode == 2
    assert variable in result.stderr
