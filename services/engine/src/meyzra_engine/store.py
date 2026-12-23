"""Keeps documents in a SQLite database in the user's app data folder."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from meyzra_engine.documents import Document, DocumentSummary, Line

SCHEMA = """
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
"""

SUMMARIES = """
SELECT id, kind, name, added_at, hidden_characters_removed,
    (SELECT count(*) FROM lines WHERE document_id = documents.id) AS line_count
FROM documents
"""


class StoreError(Exception):
    """A reason why the documents can't be opened, worded for the person who sees it in the app."""


class Store:
    def __init__(self, folder: Path) -> None:
        self._file = folder / "meyzra.sqlite"
        try:
            folder.mkdir(parents=True, exist_ok=True)
            with self._connection() as connection:
                connection.executescript(SCHEMA)
        except (OSError, sqlite3.Error) as error:
            raise StoreError(
                f"Your documents couldn't be opened at {self._file}: {error}"
            ) from error

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        """One connection per use, because the API answers requests on several threads."""
        connection = sqlite3.connect(self._file)
        try:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            # Without this, SQLite leaves the text of deleted documents in the file.
            connection.execute("PRAGMA secure_delete = ON")
            with connection:
                yield connection
        finally:
            connection.close()

    def add(self, document: Document) -> None:
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO documents (id, kind, name, added_at, hidden_characters_removed)"
                " VALUES (?, ?, ?, ?, ?)",
                (
                    document.id,
                    document.kind,
                    document.name,
                    document.added_at.isoformat(),
                    document.hidden_characters_removed,
                ),
            )
            connection.executemany(
                "INSERT INTO lines (document_id, number, id, text, instruction_like)"
                " VALUES (?, ?, ?, ?, ?)",
                [
                    (document.id, number, line.id, line.text, line.instruction_like)
                    for number, line in enumerate(document.lines, start=1)
                ],
            )

    def summaries(self) -> list[DocumentSummary]:
        """Every document without its lines, newest first."""
        with self._connection() as connection:
            rows = connection.execute(f"{SUMMARIES} ORDER BY position DESC").fetchall()
        return [DocumentSummary(**row) for row in rows]

    def get(self, document_id: str) -> Document | None:
        with self._connection() as connection:
            summary = connection.execute(f"{SUMMARIES} WHERE id = ?", (document_id,)).fetchone()
            if summary is None:
                return None
            lines = connection.execute(
                "SELECT id, text, instruction_like FROM lines WHERE document_id = ?"
                " ORDER BY number",
                (document_id,),
            ).fetchall()
        return Document(**summary, lines=[Line(**line) for line in lines])

    def delete(self, document_id: str) -> bool:
        """Returns whether there was such a document."""
        with self._connection() as connection:
            deleted = connection.execute("DELETE FROM documents WHERE id = ?", (document_id,))
            return deleted.rowcount > 0
