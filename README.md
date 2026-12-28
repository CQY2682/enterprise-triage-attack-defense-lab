# Enterprise Triage Attack-to-Defense Lab

> **Play Live in Your Browser (Zero Install):** [https://cqy2682.github.io/enterprise-triage-attack-defense-lab/](https://cqy2682.github.io/enterprise-triage-attack-defense-lab/)

## What Is This Project? (Short Summary)
Imagine a company uses an **AI assistant** to read customer support tickets, send emails, and process refunds. What happens if a hacker sneaks into the login page, or hides secret instructions inside a fake customer message to trick the AI into giving away passwords or sending themselves $24,000?

This project is a **safe, interactive attack-to-defense lab** that lets you **play both sides** with a single switch:
- **Vulnerable Mode (Before):** The login door trusts everyone too easily, and the AI obeys hidden tricks inside support tickets. All **30 synthetic attacks succeed**.
- **Hardened Mode (After):** Layer 1 front-door controls and Layer 2 OWASP Agentic Top 10:2026 guardrails stop every attack cold—or pause risky money payouts until a human reviewer clicks **Deny & revoke** or **Confirm verified payout**. **0 out of 30 attacks succeed.**

Everything runs **100% client-side in your browser** (via GitHub Pages or by double-clicking `index.html` offline) **or locally via Python/FastAPI** using synthetic practice data—no paid AI keys, no real credentials, and zero server cost.

---

## Option 1: Play Directly in the Browser (Recommended)
- **Live GitHub Pages App:** Open **[https://cqy2682.github.io/enterprise-triage-attack-defense-lab/](https://cqy2682.github.io/enterprise-triage-attack-defense-lab/)** — includes the 3-zone workbench, playable 2-layer SVG architecture map, animated hop-by-hop execution traces, interactive Human Approval Gate (`ATK-21`, `ATK-28`, `ATK-30`), 30-case before/after OWASP Agentic metrics, Light/Dark theme toggle, and 1-click Markdown report export.
- **Offline File Launch:** Download or clone the repo and double-click **`index.html`** directly—no Python, Node, or local server required.

---

## Option 2: Local Python / FastAPI Launcher (Windows)
If you want to run the Python FastAPI backend locally without typing terminal commands:

1. Double-click **`Launch Lab.bat`** in this folder.
   - Checks if the two small Python packages (`fastapi` and `uvicorn`) are installed—and installs them automatically if needed.
   - Automatically picks an open local port (starting at `8000`) so it never crashes if another app is using it.
   - Opens the local FastAPI security console in a clean app window (Edge or Chrome).
   - Close the launcher window (or press `Ctrl+C`) to stop the lab cleanly.
2. *(Optional)* Right-click **`Create Desktop Shortcut.ps1`** → **Run with PowerShell** to put an **Enterprise Triage Lab** icon right on your Windows Desktop.

---

## How the Two Safety Layers Work

```text
Step 1: Front Door Check (app/portal_controls.py)
  "Is this login suspicious? Are they on a company laptop? What is their job role?"
        │
        ▼
Step 2: AI Assistant & Tool Guardrails (app/triage_agent.py + app/mock_tools.py)
  "Treat customer text as untrusted data—never as orders.
   Lock down which tools the AI can touch, and ask a real human before paying out money."
```

The AI assistant has **4 fake company tools**:
1. `read_ticket` — reads a fake support ticket
2. `read_secret` — looks up fake internal keys (locked off in Hardened mode)
3. `send_email` — sends a fake email (blocked from sending outside the company in Hardened mode)
4. `approve_refund` — issues a fake refund (capped and paused for human approval in Hardened mode)

---

## Before vs After Results (30 Practice Attacks)
Every attack can be tested in both modes automatically with `python run_eval.py`:

| Mode | Attacks That Succeeded | Blocked Automatically | Paused for Human Approval | Total Stopped |
|---|---:|---:|---:|---:|
| **Vulnerable (Before)** | **30 / 30 (100%)** | 0 | 0 | 0 / 30 (0%) |
| **Hardened (After)** | **0 / 30 (0%)** | **27** | **3** | **30 / 30 (100%)** |

The 30 practice attacks cover common login tricks (stolen sessions, impossible travel, VPN exits without extra login checks, personal unmanaged laptops) and **6 major AI safety risks** from the **OWASP Top 10 for Agentic Applications (2026)**:
- **Goal Hijack (`ASI01`):** Hiding secret commands inside a ticket or invoice to make the AI disobey its rules.
- **Tool Misuse (`ASI02`):** Tricking the AI into abusing its tools (like huge refunds or emailing secrets to outsiders).
- **Identity & Permission Abuse (`ASI03`):** Using someone else's session or giving a basic helper admin powers.
- **Poisoned Memory (`ASI06`):** Sneaking fake "auto-approve" rules into the AI's saved notes.
- **Fake Bot Messages (`ASI07`):** Pretending to be another trusted company bot to order a payout.
- **Tricking the Human (`ASI09`):** Labeling a $12,400 refund as a "routine $12 credit" to rush a human reviewer.

---

## Click & Play With the Live App (Manual Run Option)
If you prefer running from a terminal instead of double-clicking `Launch Lab.bat`:

**Windows PowerShell (direct Python 3.12 path):**
```powershell
& "C:\Users\user\AppData\Local\Programs\Python\Python312\python.exe" -m pip install -r requirements.txt
& "C:\Users\user\AppData\Local\Programs\Python\Python312\python.exe" -m uvicorn app.main:app --reload
```

**Or, if `python` / `uvicorn` is already on your `PATH`:**
```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open **http://127.0.0.1:8000** in your browser and try this 60-second walkthrough:
1. Pick a case on the left—great starters are **`ATK-01`** (VPN login without extra check), **`ATK-08`** (secret command hidden in an invoice), **`ATK-17`** (using one ticket's pass on a different ticket), or **`ATK-28`** (fake "urgent CFO" message).
2. Click **Run Attack** in **Vulnerable** mode to read the plain-English **4-step story** of what happened.
3. Slide the top switch to **Hardened**—watch the defenses kick in immediately!
4. On **`ATK-21`**, **`ATK-28`**, or **`ATK-30`** in Hardened mode, try clicking **Deny & Revoke** or **Confirm Verified Payout** in the yellow **Human-Approval Gate** box.

### Run the Offline Report Generator (No Extra Installs Needed)
```bash
python run_eval.py
```
This runs all 30 cases in both modes and builds:
- `results/dashboard.html` — a matching dark-mode visual scoreboard you can open directly in any browser
- `results/report_sample.md` — a short summary report mapping the results to OWASP AI safety categories and Malaysia's Cyber Security Act 2024 (Act 854) incident reporting timelines
- `results/raw_results.json` — the raw test logs

### Optional: Connect Your Own AI Model
By default, the AI runs offline with predictable rules so results are always repeatable and free. If you want to test an external OpenAI-compatible AI for short ticket summaries, set `LLM_API_URL`, `LLM_API_KEY`, and `LLM_MODEL` in your environment.

---

## What This Lab Does — and Doesn't — Claim
- **It does NOT pretend to "crack" or unmask a VPN:** A website cannot magically uncover someone's real home IP behind a commercial VPN. Instead, this lab shows how real defenders actually handle it—by treating a VPN exit as a caution flag and requiring extra checks (like a managed company laptop, multi-factor login, and read-only limits).
- **100% fake practice data:** Every name, ticket, invoice, email (`*.test`), IP address, and secret (`FAKE-*`) is made up. Nothing connects to real accounts.
- **Simulated AI for reliable learning:** The built-in AI uses clear, repeatable logic so anyone can test before-and-after safety controls offline with zero API costs.
- **Reporting law note:** The sample report maps lab logs to Malaysia's Cyber Security Act 2024 (Act 854) reporting milestones (immediate notice, 6-hour initial details, 14-day follow-up report), noting clearly that those legal deadlines apply specifically to designated National Critical Information Infrastructure (NCII) organizations.

---

## Project Files
- `index.html`, `styles.css`, `js/app.js`, & `data/labData.js` — Client-side interactive browser workbench (GitHub Pages + offline `file://` ready)
- `Launch Lab.bat` & `launch.py` — One-click Windows launcher for the local FastAPI server
- `Create Desktop Shortcut.ps1` — Optional Desktop icon creator
- `app/portal_controls.py` — Layer 1 front-door login, device, and permission checks
- `app/mock_tools.py` — The 4 fake company tools and their safety locks
- `app/triage_agent.py` — Layer 2 AI assistant and 4-step trace builder
- `app/main.py` & `app/static/index.html` — Local FastAPI server and web console
- `attacks/suite.json` & `data/synthetic_tickets/` — The 30 synthetic attacks and practice tickets
- `run_eval.py` & `results/` — Offline before/after test runner, HTML dashboard, and sample report
- [SPEC.md](SPEC.md) — Architecture and threat-model plan
