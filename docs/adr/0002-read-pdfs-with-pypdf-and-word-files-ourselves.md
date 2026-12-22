# Read PDFs with pypdf, and Word files with our own reader

Status: accepted, 2026-12-23

The engine turns a CV file into lines of text. No GPL or AGPL library may ship in the app, which rules out PyMuPDF. **We use pypdf for PDFs, and about 60 lines of our own code for Word files.**

## PDF

Three libraries with suitable licenses read the same two synthetic CVs, one with a table and one with two columns. pypdf also read one saved by Word.

| | pypdf 7.4.2 | pypdfium2 5.16.0 | pdfminer.six 20260107 |
| --- | --- | --- | --- |
| License | BSD-3-Clause | Apache-2.0 or BSD-3-Clause, plus about 30 bundled components | MIT |
| Also adds | nothing | PDFium, an 8 MB program library | cryptography, cffi, charset-normalizer |
| Lines and their order | correct | correct | split one table row and spaced out a heading |

pypdfium2 also separates joined letters such as "ffi". The engine now does that itself, for every format. pypdf adds no compiled files, so there is nothing more to sign, or for Smart App Control to block. pypdfium2 is the one to try if real CVs show that pypdf reads some layouts badly.

## Word

A .docx file is a zip of XML, and Python reads both. python-docx is MIT, but it needs lxml, a compiled library, and its paragraph list leaves out tables and text boxes, which are common in CVs. We would have to walk the XML ourselves anyway.

## Consequences

- PDFs encrypted with AES can't be read, even those that open without a password, because pypdf needs `cryptography` for that. The app asks for a copy without a password, or for pasted text.
- Old .doc files aren't supported. The app asks for a .docx file or pasted text.
- A PDF line ends where the page did, so one sentence can span several lines. A Word paragraph is one line, however long.
- Text that the author hid with formatting, such as white text, is read and shown as an ordinary line.
