import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from conftest import engine_command, engine_environment, paste, running_engine

CV_TEXT = """\
Robin Sample
Data Engineer

Built ETL pipelines in Python and Airflow.
Cut warehouse costs by 30%.
"""
JOB_TEXT = "Senior Data Engineer\nYou have three years of Python experience."


@pytest.mark.parametrize("kind", ["cv", "job"])
def test_pasted_text_becomes_ordered_lines(client: httpx.Client, kind: str):
    document = paste(client, CV_TEXT, kind=kind)

    assert document["kind"] == kind
    assert [(line["id"], line["text"]) for line in document["lines"]] == [
        ("L1", "Robin Sample"),
        ("L2", "Data Engineer"),
        ("L3", "Built ETL pipelines in Python and Airflow."),
        ("L4", "Cut warehouse costs by 30%."),
    ]


def test_a_document_reads_back_as_it_was_added(client: httpx.Client):
    added = paste(client, CV_TEXT)

    response = client.get(f"/documents/{added['id']}")

    assert response.status_code == 200
    assert response.json() == added


def test_the_list_shows_each_document_without_its_text(client: httpx.Client):
    cv = paste(client, CV_TEXT, name="My CV")
    job = paste(client, JOB_TEXT, kind="job", name="Example Freight")

    listed = client.get("/documents").json()

    assert listed[:2] == [
        {
            "id": job["id"],
            "kind": "job",
            "name": "Example Freight",
            "added_at": job["added_at"],
            "line_count": 2,
        },
        {
            "id": cv["id"],
            "kind": "cv",
            "name": "My CV",
            "added_at": cv["added_at"],
            "line_count": 4,
        },
    ]
    age = datetime.now(UTC) - datetime.fromisoformat(cv["added_at"])
    assert timedelta(0) <= age < timedelta(minutes=1)


@pytest.mark.parametrize("fields", [{}, {"name": " \u200b "}])
def test_a_document_without_a_name_is_named_after_its_first_line(client: httpx.Client, fields):
    assert paste(client, JOB_TEXT, kind="job", **fields)["name"] == "Senior Data Engineer"


@pytest.mark.parametrize("text", ["", " \n\t\n", "\u200b\n\ufeff", "---\n\u2022"])
def test_text_with_nothing_to_read_is_refused_and_not_saved(client: httpx.Client, text: str):
    before = client.get("/documents").json()

    response = client.post("/documents", json={"kind": "cv", "text": text})

    assert response.status_code == 422
    assert "no text" in response.json()["detail"]
    assert client.get("/documents").json() == before


def test_text_that_is_far_too_long_is_refused(client: httpx.Client):
    response = client.post("/documents", json={"kind": "job", "text": "word " * 100_000})

    assert response.status_code == 422
    assert "too long" in response.json()["detail"]


def test_an_unknown_document_is_not_found(client: httpx.Client):
    assert client.get("/documents/no-such-document").status_code == 404


def test_documents_are_unchanged_after_a_restart(tmp_path: Path):
    folder = tmp_path / "not created yet"
    with running_engine(data_folder=folder) as engine, engine.client() as client:
        cv, job = paste(client, CV_TEXT), paste(client, JOB_TEXT, kind="job")

    with running_engine(data_folder=folder) as engine, engine.client() as client:
        assert client.get(f"/documents/{cv['id']}").json() == cv
        assert client.get(f"/documents/{job['id']}").json() == job
        assert [document["id"] for document in client.get("/documents").json()] == [
            job["id"],
            cv["id"],
        ]


def test_a_deleted_document_is_gone(client: httpx.Client):
    kept, deleted = paste(client, CV_TEXT), paste(client, JOB_TEXT, kind="job")

    response = client.delete(f"/documents/{deleted['id']}")

    assert response.status_code == 204
    assert client.get(f"/documents/{deleted['id']}").status_code == 404
    assert deleted["id"] not in [document["id"] for document in client.get("/documents").json()]
    assert client.get(f"/documents/{kept['id']}").json() == kept


def test_deleting_an_unknown_document_is_not_found(client: httpx.Client):
    assert client.delete("/documents/no-such-document").status_code == 404


def test_no_text_of_a_deleted_document_is_left_on_disk(tmp_path: Path):
    def folder_contents() -> bytes:
        return b"".join(file.read_bytes() for file in tmp_path.rglob("*") if file.is_file())

    # Long enough to fill many pages of the database, which are freed at different times.
    text = "\n".join(f"Marker {number} in this CV" for number in range(2000))
    with running_engine(data_folder=tmp_path) as engine, engine.client() as client:
        document = paste(client, text, name="Marker name")
        assert folder_contents().count(b"Marker") >= 2000

        client.delete(f"/documents/{document['id']}")

        assert b"Marker" not in folder_contents()


def start_and_fail(**environment: str | None) -> subprocess.CompletedProcess:
    return subprocess.run(
        engine_command(),
        env=engine_environment(**environment),
        capture_output=True,
        text=True,
        timeout=30,
    )


@pytest.mark.parametrize("folder", [None, "  "])
def test_engine_refuses_to_start_without_a_data_folder(folder: str | None):
    result = start_and_fail(MEYZRA_DATA_FOLDER=folder)

    assert result.returncode == 2
    assert "MEYZRA_DATA_FOLDER" in result.stderr


def test_engine_says_when_its_documents_cannot_be_opened_and_leaves_them_alone(tmp_path: Path):
    damaged = tmp_path / "meyzra.sqlite"
    damaged.write_bytes(b"not a database" * 100)

    result = start_and_fail(MEYZRA_DATA_FOLDER=str(tmp_path))

    assert result.returncode == 1
    assert result.stderr.strip().startswith("Your documents couldn't be opened")
    assert str(damaged) in result.stderr
    assert damaged.read_bytes() == b"not a database" * 100


def test_engine_says_when_its_data_folder_cannot_be_created(tmp_path: Path):
    in_the_way = tmp_path / "file"
    in_the_way.touch()

    result = start_and_fail(MEYZRA_DATA_FOLDER=str(in_the_way / "folder"))

    assert result.returncode == 1
    assert result.stderr.strip().startswith("Your documents couldn't be opened")
