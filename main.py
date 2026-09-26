"""
main.py — FastAPI backend for Site ERP's AI layer.

Same overall pattern as Sanatan Drishti: Python + FastAPI + Gemini, deployed
on Render. This service is stateless (no database) — it just turns free text
into a structured, human-reviewable material entry. The frontend (or n8n,
later) calls this and shows the result to a person to confirm before saving.
"""

import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List

from agent import run_agent

app = FastAPI(title="Site ERP — AI Layer", version="0.1.0")

# Wide-open CORS for now (this is a solo-testing phase, no real users yet).
# Tighten this to your actual frontend domain before giving anyone else access.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ParseEntryRequest(BaseModel):
    text: str
    known_materials: List[str] = []


class ParseEntryResponse(BaseModel):
    extracted: dict | None
    status: str
    message: str


@app.get("/")
def health_check():
    return {
        "status": "ok",
        "service": "site-erp-ai-layer",
        "gemini_key_configured": bool(os.environ.get("GEMINI_API_KEY")),
    }


@app.post("/api/parse-entry", response_model=ParseEntryResponse)
def parse_entry(req: ParseEntryRequest):
    if not req.text or not req.text.strip():
        raise HTTPException(status_code=400, detail="text is required")
    result = run_agent(req.text, req.known_materials)
    if result["status"] == "error":
        raise HTTPException(status_code=502, detail=result["message"])
    return result
