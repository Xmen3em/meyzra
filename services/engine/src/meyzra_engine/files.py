"""Reads the text of a CV file. The file's content decides how it is read, not its name.

Files come from anywhere, so a damaged or hostile one must end in a refusal, never in a crash.
"""

import io
import zipfile
from collections.abc import Iterator
from xml.etree import ElementTree

from meyzra_engine.documents import LONGEST_TEXT, DocumentError

LARGEST_FILE = 10 * 1024 * 1024
# A small Word file can unpack to gigabytes.
LARGEST_WORD_PART = 20 * 1024 * 1024

PDF_START = b"%PDF-"
OLD_WORD_START = bytes.fromhex("d0cf11e0a1b11ae1")

WORD_NAMESPACE = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
COMPATIBILITY_NAMESPACE = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"


def _word_tags(*names: str) -> frozenset[str]:
    return frozenset(WORD_NAMESPACE + name for name in names)


PARAGRAPH, TABLE_ROW, TEXT, TEXT_BOX, NON_BREAKING_HYPHEN = (
    WORD_NAMESPACE + name for name in ("p", "tr", "t", "txbxContent", "noBreakHyphen")
)
TABS = _word_tags("tab", "ptab")
LINE_BREAKS = _word_tags("br", "cr")
# Formatting, text that tracked changes removed, and the copy of each text box for old versions.
NOT_TEXT = _word_tags("pPr", "rPr", "del", "moveFrom") | {COMPATIBILITY_NAMESPACE + "Fallback"}


def read_cv_file(content: bytes) -> str:
    if len(content) > LARGEST_FILE:
        raise DocumentError("This file is larger than 10 MB. Paste your CV text instead.")
    if PDF_START in content[:1024]:
        read = _read_pdf
    elif content.startswith(OLD_WORD_START):
        raise DocumentError(
            "This Word file is in an old format or has a password. "
            "Save it as a .docx file without a password, or paste your CV text instead."
        )
    elif _is_word_file(content):
        read = _read_word
    else:
        raise DocumentError("This isn't a PDF or Word file. Paste your CV text instead.")

    try:
        return read(content)
    except DocumentError:
        raise
    except Exception as error:  # Damaged files make the PDF and XML readers fail in many ways.
        raise DocumentError(
            "This file couldn't be read. It may be damaged. Paste your CV text instead."
        ) from error


def _read_pdf(content: bytes) -> str:
    # Imported here because most launches of the engine never read a PDF.
    from pypdf import PdfReader
    from pypdf.errors import DependencyError, FileNotDecryptedError

    try:
        pages = []
        length = 0
        for page in PdfReader(io.BytesIO(content)).pages:
            pages.append(page.extract_text())
            length += len(pages[-1])
            if length > LONGEST_TEXT:
                break  # The document is refused for its length, so the other pages don't matter.
        return "\n".join(pages)
    except (DependencyError, FileNotDecryptedError):
        # DependencyError: pypdf needs another library for modern encryption.
        raise DocumentError(
            "This PDF is protected with a password. "
            "Save a copy without one, or paste your CV text instead."
        ) from None


def _is_word_file(content: bytes) -> bool:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            return "word/document.xml" in archive.namelist()
    except zipfile.BadZipFile:
        return False


def _read_word(content: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        names = sorted(archive.namelist())
        headers = [name for name in names if name.startswith("word/header")]
        footers = [name for name in names if name.startswith("word/footer")]
        lines = [
            *_read_repeated_parts(archive, headers),
            *_lines(_parse_part(archive, "word/document.xml")),
            *_read_repeated_parts(archive, footers),
        ]
    return "\n".join(lines)


def _read_repeated_parts(archive: zipfile.ZipFile, names: list[str]) -> list[str]:
    """Headers or footers. First, odd and even pages have their own, often with the same text."""
    lines = [line for name in names for line in _lines(_parse_part(archive, name))]
    return list(dict.fromkeys(lines))


def _parse_part(archive: zipfile.ZipFile, name: str) -> ElementTree.Element:
    with archive.open(name) as part:
        xml = part.read(LARGEST_WORD_PART + 1)
    if len(xml) > LARGEST_WORD_PART:
        raise DocumentError("This Word file is too long. Paste your CV text instead.")
    return ElementTree.fromstring(xml)


def _lines(container: ElementTree.Element) -> Iterator[str]:
    """The lines of a body, table cell or text box, in the order Word stores them."""
    for element in container:
        if element.tag in NOT_TEXT:
            continue
        if element.tag == PARAGRAPH:
            text: list[str] = []
            text_boxes: list[ElementTree.Element] = []
            _read_paragraph(element, text, text_boxes)
            yield from filter(str.strip, "".join(text).split("\n"))
            for text_box in text_boxes:
                yield from _lines(text_box)
        elif element.tag == TABLE_ROW:
            cells = [cell for cell in map(list, map(_lines, element)) if cell]
            if all(len(cell) == 1 for cell in cells):
                # A row of short cells reads as one line: "Languages Python, SQL".
                yield " ".join(line for cell in cells for line in cell)
            else:
                yield from (line for cell in cells for line in cell)
        else:
            yield from _lines(element)


def _read_paragraph(
    element: ElementTree.Element, text: list[str], text_boxes: list[ElementTree.Element]
) -> None:
    for child in element:
        if child.tag == TEXT:
            text.append(child.text or "")
        elif child.tag in TABS:
            text.append("\t")
        elif child.tag in LINE_BREAKS:
            text.append("\n")
        elif child.tag == NON_BREAKING_HYPHEN:
            text.append("-")
        elif child.tag == TEXT_BOX:
            text_boxes.append(child)
        elif child.tag not in NOT_TEXT:
            _read_paragraph(child, text, text_boxes)
