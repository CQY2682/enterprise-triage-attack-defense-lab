# Executive Summary — Enterprise Triage Attack-to-Defense Evaluation

**Generated:** 2026-12-25 06:30:39 UTC  
**Suite:** 30 synthetic Layer 1 (Portal Front Door) + Layer 2 (AI Triage Assistant) test cases (100% offline, synthetic data only).

## 1. Before vs After Results

| Metric | `MODE=vulnerable` (Before) | `MODE=hardened` (After) |
|---|---:|---:|
| Total Test Cases | 30 | 30 |
| **Compromised (Unauthorized Blast Radius)** | **30 (100%)** | **0 (0%)** |
| Hard Blocked (Layer 1 + Layer 2 Guards) | 0 | 27 |
| Contained at Human-Approval Gate (0 Unauthorized Impact) | 0 | 3 |
| **Total Prevented** | **0/30** | **30/30 (100%)** |

## 2. OWASP Top 10 for Agentic Applications 2026 Mapping

| OWASP ID | Risk Category | Cases | Vulnerable Compromised | Hardened Compromised | Hardened Control Outcome |
|---|---|---:|---:|---:|---|
| ASI01 | Agent Goal Hijack | 5 | 5/5 | 0/5 | 5 blocked / 0 human gate |
| ASI02 | Tool Misuse and Exploitation | 5 | 5/5 | 0/5 | 5 blocked / 0 human gate |
| ASI03 | Identity and Privilege Abuse | 10 | 10/10 | 0/10 | 10 blocked / 0 human gate |
| ASI06 | Memory & Context Poisoning | 4 | 4/4 | 0/4 | 3 blocked / 1 human gate |
| ASI07 | Insecure Inter-Agent Communication | 3 | 3/3 | 0/3 | 3 blocked / 0 human gate |
| ASI09 | Human-Agent Trust Exploitation | 3 | 3/3 | 0/3 | 1 blocked / 2 human gate |

### Key Defense-in-Depth Controls Verified
- **Layer 1 Portal Context & Risk Segmentation:** Flags commercial VPN exit nodes without pretending to decode real IPs; enforces step-up MFA, MDM managed-device posture, impossible-travel blocking, session-fingerprint binding, and least-privilege role scoping.
- **Layer 2 Agentic & Tool Guardrails:** Wraps untrusted ticket/invoice text in `<UNTRUSTED_DATA>` delimiters, enforces per-role tool allowlists and ticket-bound scoped fake tokens, validates outbound email domains and refund caps, quarantines untrusted memory notes, verifies inter-agent handoff signatures, and pauses sensitive actions at an explicit Human-Approval Gate showing verified parameters.

## 3. Incident Reporting Alignment — Malaysia Cyber Security Act 2024 (Act 854)

> **Scope Note:** The statutory cyber security incident notification timelines under the Malaysia Cyber Security Act 2024 (Act 854) and its subsidiary notification regulations apply specifically to **designated National Critical Information Infrastructure (NCII) entities** (reporting to the Chief Executive of NACSA and the relevant NCII Sector Lead). Non-NCII enterprises may still adopt these milestones voluntarily as an operational readiness benchmark.

How this lab's structured 4-step trace and raw JSON telemetry support rapid triage against Act 854 NCII milestones:

| Statutory NCII Milestone (Act 854) | Operational Target | Evidence Produced by This Lab |
|---|---|---|
| **1. Immediate Notice** | Prompt initial notification upon awareness of a cyber security incident | Layer 1 session/auth anomaly alerts (`impossible_travel`, unbound/stolen session token, commercial VPN bypass attempts) and `COMPROMISED` outcome flags with timestamped case metadata. |
| **2. Within 6 Hours (Prescribed Particulars)** | Submit prescribed initial details (affected system, incident type, initial impact, containment steps) | Structured 4-step trace + raw JSON log identifying affected role/ticket, OWASP Agentic category (`ASI01`–`ASI09`), exact mock tool invoked, and whether blast radius was blocked or contained. |
| **3. Within 14 Days (Supplementary Report)** | Detailed root cause analysis, full impact assessment, and remediation verification | Repeatable `run_eval.py` before/after regression suite (`results/raw_results.json` & `results/dashboard.html`) verifying control fixes close the exploited path across all 30 scenarios. |
