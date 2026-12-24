"""Opening a database that another version of the engine wrote."""

import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path

from conftest import analyse, engine_command, engine_environment, paste, running_engine

# The layout before the database had a version number, copied from commit 4cba662.
FIRST_LAYOUT = """
CREATE TABLE IF NOT EXISTS documents (
    id TEXT NOT NULL UNIQUE,
    kind TEXT NOT NULL CHECK (kind IN ('cv', 'job')),
    name TEXT NOT NULL,
    added_at TEXT NOT NULL,
    hidden_characters_removed INTEGER NOT NULL,
    position INTEGER PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS lines (
    document_id TEXT NOT NULL REFERENCES documents (id) ON DELETE CASCADE,
    number INTEGER NOT NULL,
    id TEXT NOT NULL,
    text TEXT NOT NULL,
    instruction_like INTEGER NOT NULL,
    PRIMARY KEY (document_id, number)
) WITHOUT ROWID;
INSERT INTO documents VALUES ('old-cv', 'cv', 'My CV', '2026-12-23T09:30:00+00:00', 2, 1);
INSERT INTO lines VALUES ('old-cv', 1, 'L1', 'Robin Sample', 0), ('old-cv', 2, 'L2', 'Python', 0);
"""


def version_of(database: Path) -> int:
    with closing(sqlite3.connect(database)) as connection:
        return connection.execute("PRAGMA user_version").fetchone()[0]


def test_documents_from_before_the_version_number_are_kept_and_can_be_analysed(
    tmp_path: Path, model_folder: Path
):
    database = tmp_path / "meyzra.sqlite"
    with closing(sqlite3.connect(database)) as connection:
        connection.executescript(FIRST_LAYOUT)
    assert version_of(database) == 0

    for _ in range(2):  # The second start finds the new layout.
        engine = running_engine(data_folder=tmp_path, MEYZRA_MODEL_FOLDER=str(model_folder))
        with engine as started, started.client() as client:
            old_cv = client.get("/documents/old-cv").json()
            assert old_cv["name"] == "My CV"
            assert old_cv["hidden_characters_removed"] == 2
            assert [line["text"] for line in old_cv["lines"]] == ["Robin Sample", "Python"]
            analysis = analyse(client, old_cv, paste(client, "Python", kind="job"))
            assert analysis["requirements"][0]["related_line_ids"][0] == "L2"
    assert version_of(database) == 2


def test_a_database_from_a_newer_version_is_refused_and_left_alone(tmp_path: Path):
    database = tmp_path / "meyzra.sqlite"
    with closing(sqlite3.connect(database)) as connection:
        connection.executescript(FIRST_LAYOUT + "PRAGMA user_version = 1000;")
    before = database.read_bytes()

    result = subprocess.run(
        engine_command(),
        env=engine_environment(MEYZRA_DATA_FOLDER=str(tmp_path)),
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert result.returncode == 1
    assert "newer version of Meyzra" in result.stderr
    assert database.read_bytes() == before
