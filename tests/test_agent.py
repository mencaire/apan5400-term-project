"""FR7 agent tests. Most run with a scripted fake Gemini (no network, no database): the
fake plays the model's turns, so the tests check the tool loop, argument checks, row caps
and the route. The known-answer tests at the bottom call the real Gemini API against an
in-memory repository; they run only with GEMINI_API_KEY set and NYCSTAY_LLM_TESTS=1:

    NYCSTAY_LLM_TESTS=1 .venv/bin/python -m pytest tests/test_agent.py -m llm -q
"""

from __future__ import annotations

import os
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from google.genai import errors as genai_errors
from google.genai import types

from nycstay.api import create_app
from nycstay.api.agent import (
    NO_ANSWER,
    REWRITE_IN_ENGLISH,
    Agent,
    AgentError,
    AgentTools,
    gemini_client,
    is_english,
    tidy_answer,
)
from nycstay.api.repository import Weights
from nycstay.config import AGENT_MAX_ROWS, AGENT_MAX_STEPS

MONTHS = [datetime(2026, m, 1) for m in (6, 7, 8)]


class FakeRepo:
    """Three neighbourhoods and a few listings with known answers."""

    def __init__(self):
        self.calls = []
        self.nbhds = {
            "astoria": {
                "_id": "astoria", "name": "Astoria", "borough": "Queens",
                "complaints_per_km2": 9000.0, "registered_share": 0.12, "n_listings": 400,
                "geometry": {"type": "Polygon", "coordinates": []},
                "complaints_monthly": [
                    {"month": m, "noise": n, "sanitation": 10, "heat_hot_water": 5,
                     "rodents_pests": 1, "other": 20}
                    for m, n in zip(MONTHS, (100, 120, 140), strict=True)
                ],
            },
            "bedford-stuyvesant": {
                "_id": "bedford-stuyvesant", "name": "Bedford-Stuyvesant",
                "borough": "Brooklyn", "complaints_per_km2": 20000.0,
                "registered_share": 0.05, "n_listings": 2000, "complaints_monthly": [],
            },
            "oakwood": {
                "_id": "oakwood", "name": "Oakwood", "borough": "Staten Island",
                "complaints_per_km2": 1500.0, "registered_share": None, "n_listings": 12,
                "complaints_monthly": [],
            },
        }  # fmt: skip
        names = {1: "Room 1", 2: "Room 2", 3: "全新套房"}  # 3: "brand-new suite"
        self.listings = {
            str(i): {
                "_id": str(i), "name": names[i], "neighbourhood": "Oakwood",
                "room_type": "Private room", "price": 40.0 + i, "minimum_nights": 30,
                "host_key": "secret-hash", "amenities": [f"a{j}" for j in range(40)],
                "recent_reviews": [{"date": MONTHS[0], "comments": "x" * 1000}] * 5,
            }
            for i in range(1, 4)
        }  # fmt: skip

    def rank_neighbourhoods(self, room_type, max_price, weights, limit):
        self.calls.append(("rank", room_type, max_price, weights, limit))
        rows = [
            {"_id": "oakwood", "name": "Oakwood", "borough": "Staten Island",
             "match_score": 91.0, "median_price": 47.0, "scores": {"livability": 99}},
            {"_id": "astoria", "name": "Astoria", "borough": "Queens",
             "match_score": 74.5, "median_price": 95.0, "scores": {"livability": 70}},
        ]  # fmt: skip
        return [r for r in rows if r["median_price"] <= max_price][:limit]

    def neighbourhood(self, neighbourhood_id):
        self.calls.append(("neighbourhood", neighbourhood_id))
        return self.nbhds.get(neighbourhood_id)

    def search_listings(self, neighbourhood, room_type, max_price, max_min_nights, limit):
        self.calls.append(("search", neighbourhood, room_type, max_price, max_min_nights, limit))
        rows = [
            {k: v for k, v in doc.items() if k not in ("amenities", "recent_reviews")}
            for doc in self.listings.values()
        ]
        return [r for r in rows if max_price is None or r["price"] <= max_price][:limit]

    def listing(self, listing_id):
        return self.listings.get(listing_id)

    def compliance(self):
        return [
            {"name": d["name"], "borough": d["borough"], "n_listings": d["n_listings"],
             "registered_share": d["registered_share"]}
            for d in self.nbhds.values()
        ]  # fmt: skip


# --- A scripted stand-in for google-genai's Client ------------------------------------------
def call(name: str, **args) -> types.GenerateContentResponse:
    part = types.Part(function_call=types.FunctionCall(id=f"call-{name}", name=name, args=args))
    return _response(part)


def text(answer: str) -> types.GenerateContentResponse:
    return _response(types.Part.from_text(text=answer))


def _response(*parts: types.Part) -> types.GenerateContentResponse:
    content = types.Content(role="model", parts=list(parts))
    return types.GenerateContentResponse(candidates=[types.Candidate(content=content)])


class ScriptedLLM:
    """Returns the scripted responses in order and records what the agent sent."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.requests = []
        self.models = self

    def generate_content(self, *, model, contents, config):
        self.requests.append({"model": model, "contents": list(contents), "config": config})
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def tool_results(llm: ScriptedLLM, request: int = -1) -> list[dict]:
    """The function responses the agent sent in one request (the newest by default)."""
    last = llm.requests[request]["contents"][-1]
    return [p.function_response.response["result"] for p in last.parts]


@pytest.fixture
def repo():
    return FakeRepo()


# --- The tool loop --------------------------------------------------------------------------
def test_agent_calls_a_tool_then_answers(repo):
    llm = ScriptedLLM(
        call("rank_neighbourhoods", room_type="Private room", max_price=120, w_livability=5),
        text("Oakwood is the best match."),
    )
    result = Agent(repo, llm, model="test-model").ask("Quiet private rooms under $120?")

    assert result.answer == "Oakwood is the best match."
    assert result.tool_calls == [
        {
            "name": "rank_neighbourhoods",
            "args": {"room_type": "Private room", "max_price": 120, "w_livability": 5},
            "rows": 2,
        }
    ]
    assert repo.calls == [
        ("rank", "Private room", 120.0, Weights(livability=5), 5),
    ]
    # The rows went back to the model, paired with the call id.
    rows = tool_results(llm)[0]["rows"]
    assert [r["name"] for r in rows] == ["Oakwood", "Astoria"]
    assert llm.requests[-1]["contents"][-1].parts[0].function_response.id == (
        "call-rank_neighbourhoods"
    )
    assert llm.requests[0]["model"] == "test-model"


def test_bad_arguments_go_back_to_the_model(repo):
    llm = ScriptedLLM(
        call("rank_neighbourhoods", room_type="Castle"),
        call("no_such_tool"),
        text("Sorry."),
    )
    result = Agent(repo, llm).ask("Castles?")

    assert [c["error"] for c in result.tool_calls] == [
        "room_type must be one of ['Entire home/apt', 'Private room', 'Shared room', "
        "'Hotel room'], got 'Castle'",
        "unknown tool 'no_such_tool'; use one of ['rank_neighbourhoods', "
        "'neighbourhood_profile', 'search_listings', 'listing_detail', 'registration_share']",
    ]
    assert "error" in tool_results(llm, 1)[0]
    assert repo.calls == []  # nothing reached the database


def test_limits_and_weights_are_clamped(repo):
    llm = ScriptedLLM(
        call("rank_neighbourhoods", w_cost=99, w_reviews=-3, limit=500),
        text("ok"),
    )
    Agent(repo, llm).ask("Everything please")
    _, _, _, weights, limit = repo.calls[0]
    assert weights == Weights(cost=5, availability=2, reviews=0, livability=4)
    assert limit == AGENT_MAX_ROWS


def test_last_step_forbids_tools_so_the_loop_ends(repo):
    script = [call("rank_neighbourhoods")] * (AGENT_MAX_STEPS - 1) + [text("Final answer.")]
    llm = ScriptedLLM(*script)
    result = Agent(repo, llm).ask("Keep going")

    assert result.answer == "Final answer."
    assert len(result.tool_calls) == AGENT_MAX_STEPS - 1
    modes = [r["config"].tool_config.function_calling_config.mode for r in llm.requests]
    assert modes[-1] == "NONE" and set(modes[:-1]) == {"AUTO"}


def test_empty_answer_falls_back(repo):
    result = Agent(repo, ScriptedLLM(_response())).ask("Hello?")
    assert result.answer == NO_ANSWER


def test_gemini_errors_become_agent_errors(repo):
    error = genai_errors.ServerError(503, {"error": {"message": "overloaded"}})
    with pytest.raises(AgentError, match="503"):
        Agent(repo, ScriptedLLM(error)).ask("Anything")


# --- Answer format and language ------------------------------------------------------------
def test_tidy_answer_keeps_one_format():
    raw = """Here are the matches:

### Top Quiet Neighborhoods
*   **Oakwood** (Staten Island): *quiet*, **$47/night**
    * *Private Bathroom* – $44/night
1. Numbered item
---


Fields like max_min_nights stay as they are."""
    assert tidy_answer(raw) == (
        "Here are the matches:\n\n"
        "**Top Quiet Neighborhoods**\n"
        "- **Oakwood** (Staten Island): quiet, **$47/night**\n"
        "  - Private Bathroom – $44/night\n"
        "- Numbered item\n\n"
        "Fields like max_min_nights stay as they are."
    )


@pytest.mark.parametrize(
    ("text", "english"),
    [("Café on Saint-Marks, 1,587 complaints/km²", True), ("全新套房 – $43/night", False),
     ("Уютная комната", False), ("", True)],
)  # fmt: skip
def test_is_english(text, english):
    assert is_english(text) is english


def test_non_english_answer_is_rewritten(repo):
    llm = ScriptedLLM(
        call("search_listings", neighbourhood="Oakwood"),
        text('- "全新套房": $43/night'),
        text('- A "Brand-new suite" (listing 3): $43/night'),
    )
    result = Agent(repo, llm).ask("Rooms in Oakwood?")

    assert result.answer == '- A "Brand-new suite" (listing 3): $43/night'
    rewrite = llm.requests[-1]
    assert rewrite["contents"][-1].parts[0].text == REWRITE_IN_ENGLISH
    assert rewrite["config"].tool_config.function_calling_config.mode == "NONE"
    assert len(result.tool_calls) == 1  # the rewrite is not a lookup


def test_english_answer_is_not_rewritten(repo):
    llm = ScriptedLLM(text("### Answer\n* **Oakwood** is quiet."))
    assert Agent(repo, llm).ask("Quiet?").answer == "**Answer**\n- **Oakwood** is quiet."
    assert len(llm.requests) == 1


# --- Known answers from the tools (no model needed) ------------------------------------------
def test_profile_resolves_nicknames_and_totals_complaints(repo):
    tools = AgentTools(repo)
    result, record = tools.call("neighbourhood_profile", {"neighbourhood": "Bed Stuy"})
    assert result["name"] == "Bedford-Stuyvesant"
    assert record["rows"] == 1

    result, _ = tools.call("neighbourhood_profile", {"neighbourhood": "astoria"})
    assert result["complaints"]["total_by_group"]["noise"] == 360
    assert result["complaints"]["total"] == 360 + 3 * (10 + 5 + 1 + 20)
    assert result["complaints"]["first_month"] == "2026-06-01"
    assert result["complaints"]["newest_month"]["noise"] == 140
    assert "geometry" not in result and "complaints_monthly" not in result


@pytest.mark.parametrize("name", ["Oak", "oakwood", "Oakwod", "OAKWOOD"])
def test_close_names_resolve(repo, name):
    result, _ = AgentTools(repo).call("neighbourhood_profile", {"neighbourhood": name})
    assert result["name"] == "Oakwood"


def test_unknown_neighbourhood_is_an_error(repo):
    tools = AgentTools(repo)
    result, record = tools.call("neighbourhood_profile", {"neighbourhood": "Zzz"})
    assert result == {"error": "unknown neighbourhood 'Zzz'"} and record["error"]
    result, _ = tools.call("neighbourhood_profile", {})
    assert result == {"error": "neighbourhood is required"}


def test_search_passes_filters_by_id(repo):
    tools = AgentTools(repo)
    result, record = tools.call(
        "search_listings",
        {"neighbourhood": "Oakwood", "room_type": "Private room", "max_price": 42,
         "max_min_nights": 30},
    )  # fmt: skip
    assert repo.calls[-1] == ("search", "oakwood", "Private room", 42.0, 30, 5)
    assert [r["name"] for r in result["rows"]] == ["Room 1", "Room 2"]
    assert record["rows"] == 2


def test_listing_detail_is_trimmed(repo):
    result, _ = AgentTools(repo).call("listing_detail", {"listing_id": "2"})
    assert result["price"] == 42.0
    assert "host_key" not in result
    assert len(result["amenities"]) == 20 and result["n_amenities"] == 40
    assert len(result["recent_reviews"]) == 3
    assert len(result["recent_reviews"][0]["comments"]) == 303  # 300 + "..."
    assert result["recent_reviews"][0]["date"] == "2026-06-01"


def test_registration_share_orders_and_filters(repo):
    tools = AgentTools(repo)
    result, _ = tools.call("registration_share", {"order": "lowest"})
    assert [r["name"] for r in result["rows"]] == ["Bedford-Stuyvesant", "Astoria", "Oakwood"]
    result, _ = tools.call("registration_share", {})
    assert [r["name"] for r in result["rows"]] == ["Astoria", "Bedford-Stuyvesant", "Oakwood"]
    result, _ = tools.call("registration_share", {"borough": "Queens"})
    assert [r["name"] for r in result["rows"]] == ["Astoria"]


# --- The route ------------------------------------------------------------------------------
def test_ask_route_returns_answer_and_tool_calls(repo):
    llm = ScriptedLLM(call("registration_share", borough="Queens"), text("Astoria: 12%."))
    client = TestClient(create_app(repo, llm=llm))
    response = client.post("/api/ask", json={"question": "  Registration in Queens?  "})

    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "Astoria: 12%."
    assert body["tool_calls"][0]["name"] == "registration_share"
    question = llm.requests[0]["contents"][0].parts[0].text
    assert question == "Registration in Queens?"


def test_ask_route_without_key_is_503(repo):
    response = TestClient(create_app(repo)).post("/api/ask", json={"question": "Hi there"})
    assert response.status_code == 503
    assert "GEMINI_API_KEY" in response.json()["error"]


def test_ask_route_gemini_failure_is_502(repo):
    llm = ScriptedLLM(genai_errors.ClientError(429, {"error": {"message": "quota"}}))
    response = TestClient(create_app(repo, llm=llm)).post(
        "/api/ask", json={"question": "Anything?"}
    )
    assert response.status_code == 502
    assert "429" in response.json()["error"]


def test_no_key_means_no_client(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert gemini_client() is None


# --- Known-answer questions against the real Gemini API (opt-in) ------------------------------
live = pytest.mark.skipif(
    not (os.getenv("NYCSTAY_LLM_TESTS") == "1" and gemini_client() is not None),
    reason="set NYCSTAY_LLM_TESTS=1 and GEMINI_API_KEY to call Gemini",
)


@pytest.fixture
def live_agent(repo):
    return Agent(repo, gemini_client())


@pytest.mark.llm
@live
def test_live_best_match(live_agent):
    result = live_agent.ask("Which neighborhood is the best match for a private room under $60?")
    assert "Oakwood" in result.answer
    assert any(c["name"] == "rank_neighbourhoods" for c in result.tool_calls)


@pytest.mark.llm
@live
def test_live_noise_total(live_agent):
    result = live_agent.ask("How many noise complaints did Astoria have in total?")
    assert "360" in result.answer
    assert any(c["name"] == "neighbourhood_profile" for c in result.tool_calls)


@pytest.mark.llm
@live
def test_live_lowest_registration(live_agent):
    result = live_agent.ask("Which neighborhood has the lowest registration share?")
    assert "Bedford-Stuyvesant" in result.answer


@pytest.mark.llm
@live
def test_live_non_english_listing_name_is_described_in_english(live_agent):
    result = live_agent.ask("List every private room in Oakwood for a 30-night stay.")
    assert is_english(result.answer), result.answer
    assert "43" in result.answer  # the listing named in Chinese is still there


@pytest.mark.llm
@live
def test_live_question_in_another_language_gets_english(live_agent):
    result = live_agent.ask("Astoria 一共有多少噪音投诉？")
    assert is_english(result.answer), result.answer
    assert "360" in result.answer


@pytest.mark.llm
@live
def test_live_answer_has_no_headings_or_italics(live_agent):
    result = live_agent.ask("Best private rooms under $60, and which listings should I look at?")
    assert result.answer == tidy_answer(result.answer)
    assert not any(line.lstrip().startswith("#") for line in result.answer.splitlines())


@pytest.mark.llm
@live
def test_live_cheapest_listing(live_agent):
    result = live_agent.ask("What is the cheapest private room in Oakwood for a 30-night stay?")
    assert "Room 1" in result.answer and "41" in result.answer
