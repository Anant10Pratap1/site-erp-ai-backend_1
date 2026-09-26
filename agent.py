"""
agent.py — the AI layer for Site ERP.

A small LangGraph graph, powered by Gemini (via langchain-google-genai), that
turns a free-text material update (typed, or eventually sent via WhatsApp
through n8n) into a structured material log entry the ERP frontend can show
to a human for one-click confirmation.

Graph shape:
    extract  -> validate -> END

- extract:  ask Gemini to pull structured fields out of the raw text
- validate: pure-Python checks (no LLM) that decide whether the result is
            confident enough to auto-fill, or needs a human to double check
"""

import os
from datetime import date
from typing import TypedDict, Optional, List

from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import StateGraph, END

from utils import build_prompt, parse_llm_json, validate_extracted

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")


# ---------------------------------------------------------------------------
# State passed between graph nodes
# ---------------------------------------------------------------------------
class EntryState(TypedDict, total=False):
    raw_text: str
    known_materials: List[str]
    today: str
    llm_raw_output: str
    extracted: Optional[dict]
    status: str      # "ok" | "needs_review" | "error"
    message: str


# ---------------------------------------------------------------------------
# Graph nodes
# ---------------------------------------------------------------------------
def _get_llm():
    if not GEMINI_API_KEY:
        raise RuntimeError(
            "GEMINI_API_KEY is not set. Add it as an environment variable "
            "(locally in a .env file, or in Render's Environment settings)."
        )
    return ChatGoogleGenerativeAI(model=GEMINI_MODEL, google_api_key=GEMINI_API_KEY, temperature=0)


def extract_node(state: EntryState) -> EntryState:
    prompt = build_prompt(state["raw_text"], state.get("known_materials", []), state["today"])
    try:
        llm = _get_llm()
        response = llm.invoke(prompt)
        raw_output = response.content if hasattr(response, "content") else str(response)
        extracted = parse_llm_json(raw_output)
        return {**state, "llm_raw_output": raw_output, "extracted": extracted}
    except Exception as exc:  # noqa: BLE001 — surface any failure to the caller cleanly
        return {**state, "extracted": None, "status": "error", "message": str(exc)}


def validate_node(state: EntryState) -> EntryState:
    if state.get("status") == "error":
        return state  # already failed in extract_node, nothing to validate
    status, message = validate_extracted(state.get("extracted") or {}, state.get("known_materials", []))
    return {**state, "status": status, "message": message}


# ---------------------------------------------------------------------------
# Build + compile the graph once at import time
# ---------------------------------------------------------------------------
_graph = StateGraph(EntryState)
_graph.add_node("extract", extract_node)
_graph.add_node("validate", validate_node)
_graph.set_entry_point("extract")
_graph.add_edge("extract", "validate")
_graph.add_edge("validate", END)
compiled_graph = _graph.compile()


def run_agent(raw_text: str, known_materials: List[str]) -> dict:
    """Public entry point used by main.py (and, later, n8n via the API)."""
    initial_state: EntryState = {
        "raw_text": raw_text,
        "known_materials": known_materials or [],
        "today": date.today().isoformat(),
        "extracted": None,
        "status": "",
        "message": "",
    }
    result = compiled_graph.invoke(initial_state)
    return {
        "extracted": result.get("extracted"),
        "status": result.get("status"),
        "message": result.get("message"),
    }
