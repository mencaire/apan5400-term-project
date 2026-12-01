"""FastAPI app factory: the REST routes plus the built web page.

Architecture: browser (web/, React) -> /api/* routes -> Repository (MongoDB) and pipeline
status (PostgreSQL). The routes in `routes/` and the models in `schemas.py` are the API
contract; interactive docs are at /api/docs. FR numbers match the proposal's functional
requirements.

POST /api/ask (FR7) runs the LLM agent in api/agent.py; it needs a Gemini client (llm).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from nycstay.api.agent import LLMClient
from nycstay.api.repository import Repository
from nycstay.api.routes import ask, health, listings, neighbourhoods, pipeline
from nycstay.config import WEB_DIST_DIR

StatusFn = Callable[[], list[dict[str, Any]]]

PAGE_NOT_BUILT = """<!doctype html><meta charset="utf-8"><title>NYC Stay Lens</title>
<h1>NYC Stay Lens</h1>
<p>The web page is not built yet. Run <code>make web-build</code> (or
<code>make web-dev</code> for live reload on http://localhost:5173).
The API docs are at <a href="/api/docs">/api/docs</a>.</p>"""


def create_app(
    repo: Repository, status: StatusFn | None = None, llm: LLMClient | None = None
) -> FastAPI:
    """Build the app around a repository (MongoDB in production, a fake in tests).

    status returns the latest pipeline runs from PostgreSQL; None means PostgreSQL is not
    configured, and /api/pipeline/status answers 503. llm is the Gemini client for the
    agent (agent.gemini_client()); None means no key is set, and /api/ask answers 503.
    """
    app = FastAPI(
        title="NYC Stay Lens API",
        description="Neighborhood insights for 30+ night renters in New York City.",
        version="0.2.0",
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.repo = repo
    app.state.status = status
    app.state.llm = llm

    # One error shape for every failure: {"error": "..."}; bad query values are 400.
    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        return JSONResponse({"error": exc.detail}, status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        problems = "; ".join(
            f"{'.'.join(str(p) for p in err['loc'][1:])}: {err['msg']}" for err in exc.errors()
        )
        return JSONResponse({"error": problems}, status_code=400)

    for module in (neighbourhoods, listings, pipeline, ask, health):
        app.include_router(module.router, prefix="/api")

    # The web page. Mounted last so /api/* always wins.
    if (WEB_DIST_DIR / "index.html").exists():
        app.mount("/", StaticFiles(directory=WEB_DIST_DIR, html=True), name="web")
    else:

        @app.get("/", include_in_schema=False)
        def page_not_built() -> HTMLResponse:
            return HTMLResponse(PAGE_NOT_BUILT)

    return app
