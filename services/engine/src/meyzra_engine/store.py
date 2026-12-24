"""Keeps documents and analyses in a SQLite database in the user's app data folder."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from meyzra_engine.analyses import Analysis, AnalysisSummary, DocumentReference, Requirement
from meyzra_engine.documents import Document, DocumentSummary, Line

# Each step takes the database from one version to the next. The database keeps its version in
# user_version. Never change a step that was released: add another one.
STEPS = [
    # The first databases have these tables but no version, hence IF NOT EXISTS.
    (
        """
CREATE TABLE IF NOT EXISTS documents (
    id TEXT NOT NULL UNIQUE,
    kind TEXT NOT NULL CHECK (kind IN ('cv', 'job')),
    name TEXT NOT NULL,
    added_at TEXT NOT NULL,
    hidden_characters_removed INTEGER NOT NULL,
    position INTEGER PRIMARY KEY
)""",
        """
CREATE TABLE IF NOT EXISTS lines (
    document_id TEXT NOT NULL REFERENCES documents (id) ON DELETE CASCADE,
    number INTEGER NOT NULL,
    id TEXT NOT NULL,
    text TEXT NOT NULL,
    instruction_like INTEGER NOT NULL,
    PRIMARY KEY (document_id, number)
) WITHOUT ROWID""",
    ),
    (
        # No ON DELETE CASCADE from documents: deleting one that an analysis uses must fail until
        # the person has agreed to lose the analysis too.
        """
CREATE TABLE analyses (
    id TEXT NOT NULL UNIQUE,
    mode TEXT NOT NULL,
    created_at TEXT NOT NULL,
    cv_id TEXT NOT NULL REFERENCES documents (id),
    job_id TEXT NOT NULL REFERENCES documents (id),
    embedding_model TEXT NOT NULL,
    position INTEGER PRIMARY KEY
)""",
        "CREATE INDEX analyses_by_cv ON analyses (cv_id)",
        "CREATE INDEX analyses_by_job ON analyses (job_id)",
        """
CREATE TABLE requirements (
    analysis_id TEXT NOT NULL REFERENCES analyses (id) ON DELETE CASCADE,
    number INTEGER NOT NULL,
    id TEXT NOT NULL,
    line_id TEXT NOT NULL,
    text TEXT NOT NULL,
    PRIMARY KEY (analysis_id, number)
) WITHOUT ROWID""",
        """
CREATE TABLE related_lines (
    analysis_id TEXT NOT NULL,
    requirement_number INTEGER NOT NULL,
    rank INTEGER NOT NULL,
    line_id TEXT NOT NULL,
    PRIMARY KEY (analysis_id, requirement_number, rank),
    FOREIGN KEY (analysis_id, requirement_number)
        REFERENCES requirements (analysis_id, number) ON DELETE CASCADE
) WITHOUT ROWID""",
    ),
]

SUMMARIES = """
SELECT id, kind, name, added_at, hidden_characters_removed,
    (SELECT count(*) FROM lines WHERE document_id = documents.id) AS line_count
FROM documents
"""

ANALYSIS_SUMMARIES = """
SELECT analyses.id, mode, created_at, embedding_model,
    cv.id AS cv_id, cv.name AS cv_name, job.id AS job_id, job.name AS job_name,
    (SELECT count(*) FROM requirements WHERE analysis_id = analyses.id) AS requirement_count
FROM analyses
    JOIN documents AS cv ON cv.id = cv_id
    JOIN documents AS job ON job.id = job_id
"""


class StoreError(Exception):
    """A reason why the documents can't be opened, worded for the person who sees it in the app."""


class DocumentInUseError(Exception):
    def __init__(self, analyses: int) -> None:
        super().__init__(analyses)
        self.analyses = analyses


class Store:
    def __init__(self, folder: Path) -> None:
        self._file = folder / "meyzra.sqlite"
        try:
            folder.mkdir(parents=True, exist_ok=True)
            with self._connection() as connection:
                _bring_up_to_date(connection)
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

    def delete(self, document_id: str, with_analyses: bool) -> bool:
        """Returns whether there was such a document."""
        used_by = "FROM analyses WHERE ? IN (cv_id, job_id)"
        with self._connection() as connection:
            if with_analyses:
                connection.execute(f"DELETE {used_by}", (document_id,))
            try:
                deleted = connection.execute("DELETE FROM documents WHERE id = ?", (document_id,))
            except sqlite3.IntegrityError:
                count = connection.execute(f"SELECT count(*) {used_by}", (document_id,)).fetchone()
                raise DocumentInUseError(count[0]) from None
            return deleted.rowcount > 0

    def add_analysis(self, analysis: Analysis) -> bool:
        """Returns False if one of its documents was deleted in the meantime."""
        with self._connection() as connection:
            try:
                connection.execute(
                    "INSERT INTO analyses (id, mode, created_at, cv_id, job_id, embedding_model)"
                    " VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        analysis.id,
                        analysis.mode,
                        analysis.created_at.isoformat(),
                        analysis.cv.id,
                        analysis.job.id,
                        analysis.embedding_model,
                    ),
                )
            except sqlite3.IntegrityError:
                return False
            numbered = list(enumerate(analysis.requirements, start=1))
            connection.executemany(
                "INSERT INTO requirements (analysis_id, number, id, line_id, text)"
                " VALUES (?, ?, ?, ?, ?)",
                [(analysis.id, number, r.id, r.line_id, r.text) for number, r in numbered],
            )
            connection.executemany(
                "INSERT INTO related_lines (analysis_id, requirement_number, rank, line_id)"
                " VALUES (?, ?, ?, ?)",
                [
                    (analysis.id, number, rank, line_id)
                    for number, requirement in numbered
                    for rank, line_id in enumerate(requirement.related_line_ids, start=1)
                ],
            )
        return True

    def analysis_summaries(self) -> list[AnalysisSummary]:
        """Every analysis without its requirements, newest first."""
        with self._connection() as connection:
            rows = connection.execute(
                f"{ANALYSIS_SUMMARIES} ORDER BY analyses.position DESC"
            ).fetchall()
        return [AnalysisSummary(**_with_references(row)) for row in rows]

    def get_analysis(self, analysis_id: str) -> Analysis | None:
        with self._connection() as connection:
            summary = connection.execute(
                f"{ANALYSIS_SUMMARIES} WHERE analyses.id = ?", (analysis_id,)
            ).fetchone()
            if summary is None:
                return None
            requirements = connection.execute(
                "SELECT number, id, line_id, text FROM requirements WHERE analysis_id = ?"
                " ORDER BY number",
                (analysis_id,),
            ).fetchall()
            related = connection.execute(
                "SELECT requirement_number, line_id FROM related_lines WHERE analysis_id = ?"
                " ORDER BY requirement_number, rank",
                (analysis_id,),
            ).fetchall()
        related_line_ids: dict[int, list[str]] = {row["number"]: [] for row in requirements}
        for number, line_id in related:
            related_line_ids[number].append(line_id)
        return Analysis(
            **_with_references(summary),
            requirements=[
                Requirement(**row, related_line_ids=related_line_ids[row["number"]])
                for row in requirements
            ],
        )

    def delete_analysis(self, analysis_id: str) -> bool:
        """Returns whether there was such an analysis."""
        with self._connection() as connection:
            deleted = connection.execute("DELETE FROM analyses WHERE id = ?", (analysis_id,))
            return deleted.rowcount > 0


def _bring_up_to_date(connection: sqlite3.Connection) -> None:
    """Runs the steps that this database is missing. If one fails, none of them happened."""
    connection.execute("BEGIN IMMEDIATE")
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if version > len(STEPS):
        raise StoreError(
            "Your documents were saved by a newer version of Meyzra. "
            "Install the latest version to open them."
        )
    if version < len(STEPS):
        for step in STEPS[version:]:
            for statement in step:
                connection.execute(statement)
        connection.execute(f"PRAGMA user_version = {len(STEPS)}")


def _with_references(row: sqlite3.Row) -> dict[str, Any]:
    return {
        **dict(row),
        "cv": DocumentReference(id=row["cv_id"], name=row["cv_name"]),
        "job": DocumentReference(id=row["job_id"], name=row["job_name"]),
    }
