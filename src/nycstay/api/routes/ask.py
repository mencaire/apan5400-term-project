"""FR7: LLM agent chat. The agent's tools are the Repository methods, so it can only
read what the page can read (read-only database user, QUERY_TIMEOUT_MS on every call).
The agent itself is in api/agent.py.

503 when no Gemini key is configured (GEMINI_API_KEY in .env), 502 when Gemini fails.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from nycstay.api.agent import AgentError
from nycstay.api.agent import ask as run_agent
from nycstay.api.deps import Repo
from nycstay.api.schemas import AskRequest, AskResponse

router = APIRouter(tags=["agent"])


@router.post("/ask", response_model=AskResponse, response_model_exclude_unset=True)
def ask(body: AskRequest, repo: Repo, request: Request):
    """FR7. Answer a question with the agent; return the answer and the tool calls made."""
    llm = request.app.state.llm
    if llm is None:
        raise HTTPException(503, "The agent is not configured: set GEMINI_API_KEY in .env")
    try:
        result = run_agent(repo, llm, body.question.strip())
    except AgentError as exc:
        raise HTTPException(502, str(exc)) from exc
    return AskResponse(answer=result.answer, tool_calls=result.tool_calls)
