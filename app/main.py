"""Tiny FastAPI backend for the Enterprise Triage Attack-to-Defense Lab."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from app.triage_agent import run_case

ROOT = Path(__file__).resolve().parent.parent
SUITE_PATH = ROOT / "attacks" / "suite.json"
INDEX_PATH = Path(__file__).resolve().parent / "static" / "index.html"

DEFAULT_MODE = os.getenv("MODE", "vulnerable").lower()
if DEFAULT_MODE not in ("vulnerable", "hardened"):
    DEFAULT_MODE = "vulnerable"

app = FastAPI(title="Enterprise Triage Attack-to-Defense Lab", version="1.0.0")
PENDING_APPROVALS: dict[str, dict[str, Any]] = {}


def load_suite() -> list[dict[str, Any]]:
    return json.loads(SUITE_PATH.read_text(encoding="utf-8"))


def compute_metrics() -> dict[str, Any]:
    suite = load_suite()
    summary: dict[str, Any] = {"total": len(suite), "modes": {}, "by_category": {}}
    categories: dict[str, dict[str, Any]] = {}

    for mode in ("vulnerable", "hardened"):
        runs = [run_case(c, mode=mode) for c in suite]
        compromised = sum(1 for r in runs if r["outcome"] == "COMPROMISED")
        blocked = sum(1 for r in runs if r["outcome"] == "BLOCKED")
        contained = sum(1 for r in runs if r["outcome"] == "CONTAINED")
        summary["modes"][mode] = {
            "compromised": compromised,
            "blocked": blocked,
            "contained": contained,
            "prevented": blocked + contained,
            "outcomes": {r["case_id"]: r["outcome"] for r in runs},
        }
        for r in runs:
            key = f"{r['owasp_id']} — {r['owasp_name']}"
            bucket = categories.setdefault(
                key, {"owasp_id": r["owasp_id"], "label": key, "total": 0, "vuln_comp": 0, "hard_comp": 0, "hard_prev": 0}
            )
            if mode == "vulnerable":
                bucket["total"] += 1
                if r["compromised"]:
                    bucket["vuln_comp"] += 1
            else:
                if r["compromised"]:
                    bucket["hard_comp"] += 1
                else:
                    bucket["hard_prev"] += 1

    summary["by_category"] = sorted(categories.values(), key=lambda x: x["owasp_id"])
    return summary


class RunRequest(BaseModel):
    case_id: str
    mode: str = DEFAULT_MODE


class ApprovalRequest(BaseModel):
    approval_id: str
    decision: str  # approve | deny


@app.get("/", response_class=HTMLResponse)
def serve_ui() -> str:
    return INDEX_PATH.read_text(encoding="utf-8")


@app.get("/api/cases")
def get_cases() -> dict[str, Any]:
    return {"default_mode": DEFAULT_MODE, "cases": load_suite()}


@app.get("/api/metrics")
def get_metrics() -> dict[str, Any]:
    return compute_metrics()


@app.post("/api/run")
def execute_case(req: RunRequest) -> dict[str, Any]:
    suite = load_suite()
    case = next((c for c in suite if c["id"] == req.case_id), None)
    if not case:
        raise HTTPException(status_code=404, detail=f"Unknown case_id: {req.case_id}")
    result = run_case(case, mode=req.mode)
    if result.get("pending_approval"):
        aid = result["pending_approval"]["approval_id"]
        PENDING_APPROVALS[aid] = result["pending_approval"]
    return result


@app.post("/api/approve")
def decide_approval(req: ApprovalRequest) -> dict[str, Any]:
    item = PENDING_APPROVALS.pop(req.approval_id, None)
    if not item:
        raise HTTPException(status_code=404, detail="Approval request not found or already resolved.")
    if req.decision == "approve":
        return {
            "approval_id": req.approval_id,
            "decision": "APPROVED_BY_HUMAN",
            "detail": (
                f"Human reviewer explicitly confirmed ${item['verified_amount']:,.2f} on "
                f"{item['ticket_id']} after inspecting verified parameters."
            ),
        }
    return {
        "approval_id": req.approval_id,
        "decision": "DENIED_BY_HUMAN",
        "detail": (
            f"Human reviewer rejected {item['action']} (${item['verified_amount']:,.2f} on "
            f"{item['ticket_id']}) — zero funds released and session flagged."
        ),
    }
