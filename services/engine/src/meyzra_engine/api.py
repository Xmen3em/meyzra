"""The engine's local HTTP API, the only way into the engine."""

import secrets

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from meyzra_engine import __version__
from meyzra_engine.documents import (
    Document,
    DocumentError,
    DocumentSummary,
    Kind,
    NoTextError,
    new_document,
)
from meyzra_engine.files import LARGEST_FILE, read_cv_file
from meyzra_engine.store import Store

NO_SUCH_DOCUMENT = "This document no longer exists."


class RequireToken:
    """Refuses every request without the token, before any routing.

    This wraps the whole API instead of single routes, so that a new route, an unknown path or a
    CORS preflight can't be reached without the token.
    """

    def __init__(self, app: ASGIApp, token: str) -> None:
        self._app = app
        self._expected = f"Bearer {token}".encode()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan" or self._is_authorized(scope):
            await self._app(scope, receive, send)
            return
        if scope["type"] == "http":
            refusal = JSONResponse(
                {"detail": "Missing or wrong access token."},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await refusal(scope, receive, send)
        else:
            await send({"type": "websocket.close", "code": 1008})

    def _is_authorized(self, scope: Scope) -> bool:
        given = Headers(scope=scope).get("authorization", "")
        return secrets.compare_digest(given.encode("latin-1"), self._expected)


class PastedText(BaseModel):
    kind: Kind
    text: str
    name: str = ""


def create_api(token: str, store: Store) -> ASGIApp:
    api = FastAPI(title="Meyzra engine", version=__version__)

    @api.exception_handler(DocumentError)
    def refuse_document(_: Request, error: DocumentError) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=422)

    @api.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @api.post("/documents", status_code=201)
    def add_pasted_text(pasted: PastedText) -> Document:
        document = new_document(pasted.kind, pasted.name, pasted.text)
        store.add(document)
        return document

    @api.post("/documents/cv-file", status_code=201)
    async def add_cv_file(request: Request, name: str = "") -> Document:
        """Takes the file itself as the request body. A job description is only ever pasted."""
        content = bytearray()
        async for chunk in request.stream():
            # Reads on past the limit, without keeping it, so that the sender gets the refusal.
            if len(content) <= LARGEST_FILE:
                content += chunk
        return await run_in_threadpool(import_cv_file, bytes(content), name)

    def import_cv_file(content: bytes, name: str) -> Document:
        try:
            document = new_document("cv", name, read_cv_file(content))
        except NoTextError:
            raise DocumentError(
                "This file has no readable text. It may be a scan or a picture. "
                "Paste your CV text instead."
            ) from None
        store.add(document)
        return document

    @api.get("/documents")
    def list_documents() -> list[DocumentSummary]:
        return store.summaries()

    @api.get("/documents/{document_id}")
    def read_document(document_id: str) -> Document:
        document = store.get(document_id)
        if document is None:
            raise HTTPException(404, NO_SUCH_DOCUMENT)
        return document

    @api.delete("/documents/{document_id}", status_code=204)
    def delete_document(document_id: str) -> None:
        if not store.delete(document_id):
            raise HTTPException(404, NO_SUCH_DOCUMENT)

    return RequireToken(api, token)
