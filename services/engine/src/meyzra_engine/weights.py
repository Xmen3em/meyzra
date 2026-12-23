"""Downloads the embedding model's files, once and only when the person has agreed to it.

This is the engine's only request to another computer. It sends nothing from any document.
"""

import contextlib
import hashlib
import http.client
import os
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel

from meyzra_engine.embedding import EmbeddingModel

MODEL_NAME = "blink-8M"
MODEL_LICENSE = "MIT"
# A fixed commit, so that a new version of the model can't change what is downloaded.
REVISION = "ba7762055430a762ddaa820f27ce1595a8832783"
SOURCE = f"https://huggingface.co/minishlab/blink-8M/resolve/{REVISION}"

CHUNK = 64 * 1024
TIMEOUT_SECONDS = 30
UNFINISHED = (
    "The download didn't finish. Check your internet connection and your free disk space, "
    "then try again."
)


@dataclass(frozen=True)
class ModelFile:
    name: str
    size: int
    sha256: str

    def matches(self, content: bytes) -> bool:
        return hashlib.sha256(content).hexdigest() == self.sha256


WEIGHTS = ModelFile(
    "model.safetensors",
    30_720_088,
    "9fb42e7cbc2991e70d8b0e617d5cd51a6f8acbef733a1c7ef86b458917ea870c",
)
TOKENIZER = ModelFile(
    "tokenizer.json",
    718_504,
    "37cd76732f3877bd1863b9dbc209984ebd70f8361e4e322f8d06426848e0ced1",
)
FILES = (WEIGHTS, TOKENIZER)


class ModelMissingError(Exception):
    """The files aren't on this device, or aren't the right ones."""


class DownloadError(Exception):
    """Why a download failed, worded for the person waiting for it."""


class EmbeddingModelStatus(BaseModel):
    name: str
    license: str
    host: str
    size_bytes: int
    state: Literal["missing", "downloading", "ready"]
    downloaded_bytes: int
    problem: str | None


class EmbeddingWeights:
    def __init__(self, folder: Path, source: str = SOURCE) -> None:
        self._folder = folder
        self._source = source.rstrip("/")
        self._lock = threading.Lock()
        self._is_downloading = False
        self._downloaded = 0
        self._problem: str | None = None
        self._model: EmbeddingModel | None = None

    def status(self) -> EmbeddingModelStatus:
        with self._lock:
            size = sum(file.size for file in FILES)
            is_ready = not self._is_downloading and all(map(self._is_present, FILES))
            state: Literal["missing", "downloading", "ready"] = "ready" if is_ready else "missing"
            return EmbeddingModelStatus(
                name=MODEL_NAME,
                license=MODEL_LICENSE,
                host=urlsplit(self._source).hostname or "",
                size_bytes=size,
                state="downloading" if self._is_downloading else state,
                downloaded_bytes=size if is_ready else self._downloaded,
                problem=self._problem,
            )

    def start_download(self) -> None:
        """Does nothing if the files are here or already on their way."""
        with self._lock:
            if self._is_downloading or all(map(self._is_present, FILES)):
                return
            self._is_downloading = True
            self._downloaded = 0
            self._problem = None
        threading.Thread(target=self._download, daemon=True).start()

    def model(self) -> EmbeddingModel:
        """Checks the files again before the first use, because a disk can damage them later."""
        with self._lock:
            if self._model is None:
                self._model = EmbeddingModel(self._read(WEIGHTS), self._read(TOKENIZER))
            return self._model

    def _is_present(self, file: ModelFile) -> bool:
        try:
            return (self._folder / file.name).stat().st_size == file.size
        except OSError:
            return False

    def _read(self, file: ModelFile) -> bytes:
        path = self._folder / file.name
        try:
            content = path.read_bytes()
        except OSError as error:
            raise ModelMissingError from error
        if not file.matches(content):
            path.unlink()
            raise ModelMissingError
        return content

    def _download(self) -> None:
        problem = None
        try:
            self._folder.mkdir(parents=True, exist_ok=True)
            for file in FILES:
                if self._is_present(file):
                    self._count(file.size)
                else:
                    self._fetch(file)
        except DownloadError as error:
            problem = str(error)
        except (OSError, http.client.HTTPException) as error:
            problem = f"{UNFINISHED} ({error})"
        finally:
            with self._lock:
                self._is_downloading = False
                self._downloaded = 0
                self._problem = problem

    def _fetch(self, file: ModelFile) -> None:
        """The file only gets its real name once its checksum is right."""
        # Imported here because it is slow, and most launches never download anything.
        from urllib.request import Request, urlopen

        request = Request(f"{self._source}/{file.name}", headers={"User-Agent": "meyzra-engine"})
        unchecked = self._folder / f"{file.name}.part"
        checksum = hashlib.sha256()
        size = 0
        try:
            with (
                urlopen(request, timeout=TIMEOUT_SECONDS) as response,
                unchecked.open("wb") as target,
            ):
                # Stops soon after the expected size, so that a wrong file can't fill the disk.
                while size <= file.size and (chunk := response.read(CHUNK)):
                    target.write(chunk)
                    checksum.update(chunk)
                    size += len(chunk)
                    self._count(len(chunk))
            if size < file.size:
                raise DownloadError(UNFINISHED)
            if checksum.hexdigest() != file.sha256:
                raise DownloadError(
                    "The downloaded file isn't the expected one, so it was deleted. Try again."
                )
            os.replace(unchecked, self._folder / file.name)
        finally:
            with contextlib.suppress(OSError):
                unchecked.unlink()

    def _count(self, size: int) -> None:
        with self._lock:
            self._downloaded += size
