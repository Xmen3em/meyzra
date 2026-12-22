"""The engine's local HTTP API, the only way into the engine."""

import secrets

from fastapi import FastAPI
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from meyzra_engine import __version__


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


def create_api(token: str) -> ASGIApp:
    api = FastAPI(title="Meyzra engine", version=__version__)

    @api.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    return RequireToken(api, token)
