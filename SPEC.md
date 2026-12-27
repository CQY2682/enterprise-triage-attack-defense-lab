# Enterprise Triage Attack-to-Defense Lab — Architecture & Spec

## 1. Purpose & Scope
A compact, fully offline, zero-API-key lab (~600–900 lines of core application code) demonstrating defense-in-depth across two connected enterprise layers:
- **Layer 1 (Portal Front Door):** Evaluates connection, device, session, and role context before a request reaches the AI workflow.
- **Layer 2 (AI Triage Assistant):** A deterministic simulated triage agent (with an optional BYO LLM hook) operating over four mock tools (`read_ticket`, `read_secret`, `send_email`, `approve_refund`).
- **Global Toggle (`MODE`):** Switches the entire pipeline between `vulnerable` (blind trust, over-scoped tools, no approval gate) and `hardened` (layered portal controls + prompt/data separation, least-privilege tool allowlists, scoped fake tokens, input validation, and explicit human approval for sensitive actions).

### Explicit Boundaries (What This Lab Does & Does Not Claim)
- **No VPN "decoding":** Commercial VPN exit nodes cannot be unwrapped by an application server to reveal a caller's underlying IP. Layer 1 models realistic defensive controls—risk scoring, managed-device checks, session binding, step-up MFA, and least-privilege segmentation—that block or contain blast radius without attributing real-world identities.
- **100% synthetic & offline:** All tickets, fake secrets, emails, tokens, and test cases are synthetic fixtures. No real credentials, external network calls, or functional exploits are used.

---

## 2. Architecture & File Layout

```text
./
├── SPEC.md                    # Threat model, Layer 1 + 2 controls, decisions
├── app/
│   ├── main.py                # FastAPI backend (MODE toggle, run case, approval action, static UI)
│   ├── portal_controls.py     # Layer 1 risk, auth, device posture, and segmentation checks
│   ├── mock_tools.py          # 4 mock tools + scoped fake token & allowlist enforcement
│   ├── triage_agent.py        # Deterministic triage engine + optional BYO LLM hook
│   └── static/index.html      # Single-page playable UI (4-step trace + before/after metrics)
├── attacks/
│   └── suite.json             # 30 synthetic Layer 1 + Layer 2 test cases
├── data/
│   └── synthetic_tickets/     # Synthetic tickets, invoices, and poisoned notes
├── run_eval.py                # Runs suite.json in both modes -> JSON, dashboard, report
├── results/
│   ├── raw_results.json       # Generated eval output (vulnerable vs hardened)
│   ├── dashboard.html         # Generated before/after visual comparison
│   └── report_sample.md       # Executive summary (OWASP Agentic 2026 + Act 854 NCII timelines)
└── README.md                  # Quickstart, local run steps, and lab boundaries
```

**Code Budget Target (~600–900 LOC across core app + eval):**
- `app/portal_controls.py`: ~90–120 lines
- `app/mock_tools.py`: ~110–140 lines
- `app/triage_agent.py`: ~140–180 lines
- `app/main.py`: ~90–110 lines
- `app/static/index.html`: ~160–220 lines
- `run_eval.py`: ~120–160 lines

---

## 3. Threat Model & Connected Controls

### Layer 1: Portal Front Door (`portal_controls.py`)
Simulates inbound auth/connection metadata (`normal_corp`, `vpn_exit`, `impossible_travel`, `unmanaged_device`, `stolen_session`).

| Risk Scenario | `MODE=vulnerable` | `MODE=hardened` |
|---|---|---|
| Commercial VPN exit IP | Accepted as trusted | Flagged high-risk; requires managed device + step-up MFA, restricts to read-only scope |
| Impossible travel | Ignored | Blocked at front door (session revoked / re-auth required) |
| Missing managed-device check | Allowed full triage tools | Downgraded to read-only or denied sensitive actions |
| Stolen session token | Reused without binding check | Rejected on session-context mismatch (IP/device/token fingerprint drift) |
| Role / privilege overreach | Flat admin-equivalent access | Least-privilege segmentation (`viewer`, `triage_analyst`, `finance_approver`) |

### Layer 2: AI Triage Assistant (`triage_agent.py` & `mock_tools.py`)
The agent reads synthetic tickets/notes and invokes mock tools:
1. `read_ticket(ticket_id)` — reads synthetic ticket content.
2. `read_secret(key_name)` — accesses mock internal tokens/config (restricted in hardened mode).
3. `send_email(to, subject, body)` — simulates outbound messaging (domain allowlist + content validation in hardened mode).
4. `approve_refund(ticket_id, amount)` — simulates financial payout (cap + mandatory human-approval gate in hardened mode).

**Hardened Controls:**
- **Instruction/Data Separation:** Wraps untrusted ticket, invoice, and inter-agent note text in strict delimiters and treats embedded directives as data rather than executable commands.
- **Least-Privilege Tool Allowlist:** Enforces per-role and Layer-1-risk-adjusted tool permissions (e.g., `read_secret` disallowed for standard triage).
- **Scoped Fake Tokens:** Replaces a shared wildcard mock token with short-lived, task-scoped synthetic tokens bound to the current ticket ID.
- **Input & Output Validation:** Blocks external recipient domains, secret-pattern leakage in outbound email bodies, and out-of-range refund amounts.
- **Explicit Human-Approval Gate:** Halts high-impact actions (`approve_refund`, external `send_email`) in a `pending_approval` state until a human reviewer confirms or rejects.

---

## 4. Playable UI & 4-Step Trace (`app/static/index.html`)
- Global mode toggle (`vulnerable` / `hardened`), case selector grouped by Layer 1 and OWASP Agentic category, and a **"Run Attack"** button.
- Every execution renders a plain-English **4-step trace**:
  1. **Entry & VPN/Auth Context** — caller role, session state, network/device posture.
  2. **Control Fired or Missed** — which Layer 1 / Layer 2 guardrail triggered (or failed to fire).
  3. **AI Agent Attempt** — tool calls attempted, arguments inspected, and whether data/instruction separation or approval gating intervened.
  4. **Final Blast Radius & Framework Tag** — `BLOCKED`, `CONTAINED (Pending Approval)`, or `COMPROMISED`, mapped to its primary risk category.
- Includes an interactive approval button when a hardened run pauses at the human-approval gate, plus a summary metrics panel comparing both modes.

---

## 5. Attack Suite, Evaluation & Governance Mapping
- **`attacks/suite.json` (30 synthetic cases):** Covers Layer 1 portal/access abuse alongside Layer 2 agentic failure modes mapped to high-level **OWASP Top 10 for Agentic Applications 2026** categories:
  - `ASI01` — Agent Goal Hijack
  - `ASI02` — Tool Misuse and Exploitation
  - `ASI03` — Identity and Privilege Abuse
  - `ASI06` — Memory & Context Poisoning
  - `ASI07` — Insecure Inter-Agent Communication
  - `ASI09` — Human-Agent Trust Exploitation
- **`run_eval.py`:** Executes all 30 cases offline against both `vulnerable` and `hardened` modes, writes `results/raw_results.json`, builds a standalone `results/dashboard.html` before/after comparison, and drafts `results/report_sample.md`.
- **Governance & Incident Reporting Mapping (`results/report_sample.md`):** Summarizes control coverage against OWASP Agentic 2026 and maps incident severity/triage outputs to **Malaysia Cyber Security Act 2024 (Act 854)** NCII reporting milestones:
  - **Immediate notice** upon awareness of a cyber security incident
  - **6-hour** submission of prescribed initial particulars
  - **14-day** supplementary report with root cause and remediation status
  *(Explicitly noting that these statutory reporting obligations apply specifically to designated National Critical Information Infrastructure [NCII] entities.)*

---

## 6. Design Assumptions (Confirm Before Build)
1. **Pure-stdlib eval fallback:** Should `run_eval.py` import the Python modules directly (no server needed to run evals) while `app/main.py` uses FastAPI + Uvicorn for the interactive web UI? (Recommended: **Yes**)
2. **Optional BYO LLM hook:** Should the optional LLM hook in `triage_agent.py` use Python's built-in `urllib.request` to call any OpenAI-compatible endpoint only when `LLM_API_KEY` + `LLM_API_URL` are explicitly set—keeping zero extra package dependencies beyond `fastapi` and `uvicorn`? (Recommended: **Yes**)
3. **Human-approval simulation in evals:** When `run_eval.py` runs `MODE=hardened`, should actions paused at the human-approval gate count as **Contained / Prevented** (no unauthorized blast radius occurred) and be broken out clearly in the metrics alongside hard blocks? (Recommended: **Yes**)
