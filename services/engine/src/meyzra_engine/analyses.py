"""Compares a job description with a CV without a language model.

Two lines being similar doesn't prove that one answers the other. So the lines found here are only
"related", and whether the CV covers a requirement stays unknown.
"""

from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4

from pydantic import AwareDatetime, BaseModel

from meyzra_engine.documents import Document, Line
from meyzra_engine.embedding import EmbeddingModel, Vector, closeness
from meyzra_engine.requirements import split_into_requirements

RELATED_LINES = 5
# About 7 seconds. 200 requirements and 10,000 CV lines are still allowed.
MOST_COMPARISONS = 2_000_000

# Without a language model there is no evidence, so no other coverage can even be expressed.
Coverage = Literal["unknown"]
Mode = Literal["similarity"]


class AnalysisError(Exception):
    """A reason not to run an analysis, worded for the person who started it."""


class Requirement(BaseModel):
    id: str
    # The line of the job description that it starts on.
    line_id: str
    text: str
    coverage: Coverage = "unknown"
    # Lines of the CV, closest first. There is no score, because it would look like a match rate.
    related_line_ids: list[str]


class DocumentReference(BaseModel):
    id: str
    name: str


class AnalysisSummary(BaseModel):
    id: str
    mode: Mode
    created_at: AwareDatetime
    cv: DocumentReference
    job: DocumentReference
    requirement_count: int


class Analysis(AnalysisSummary):
    embedding_model: str
    requirements: list[Requirement]


def analyse_by_similarity(
    cv: Document, job: Document, model: EmbeddingModel, model_name: str
) -> Analysis:
    if cv.kind != "cv" or job.kind != "job":
        raise AnalysisError("An analysis needs one CV and one job description.")
    found = split_into_requirements(job.lines)
    if not found:
        raise AnalysisError("No requirements were found in this job description.")

    if len(found) * len(cv.lines) > MOST_COMPARISONS:
        raise AnalysisError(
            "These documents have too many lines to compare. Add a shorter version of one of them."
        )

    cv_lines = [
        (line, vector)
        for line in cv.lines
        if any(map(str.isalnum, line.text)) and (vector := model.embed(line.text))
    ]
    requirements = [
        Requirement(
            id=f"R{number}",
            line_id=line_id,
            text=text,
            related_line_ids=_closest_lines(model.embed(text), cv_lines),
        )
        for number, (line_id, text) in enumerate(found, start=1)
    ]
    return Analysis(
        id=uuid4().hex,
        mode="similarity",
        created_at=datetime.now(UTC),
        cv=DocumentReference(id=cv.id, name=cv.name),
        job=DocumentReference(id=job.id, name=job.name),
        requirement_count=len(requirements),
        embedding_model=model_name,
        requirements=requirements,
    )


def _closest_lines(requirement: Vector | None, cv_lines: list[tuple[Line, Vector]]) -> list[str]:
    if requirement is None:
        return []
    # Lines that are equally close stay in the order of the CV.
    closest = sorted(cv_lines, key=lambda line: closeness(requirement, line[1]), reverse=True)
    return [line.id for line, _ in closest[:RELATED_LINES]]
