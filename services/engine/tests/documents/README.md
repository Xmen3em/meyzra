# Test documents

Every document here is synthetic. Robin Sample, Example Freight Ltd and the University of Exampleton don't exist. The email address and phone number come from ranges reserved for examples. No real CV or job post was used as a source.

All of them were made for this project on 2026-12-22 and 2026-12-23 and are covered by its license.

| File | Origin |
| --- | --- |
| `cv-from-browser.pdf` | A handwritten HTML page, printed to PDF by Microsoft Edge 159. Its font joins letters such as "ffi" into one character. |
| `cv-image-only.pdf` | A screenshot of that page, printed to PDF by Edge. It stands in for a scanned CV. |
| `cv-with-password.pdf` | `cv-from-browser.pdf`, encrypted with AES-256 by pypdf. The password is `synthetic`. |
| `cv-from-word.docx` | Typed into Microsoft Word 2019 by a script, with a header, line break, bullets, table, text box and link. |

The tests write their other documents themselves. Before you add a file, check that its metadata doesn't name a person or a folder on your computer.
