"""
utils.py — pure, dependency-free logic used by agent.py.

Kept separate from agent.py (which needs langchain/langgraph installed)
so this file's logic can be unit-tested with nothing but the Python
standard library.
"""

import json
import re
from typing import List, Tuple, Optional


def build_prompt(raw_text: str, known_materials: List[str], today: str) -> str:
    materials_list = ", ".join(known_materials) if known_materials else "(none registered yet)"
    return f"""You are a construction site material log assistant.

Known materials already registered for this project: {materials_list}

Read the user's message below and extract a single JSON object with EXACTLY
these keys, nothing else, no markdown fences, no commentary:

- "date": a date in YYYY-MM-DD format. If no date is mentioned, use "{today}".
- "materialName": the material name. Match it to the closest entry in the
  known materials list above if there is a reasonable match; otherwise return
  the material name as written by the user.
- "direction": either "In (Received)" if material arrived/was delivered, or
  "Out (Used)" if material was consumed/used/issued.
- "quantity": a plain number (no units, no commas).
- "site": the store or site name if mentioned, else "".
- "remarks": any other short relevant detail, else "".

User message: "{raw_text}"

Respond with ONLY the JSON object.
"""


def parse_llm_json(text: str) -> dict:
    """Extract a JSON object from an LLM response, tolerating markdown fences
    or stray text around it."""
    cleaned = text.strip()
    cleaned = re.sub(r"^```(json)?", "", cleaned, flags=re.IGNORECASE).strip()
    cleaned = re.sub(r"```$", "", cleaned).strip()

    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if not match:
        raise ValueError(f"No JSON object found in LLM output: {text!r}")
    return json.loads(match.group(0))


def validate_extracted(extracted: Optional[dict], known_materials: List[str]) -> Tuple[str, str]:
    """Returns (status, message). status is 'ok' or 'needs_review'."""
    if not extracted:
        return "needs_review", "Could not extract any structured data — please fill the form manually."

    problems = []

    material = (extracted.get("materialName") or "").strip()
    if not material:
        problems.append("no material name found")
    elif known_materials and material not in known_materials:
        problems.append(f'"{material}" is not an exact match in your Material Library — please confirm')

    qty = extracted.get("quantity")
    try:
        qty_num = float(qty)
        if qty_num <= 0:
            problems.append("quantity must be greater than zero")
    except (TypeError, ValueError):
        problems.append("quantity is missing or not a number")

    direction = (extracted.get("direction") or "").strip()
    if direction not in ("In (Received)", "Out (Used)"):
        problems.append("could not tell if this was material received or used")

    if problems:
        return "needs_review", "Please double check: " + "; ".join(problems) + "."
    return "ok", "Looks good — review and save."
