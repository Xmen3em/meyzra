"""Turns a line of text into a vector, so that lines about similar things end up close together.

The model is a table with one row of numbers per word piece. A line's vector is the average of the
rows of its pieces. docs/adr/0003 explains why this needs no library.
"""

import json
import math
import string
import unicodedata
from array import array
from collections.abc import Iterator
from itertools import islice

LONGEST_WORD = 100
# The model's own limit. The rest of a longer text is left out.
MOST_PIECES = 8192
PUNCTUATION = frozenset(string.punctuation)
# Chinese characters, which are words of their own.
IDEOGRAPHS = (
    range(0x3400, 0x4DC0),
    range(0x4E00, 0xA000),
    range(0xF900, 0xFB00),
    range(0x20000, 0x2A6E0),
    range(0x2A700, 0x2CEB0),
    range(0x2F800, 0x2FA20),
)

Vector = list[float]


class EmbeddingModel:
    def __init__(self, weights: bytes, tokenizer: bytes) -> None:
        """Takes the contents of model.safetensors and tokenizer.json."""
        self._pieces: dict[str, int] = json.loads(tokenizer)["model"]["vocab"]
        # A safetensors file is the length of its header, the header as JSON, then the numbers.
        header_end = 8 + int.from_bytes(weights[:8], "little")
        table = json.loads(weights[8:header_end])["embeddings"]
        start, end = table["data_offsets"]
        self._width: int = table["shape"][1]
        self._rows = array("f", weights[header_end + start : header_end + end])

    def embed(self, text: str) -> Vector | None:
        """A vector of length 1, or None if the model knows nothing in the text."""
        pieces = (piece for word in _words(text) for piece in self._split(word))
        rows = [self._row(piece) for piece in islice(pieces, MOST_PIECES)]
        if not rows:
            return None
        total = [math.fsum(column) for column in zip(*rows, strict=True)]
        length = math.hypot(*total)
        return [value / length for value in total] if length else None

    def _row(self, piece: int) -> array[float]:
        return self._rows[piece * self._width : (piece + 1) * self._width]

    def _split(self, word: str) -> list[int]:
        """The longest known pieces, from left to right. Every piece but the first has a ## mark."""
        if len(word) > LONGEST_WORD:
            return []
        pieces = []
        start = 0
        while start < len(word):
            mark = "##" if start else ""
            for end in range(len(word), start, -1):
                piece = self._pieces.get(mark + word[start:end])
                if piece is not None:
                    break
            else:
                return []
            pieces.append(piece)
            start = end
        return pieces


def closeness(one: Vector, other: Vector) -> float:
    """Only good for putting lines in order. It doesn't say how well a line fits."""
    return math.sumprod(one, other)


def _words(text: str) -> Iterator[str]:
    """Lower-case words without accents. Each punctuation mark is a word of its own."""
    spaced = []
    for character in unicodedata.normalize("NFD", text).lower():
        category = unicodedata.category(character)
        if character.isspace():
            spaced.append(" ")
        elif category == "Mn" or category.startswith("C"):
            continue
        elif (
            character in PUNCTUATION
            or category.startswith("P")
            or any(ord(character) in block for block in IDEOGRAPHS)
        ):
            spaced.append(f" {character} ")
        else:
            spaced.append(character)
    yield from "".join(spaced).split()
