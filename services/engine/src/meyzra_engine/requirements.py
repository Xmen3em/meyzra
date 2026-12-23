"""Splits a job description into requirements, by bullets and sentences, without a language model.

It only looks at punctuation and a few common headings. When in doubt it keeps a line, because an
extra requirement is easy to skip, while a missing one goes unnoticed.
"""

import re
from collections.abc import Iterable
from typing import NamedTuple

from meyzra_engine.documents import Line

BULLET_SIGNS = "•‣◦▪▫●○■□◆◇❖►▶➢➤✓✔✅∙⁃"
# A dash or a star only counts at the start of a line, and a number only with a dot or bracket.
_LINE_START = re.compile(rf"^(?:[{BULLET_SIGNS}·*–—-]\s*(?=\S)|\(?\d{{1,2}}[.)]\s+)")
# Shorter lines weren't broken for lack of space, so the next line isn't their other half.
SHORTEST_WRAPPED_LINE = 40
_NEXT_BULLET = re.compile(rf"\s*[{BULLET_SIGNS}]\s*")

# The look behind keeps a long row of marks from being searched again from each of its marks.
_SENTENCE_END = re.compile(r"(?<![.!?…])[.!?…]+[\"'”’)\]]*\s+")
_ABBREVIATION = re.compile(
    r"(?:\b(?:e\.g|i\.e|incl|approx|min|max|vs|dr|mr|mrs|ms|prof|sr|jr|st|no|dept|ltd|inc"
    r"|resp|excl|ca)|(?:^|[\s.(])[^\W\d_])\.$",
    re.IGNORECASE,
)
LONGEST_ABBREVIATION = 10

_HEADINGS = re.compile(
    r"""(?:about\s+(?:us|you|the\s+(?:role|job|team|company|position)))
      | (?:(?:job|role)\s+)?(?:description|summary|overview|purpose)
      | (?:(?:key|main|your|job|essential|desired|preferred|minimum|basic|additional|the)\s+)*
        (?:requirements|qualifications|responsibilities|duties|tasks|skills|criteria|profile
          |experience|role|competenc(?:ies|es)|\s+(?:and|&)\s+(?=\w)){1,3}
      | (?:essential|desirable|must[\s-]haves?|nice[\s-]to[\s-]haves?|bonus(?:\s+points)?)
      | (?:our\s+|the\s+)?(?:benefits|perks|offer)
      | (?:what|who)\s+(?:you(?:['’]ll|\s+will)?|we(?:['’]re)?)
        (?:\s+(?:do|bring|need|have|are|offer|get|looking\s+for|be\s+doing)){1,2}
      | how\s+to\s+apply""",
    re.IGNORECASE | re.VERBOSE,
)


class RequirementText(NamedTuple):
    line_id: str  # The line it starts on.
    text: str


def split_into_requirements(lines: Iterable[Line]) -> list[RequirementText]:
    return [
        RequirementText(block.line_id, text)
        for block in _join_wrapped_lines(lines)
        for item in _NEXT_BULLET.split(block.text)
        for text in _sentences(item)
        if _says_something(text)
    ]


def _join_wrapped_lines(lines: Iterable[Line]) -> list[RequirementText]:
    """Text copied from a PDF or an email breaks in the middle of its sentences."""
    blocks: list[RequirementText] = []
    line_before = ""
    for line in lines:
        text = _LINE_START.sub("", line.text)
        is_new_item = text != line.text
        if (
            not is_new_item
            and text[0].islower()
            and len(line_before) >= SHORTEST_WRAPPED_LINE
            and line_before[-1] not in ".!?:;"
        ):
            line_id, start = blocks.pop()
            blocks.append(RequirementText(line_id, f"{start} {text}"))
        else:
            blocks.append(RequirementText(line.id, text))
        line_before = line.text
    return blocks


def _sentences(text: str) -> list[str]:
    sentences = []
    start = 0
    for end in _SENTENCE_END.finditer(text):
        last_word = text[max(0, end.end() - LONGEST_ABBREVIATION) : end.end()].rstrip()
        # A small letter after the dot means that the sentence goes on.
        if text[end.end() : end.end() + 1].islower() or _ABBREVIATION.search(last_word):
            continue
        sentences.append(text[start : end.end()].strip())
        start = end.end()
    return [*sentences, text[start:].strip()]


def _says_something(text: str) -> bool:
    is_heading = text.endswith(":") or _HEADINGS.fullmatch(text.rstrip(" .!?"))
    return not is_heading and any(character.isalpha() for character in text)
