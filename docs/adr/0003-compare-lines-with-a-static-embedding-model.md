# Compare lines with a static embedding model that the engine reads itself

Status: accepted, 2026-12-24

To find the CV lines closest to a requirement, the engine needs an embedding model: something that turns a line into numbers, so that lines about similar things end up close together. **We use blink-8M, and about 90 lines of our own code to run it.** No library is added.

blink-8M (MIT) is a static model. It is a table with one row of numbers for each of 30,000 word pieces, and a line's vector is the average of its pieces' rows. There is no neural network to run.

## Libraries

| | ONNX Runtime 1.32 | tokenizers 1.0 | model2vec 0.13 | Our own code |
| --- | --- | --- | --- | --- |
| Used for | running a transformer | splitting text for it | running a static model | running a static model |
| License | MIT | Apache-2.0 | MIT | ours |
| Compiled files | its own, numpy, protobuf | its own, hf-xet | numpy, tokenizers and others | none |
| Problem | see below | installs an HTTP client | installs an HTTP client | we maintain it |

ONNX Runtime was the plan, but:

- Its official builds [send telemetry to Microsoft unless it is turned off](https://github.com/microsoft/onnxruntime/blob/main/docs/Privacy.md), on Windows, macOS and Linux. Meyzra promises none.
- It has had no builds for Intel Macs since version 1.24, and we ship an Intel Mac installer.
- numpy, which it needs, contains a part of GCC under the GPL with an exception. The exception allows it, but we'd rather not need it.

## Models

Both sets of test cases were written for this decision, before any model was run on them: 6 synthetic CVs, 6 job descriptions and 96 requirements, each with the CV lines that a person would pick. The table counts how often one of those lines was among the five closest.

| | Download | First 48 | Second 48 | Published retrieval score (MTEB) |
| --- | --- | --- | --- | --- |
| **blink-8M** | 31 MB | 40 | 46 | 38.9 |
| potion-base-8M | 31 MB | 43 | 44 | 31.2 |
| potion-retrieval-32M | 130 MB | 43 | 42 | 34.6 |
| potion-base-32M | 130 MB | 41 | 46 | 31.9 |
| bge-small-en-v1.5, a transformer | 134 MB | 43 | 44 | not compared |

**These cases are too few to separate the models.** They only show that the large ones weren't clearly better here. We chose blink-8M for its size, license and published score, and because its authors say it replaces potion-base-8M. The spec expected about 130 MB.

## Checks

- Our vectors matched model2vec's on 155 of 156 lines: every CV line and requirement of the first set, and others with accents, symbols, emoji and other alphabets. The one that differed contains the model's own markers, such as `[UNK]`.
- We also tried 84,067 characters one by one, and 620 gave another result. They are marks and signs from recent versions of Unicode, almost all in rare scripts, which the two programs class differently. The set can change with the Python version.
- 40 requirements and 60 CV lines take 0.1 s, and 400 requirements and 4,500 CV lines take 6 s. The engine used 91 to 124 MB of memory. This was on Linux with Python 3.14, on the development laptop.

## Consequences

- An analysis is fast enough to be a single request, without progress or a way to cancel. To keep it so, the engine refuses more than 2 million comparisons of a requirement with a CV line, far beyond any real pair of documents. That changes once a language model takes part.
- The engine downloads two files from a fixed commit on Hugging Face, only after the person agrees. It checks both against checksums in the code, after the download and again when it first uses them. Its request says `meyzra-engine` and nothing about the person or their documents. Hugging Face still sees their IP address.
- A static model ignores the order of words, so "no experience with SQL" is close to "experience with SQL". That is one more reason to call these lines related, and never evidence.
- The model only knows English well.
- Every analysis stores the name of its model. A new model needs new checksums in `weights.py`, and is worth comparing on more cases first.
