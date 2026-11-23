"""FR7: LLM agent chat. The agent's tools are the Repository methods, so it can only
read what the page can read (read-only database user, QUERY_TIMEOUT_MS on every call).

Skeleton: answers 501 until package G implements it (agent module + this route).
"""

from __future__ import annotations

from fastapi import APIRouter

from nycstay.api.deps import Repo
from nycstay.api.routes import not_implemented
from nycstay.api.schemas import AskRequest, AskResponse

router = APIRouter(tags=["agent"])


# TODO(Minqi Peng, package G): implement ask; see the docstring.
@router.post("/ask", response_model=AskResponse, response_model_exclude_unset=True)
def ask(body: AskRequest, repo: Repo):
    """FR7. Answer a question with the agent; return the answer and the tool calls made."""
    raise not_implemented()
