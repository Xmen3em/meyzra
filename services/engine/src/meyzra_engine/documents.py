"""A CV or a job description, as the ordered lines that the rest of the engine cites."""

import unicodedata
from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4

from pydantic import AwareDatetime, BaseModel

from meyzra_engine.instructions import instruction_like_lines

LONGEST_NAME = 80
# Over 100 pages. This keeps one document from filling the screen or the memory.
LONGEST_TEXT = 300_000

# PDF fonts often join letters such as "ffi" into one character, which would hide "efficient" from
# anyone looking for the word.
_JOINED_LETTERS = {code: unicodedata.normalize("NFKC", chr(code)) for code in range(0xFB00, 0xFB07)}

# Characters that show nothing, although Unicode classes them as marks, letters or symbols.
_BLANK_CHARACTERS = frozenset(
    chr(code)
    for codes in (
        [0x034F, 0x115F, 0x1160, 0x17B4, 0x17B5, 0x2800, 0x3164, 0xFFA0],
        range(0x180B, 0x1810),
        range(0xFE00, 0xFE10),  # variation selectors
        range(0xE0100, 0xE01F0),
    )
    for code in codes
)

Kind = Literal["cv", "job"]


class DocumentError(Exception):
    """A reason not to add a document, worded for the person adding it."""


class NoTextError(DocumentError):
    pass


class Line(BaseModel):
    # Unique within its document. A document never changes after import, so neither does the ID.
    id: str
    text: str
    instruction_like: bool


class DocumentSummary(BaseModel):
    id: str
    kind: Kind
    name: str
    added_at: AwareDatetime
    line_count: int


class Document(DocumentSummary):
    hidden_characters_removed: int
    lines: list[Line]


def new_document(kind: Kind, name: str, text: str) -> Document:
    """Turns text into a document. The name falls back to the first line."""
    if len(text) > LONGEST_TEXT:
        raise DocumentError(f"This text is too long. The limit is {LONGEST_TEXT:,} characters.")
    lines, hidden_characters = _clean(text)
    if not any(character.isalpha() for line in lines for character in line):
        raise NoTextError("There is no text to read here.")
    given_name = " ".join(_clean(name)[0])
    flagged = instruction_like_lines(lines)
    return Document(
        id=uuid4().hex,
        kind=kind,
        name=(given_name or lines[0])[:LONGEST_NAME],
        added_at=datetime.now(UTC),
        line_count=len(lines),
        hidden_characters_removed=hidden_characters,
        lines=[
            Line(id=f"L{index + 1}", text=line, instruction_like=index in flagged)
            for index, line in enumerate(lines)
        ],
    )


def _clean(text: str) -> tuple[list[str], int]:
    """The lines with something visible in them, and how many hidden characters were removed."""
    lines = []
    hidden_characters = 0
    for line in text.translate(_JOINED_LETTERS).splitlines():
        visible = [character for character in line if not _is_hidden(character)]
        hidden_characters += len(line) - len(visible)
        # Private-use characters are icons and bullets from fonts that the app doesn't have.
        words = "".join(c for c in visible if unicodedata.category(c) != "Co").split()
        if words:
            lines.append(" ".join(words))
    return lines, hidden_characters


def _is_hidden(character: str) -> bool:
    if character.isspace():
        return False
    return unicodedata.category(character) in {"Cc", "Cf", "Cs"} or character in _BLANK_CHARACTERS
