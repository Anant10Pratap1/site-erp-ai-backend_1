"""
test_utils.py — real, runnable tests for the dependency-free logic.
Run with: python3 test_utils.py
"""

from utils import parse_llm_json, validate_extracted, build_prompt


def check(name, condition):
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}")
    if not condition:
        raise SystemExit(1)


# --- parse_llm_json -----------------------------------------------------
check(
    "parses clean JSON",
    parse_llm_json('{"a": 1, "b": "x"}') == {"a": 1, "b": "x"},
)

check(
    "parses JSON wrapped in markdown fences",
    parse_llm_json('```json\n{"a": 1}\n```') == {"a": 1},
)

check(
    "parses JSON with stray text around it",
    parse_llm_json('Sure, here you go:\n{"a": 1}\nHope that helps!') == {"a": 1},
)

try:
    parse_llm_json("no json here at all")
    check("raises on no JSON found", False)
except ValueError:
    check("raises on no JSON found", True)


# --- validate_extracted --------------------------------------------------
known = ["OPC Cement (bags)", "TMT Steel Rod 12mm (kg)"]

status, msg = validate_extracted(
    {"materialName": "OPC Cement (bags)", "quantity": 50, "direction": "In (Received)"},
    known,
)
check("valid entry -> status ok", status == "ok")

status, msg = validate_extracted(
    {"materialName": "Cement", "quantity": 50, "direction": "In (Received)"},
    known,
)
check("unknown material name -> needs_review", status == "needs_review")

status, msg = validate_extracted(
    {"materialName": "OPC Cement (bags)", "quantity": -5, "direction": "In (Received)"},
    known,
)
check("negative quantity -> needs_review", status == "needs_review")

status, msg = validate_extracted(
    {"materialName": "OPC Cement (bags)", "quantity": "fifty", "direction": "In (Received)"},
    known,
)
check("non-numeric quantity -> needs_review", status == "needs_review")

status, msg = validate_extracted(
    {"materialName": "OPC Cement (bags)", "quantity": 50, "direction": "sideways"},
    known,
)
check("bad direction -> needs_review", status == "needs_review")

status, msg = validate_extracted(None, known)
check("empty extraction -> needs_review", status == "needs_review")

status, msg = validate_extracted(
    {"materialName": "Anything", "quantity": 10, "direction": "In (Received)"},
    [],  # no known materials registered yet -> can't reject on name match
)
check("no known materials registered -> name check skipped, status ok", status == "ok")


# --- build_prompt ---------------------------------------------------------
prompt = build_prompt("received 50 bags cement today", known, "2026-09-27")
check("prompt includes the raw text", "received 50 bags cement today" in prompt)
check("prompt includes known materials", "OPC Cement (bags)" in prompt)
check("prompt includes today's date", "2026-09-27" in prompt)

print("\nAll tests passed.")
