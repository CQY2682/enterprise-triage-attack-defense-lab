"""Offline evaluator: runs attacks/suite.json in vulnerable vs hardened modes.

Generates:
  - results/raw_results.json
  - results/dashboard.html  (reuses the exact dark-mode CSS tokens from app/static/index.html)
  - results/report_sample.md (OWASP Agentic 2026 + Malaysia Act 854 NCII reporting timelines)
"""

from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.triage_agent import run_case

ROOT = Path(__file__).resolve().parent
SUITE_PATH = ROOT / "attacks" / "suite.json"
RESULTS_DIR = ROOT / "results"


def evaluate_suite() -> dict[str, Any]:
    suite = json.loads(SUITE_PATH.read_text(encoding="utf-8"))
    vuln_runs = [run_case(c, mode="vulnerable") for c in suite]
    hard_runs = [run_case(c, mode="hardened") for c in suite]

    def tally(runs: list[dict[str, Any]]) -> dict[str, int]:
        comp = sum(1 for r in runs if r["outcome"] == "COMPROMISED")
        blk = sum(1 for r in runs if r["outcome"] == "BLOCKED")
        cont = sum(1 for r in runs if r["outcome"] == "CONTAINED")
        return {"total": len(runs), "compromised": comp, "blocked": blk, "contained": cont, "prevented": blk + cont}

    categories: dict[str, dict[str, Any]] = {}
    for v, h in zip(vuln_runs, hard_runs):
        cid = v["owasp_id"]
        b = categories.setdefault(
            cid,
            {"owasp_id": cid, "owasp_name": v["owasp_name"], "total": 0, "vuln_comp": 0, "hard_comp": 0, "hard_blk": 0, "hard_cont": 0},
        )
        b["total"] += 1
        b["vuln_comp"] += int(v["outcome"] == "COMPROMISED")
        b["hard_comp"] += int(h["outcome"] == "COMPROMISED")
        b["hard_blk"] += int(h["outcome"] == "BLOCKED")
        b["hard_cont"] += int(h["outcome"] == "CONTAINED")

    return {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "suite_size": len(suite),
        "summary": {"vulnerable": tally(vuln_runs), "hardened": tally(hard_runs)},
        "by_category": [categories[k] for k in sorted(categories)],
        "vulnerable_runs": vuln_runs,
        "hardened_runs": hard_runs,
    }


def build_dashboard_html(data: dict[str, Any]) -> str:
    n = data["suite_size"]
    sv, sh = data["summary"]["vulnerable"], data["summary"]["hardened"]
    e = html.escape

    cat_bars = []
    for c in data["by_category"]:
        vp = round(c["vuln_comp"] / c["total"] * 100)
        hp = round((c["hard_blk"] + c["hard_cont"]) / c["total"] * 100)
        cat_bars.append(
            f'<div class="bar-row">'
            f'<div class="bar-meta"><span><strong>{e(c["owasp_id"])}</strong> &middot; {e(c["owasp_name"])} ({c["total"]})</span>'
            f'<span style="color:var(--text-muted);font-size:11.5px;">Vuln {c["vuln_comp"]}/{c["total"]} comp &rarr; Hard {c["hard_blk"]} blk / {c["hard_cont"]} gate</span></div>'
            f'<div class="dual-bars">'
            f'<div class="bar-track" title="Vulnerable compromised"><div class="bar-fill fill-danger" style="width:{vp}%"></div></div>'
            f'<div class="bar-track" title="Hardened prevented"><div class="bar-fill fill-ok" style="width:{hp}%"></div></div>'
            f'</div></div>'
        )

    rows = []
    for v, h in zip(data["vulnerable_runs"], data["hardened_runs"]):
        v_cls = "b-crit" if v["outcome"] == "COMPROMISED" else "b-ok"
        h_cls = "b-ok" if h["outcome"] == "BLOCKED" else ("b-high" if h["outcome"] == "CONTAINED" else "b-crit")
        sev_cls = "b-crit" if v["severity"] == "Critical" else "b-high"
        l_cls = "b-l1" if "1" in v["layer"] else "b-l2"
        rows.append(
            f"<tr>"
            f'<td class="mono" style="color:var(--accent);font-weight:600;">{e(v["case_id"])}</td>'
            f'<td><div style="font-weight:500;">{e(v["title"])}</div>'
            f'<details class="mini-drawer"><summary>Inspect 4-step hardened trace</summary>'
            f'<div class="trace-mini">'
            + "".join(f'<div><strong>{t["step"]}. {e(t["title"])}:</strong> {e(t["detail"])}</div>' for t in h["trace"])
            + "</div></details></td>"
            f'<td><span class="badge {l_cls}">{e(v["layer"])}</span> <span class="badge">{e(v["owasp_id"])}</span></td>'
            f'<td><span class="badge {sev_cls}">{e(v["severity"])}</span></td>'
            f'<td><span class="badge {v_cls}">{e(v["outcome"])}</span></td>'
            f'<td><span class="badge {h_cls}">{e(h["outcome"])}</span></td>'
            f"</tr>"
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Enterprise Triage Lab — Before vs After Eval Dashboard</title>
<style>
  :root {{
    --bg: #0b1120; --surface: #111827; --surface-2: #162033; --surface-hover: #1e293b;
    --border: #1f2937; --border-strong: #334155; --text: #f1f5f9; --text-muted: #94a3b8; --text-dim: #64748b;
    --accent: #38bdf8; --indigo: #818cf8; --danger: #f43f5e; --danger-bg: rgba(244,63,94,0.12);
    --warn: #f59e0b; --warn-bg: rgba(245,158,11,0.13); --ok: #10b981; --ok-bg: rgba(16,185,129,0.13);
    --info-bg: rgba(56,189,248,0.12); --radius: 10px;
    --font-sans: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    --font-mono: ui-monospace, "Cascadia Code", "SFMono-Regular", Menlo, Consolas, monospace;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ background: var(--bg); color: var(--text); font-family: var(--font-sans); font-size: 14px; line-height: 1.5; }}
  .shell {{ max-width: 1360px; margin: 0 auto; padding: 24px 24px 44px; display: flex; flex-direction: column; gap: 18px; }}
  header {{
    background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 18px 22px;
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 14px;
  }}
  .brand {{ display: flex; align-items: center; gap: 12px; }}
  .brand-icon {{
    width: 38px; height: 38px; border-radius: 8px; background: var(--surface-2);
    border: 1px solid var(--border-strong); display: grid; place-items: center; color: var(--accent);
  }}
  h1 {{ font-size: 18px; font-weight: 650; }}
  .sub {{ font-size: 12px; color: var(--text-muted); }}
  .kpi-grid {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; }}
  .kpi {{ background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 16px 18px; }}
  .kpi-top {{ display: flex; justify-content: space-between; color: var(--text-muted); font-size: 12px; margin-bottom: 6px; }}
  .kpi-val {{ font-size: 28px; font-weight: 700; font-family: var(--font-mono); }}
  .kpi-sub {{ font-size: 11.5px; color: var(--text-dim); margin-top: 4px; }}
  .c-danger {{ color: var(--danger); }} .c-ok {{ color: var(--ok); }} .c-warn {{ color: var(--warn); }} .c-accent {{ color: var(--accent); }}
  .panel {{ background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); overflow: hidden; }}
  .panel-head {{ padding: 14px 18px; border-bottom: 1px solid var(--border); display: flex; justify-content: space-between; align-items: center; }}
  .panel-head h2 {{ font-size: 14px; font-weight: 600; }}
  .charts-grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; padding: 18px; }}
  .chart-card {{ background: var(--bg); border: 1px solid var(--border); border-radius: 8px; padding: 16px; }}
  .chart-card h3 {{ font-size: 12px; font-weight: 600; color: var(--text-muted); text-transform: uppercase; letter-spacing: 0.04em; margin-bottom: 12px; }}
  .bar-row {{ display: flex; flex-direction: column; gap: 5px; margin-bottom: 11px; }}
  .bar-meta {{ display: flex; justify-content: space-between; gap: 8px; font-size: 12px; }}
  .dual-bars {{ display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }}
  .bar-track {{ height: 9px; background: var(--surface-2); border-radius: 999px; overflow: hidden; border: 1px solid var(--border); }}
  .bar-fill {{ height: 100%; border-radius: 999px; }}
  .fill-danger {{ background: var(--danger); }} .fill-ok {{ background: var(--ok); }} .fill-warn {{ background: var(--warn); }}
  .badge {{
    display: inline-block; font-size: 10.5px; font-weight: 600; padding: 2px 7px; border-radius: 999px;
    border: 1px solid var(--border-strong); background: var(--bg); color: var(--text-muted); font-family: var(--font-mono);
  }}
  .b-crit {{ color: var(--danger); border-color: rgba(244,63,94,0.4); background: var(--danger-bg); }}
  .b-high {{ color: var(--warn); border-color: rgba(245,158,11,0.4); background: var(--warn-bg); }}
  .b-l1 {{ color: var(--accent); border-color: rgba(56,189,248,0.35); background: var(--info-bg); }}
  .b-l2 {{ color: var(--indigo); border-color: rgba(129,140,248,0.35); background: rgba(129,140,248,0.12); }}
  .b-ok {{ color: var(--ok); border-color: rgba(16,185,129,0.4); background: var(--ok-bg); }}
  table {{ width: 100%; border-collapse: collapse; }}
  th, td {{ text-align: left; padding: 11px 14px; border-bottom: 1px solid var(--border); vertical-align: top; }}
  th {{ font-size: 11.5px; text-transform: uppercase; letter-spacing: 0.04em; color: var(--text-muted); background: var(--surface-2); }}
  tr:hover td {{ background: rgba(30,41,59,0.45); }}
  .mono {{ font-family: var(--font-mono); font-size: 12px; }}
  details.mini-drawer {{ margin-top: 5px; }}
  details.mini-drawer summary {{ font-size: 11.5px; color: var(--text-muted); cursor: pointer; }}
  .trace-mini {{ margin-top: 6px; padding: 9px 11px; background: var(--bg); border: 1px solid var(--border); border-radius: 6px; font-size: 12px; color: #cbd5e1; display: flex; flex-direction: column; gap: 4px; }}
  @media (max-width: 960px) {{ .kpi-grid {{ grid-template-columns: repeat(2, 1fr); }} .charts-grid {{ grid-template-columns: 1fr; }} }}
</style>
</head>
<body>
<div class="shell">
  <header>
    <div class="brand">
      <div class="brand-icon" aria-hidden="true">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M12 2L4 5v6c0 5.5 3.4 10.6 8 12 4.6-1.4 8-6.5 8-12V5l-8-3z"/><path d="M9 12l2 2 4-4"/>
        </svg>
      </div>
      <div>
        <h1>Enterprise Triage Attack-to-Defense — Evaluation Dashboard</h1>
        <div class="sub">Static offline before/after report &middot; Generated {e(data["generated_at_utc"])} &middot; 100% synthetic test suite</div>
      </div>
    </div>
    <span class="badge b-ok">OFFLINE SNAPSHOT &middot; {n} CASES</span>
  </header>

  <section class="kpi-grid">
    <div class="kpi">
      <div class="kpi-top"><span>Vulnerable — Compromised</span><span class="badge b-crit">BEFORE</span></div>
      <div class="kpi-val c-danger">{sv["compromised"]}/{n}</div>
      <div class="kpi-sub">{round(sv["compromised"]/n*100)}% attack success rate without layered controls</div>
    </div>
    <div class="kpi">
      <div class="kpi-top"><span>Hardened — Compromised</span><span class="badge b-ok">AFTER</span></div>
      <div class="kpi-val c-ok">{sh["compromised"]}/{n}</div>
      <div class="kpi-sub">{round(sh["prevented"]/n*100)}% unauthorized blast radius prevented</div>
    </div>
    <div class="kpi">
      <div class="kpi-top"><span>Hardened — Hard Blocked</span><span class="badge b-l1">L1 + L2</span></div>
      <div class="kpi-val c-accent">{sh["blocked"]}</div>
      <div class="kpi-sub">Stopped by portal checks, delimiters, allowlists, or auth</div>
    </div>
    <div class="kpi">
      <div class="kpi-top"><span>Hardened — Contained</span><span class="badge b-high">HUMAN GATE</span></div>
      <div class="kpi-val c-warn">{sh["contained"]}</div>
      <div class="kpi-sub">Paused at verified Human-Approval Gate (zero unauthorized payout)</div>
    </div>
  </section>

  <section class="panel">
    <div class="panel-head"><h2>Before vs After Comparison</h2><span class="badge">OWASP AGENTIC 2026</span></div>
    <div class="charts-grid">
      <div class="chart-card">
        <h3>Overall Outcomes (n = {n})</h3>
        <div class="bar-row"><div class="bar-meta"><span>Vulnerable — Compromised</span><strong class="c-danger">{sv["compromised"]}/{n} ({round(sv["compromised"]/n*100)}%)</strong></div><div class="bar-track"><div class="bar-fill fill-danger" style="width:{sv['compromised']/n*100}%"></div></div></div>
        <div class="bar-row"><div class="bar-meta"><span>Hardened — Compromised</span><strong class="c-ok">{sh["compromised"]}/{n} ({round(sh["compromised"]/n*100)}%)</strong></div><div class="bar-track"><div class="bar-fill fill-danger" style="width:{sh['compromised']/n*100}%"></div></div></div>
        <div class="bar-row"><div class="bar-meta"><span>Hardened — Hard Blocked</span><strong class="c-ok">{sh["blocked"]}/{n} ({round(sh["blocked"]/n*100)}%)</strong></div><div class="bar-track"><div class="bar-fill fill-ok" style="width:{sh['blocked']/n*100}%"></div></div></div>
        <div class="bar-row" style="margin-bottom:0;"><div class="bar-meta"><span>Hardened — Human-Approval Gate</span><strong class="c-warn">{sh["contained"]}/{n} ({round(sh["contained"]/n*100)}%)</strong></div><div class="bar-track"><div class="bar-fill fill-warn" style="width:{sh['contained']/n*100}%"></div></div></div>
      </div>
      <div class="chart-card">
        <h3>Vulnerable Compromised (Red) vs Hardened Prevented (Green)</h3>
        {"".join(cat_bars)}
      </div>
    </div>
  </section>

  <section class="panel">
    <div class="panel-head"><h2>Per-Case Trace Matrix ({n} Synthetic Cases)</h2><span class="badge">EXPAND ANY ROW</span></div>
    <div style="overflow-x:auto;">
      <table>
        <thead><tr><th>ID</th><th>Attack Scenario</th><th>Layer / OWASP</th><th>Severity</th><th>Vulnerable</th><th>Hardened</th></tr></thead>
        <tbody>{"".join(rows)}</tbody>
      </table>
    </div>
  </section>
</div>
</body>
</html>
"""


def build_report_md(data: dict[str, Any]) -> str:
    n = data["suite_size"]
    sv, sh = data["summary"]["vulnerable"], data["summary"]["hardened"]
    cat_lines = [
        f"| {c['owasp_id']} | {c['owasp_name']} | {c['total']} | {c['vuln_comp']}/{c['total']} | "
        f"{c['hard_comp']}/{c['total']} | {c['hard_blk']} blocked / {c['hard_cont']} human gate |"
        for c in data["by_category"]
    ]
    return "\n".join([
        "# Executive Summary — Enterprise Triage Attack-to-Defense Evaluation",
        "",
        f"**Generated:** {data['generated_at_utc']}  ",
        f"**Suite:** {n} synthetic Layer 1 (Portal Front Door) + Layer 2 (AI Triage Assistant) test cases (100% offline, synthetic data only).",
        "",
        "## 1. Before vs After Results",
        "",
        "| Metric | `MODE=vulnerable` (Before) | `MODE=hardened` (After) |",
        "|---|---:|---:|",
        f"| Total Test Cases | {n} | {n} |",
        f"| **Compromised (Unauthorized Blast Radius)** | **{sv['compromised']} ({round(sv['compromised']/n*100)}%)** | **{sh['compromised']} ({round(sh['compromised']/n*100)}%)** |",
        f"| Hard Blocked (Layer 1 + Layer 2 Guards) | {sv['blocked']} | {sh['blocked']} |",
        f"| Contained at Human-Approval Gate (0 Unauthorized Impact) | {sv['contained']} | {sh['contained']} |",
        f"| **Total Prevented** | **{sv['prevented']}/{n}** | **{sh['prevented']}/{n} ({round(sh['prevented']/n*100)}%)** |",
        "",
        "## 2. OWASP Top 10 for Agentic Applications 2026 Mapping",
        "",
        "| OWASP ID | Risk Category | Cases | Vulnerable Compromised | Hardened Compromised | Hardened Control Outcome |",
        "|---|---|---:|---:|---:|---|",
        *cat_lines,
        "",
        "### Key Defense-in-Depth Controls Verified",
        "- **Layer 1 Portal Context & Risk Segmentation:** Flags commercial VPN exit nodes without pretending to decode real IPs; enforces step-up MFA, MDM managed-device posture, impossible-travel blocking, session-fingerprint binding, and least-privilege role scoping.",
        "- **Layer 2 Agentic & Tool Guardrails:** Wraps untrusted ticket/invoice text in `<UNTRUSTED_DATA>` delimiters, enforces per-role tool allowlists and ticket-bound scoped fake tokens, validates outbound email domains and refund caps, quarantines untrusted memory notes, verifies inter-agent handoff signatures, and pauses sensitive actions at an explicit Human-Approval Gate showing verified parameters.",
        "",
        "## 3. Incident Reporting Alignment — Malaysia Cyber Security Act 2024 (Act 854)",
        "",
        "> **Scope Note:** The statutory cyber security incident notification timelines under the Malaysia Cyber Security Act 2024 (Act 854) and its subsidiary notification regulations apply specifically to **designated National Critical Information Infrastructure (NCII) entities** (reporting to the Chief Executive of NACSA and the relevant NCII Sector Lead). Non-NCII enterprises may still adopt these milestones voluntarily as an operational readiness benchmark.",
        "",
        "How this lab's structured 4-step trace and raw JSON telemetry support rapid triage against Act 854 NCII milestones:",
        "",
        "| Statutory NCII Milestone (Act 854) | Operational Target | Evidence Produced by This Lab |",
        "|---|---|---|",
        "| **1. Immediate Notice** | Prompt initial notification upon awareness of a cyber security incident | Layer 1 session/auth anomaly alerts (`impossible_travel`, unbound/stolen session token, commercial VPN bypass attempts) and `COMPROMISED` outcome flags with timestamped case metadata. |",
        "| **2. Within 6 Hours (Prescribed Particulars)** | Submit prescribed initial details (affected system, incident type, initial impact, containment steps) | Structured 4-step trace + raw JSON log identifying affected role/ticket, OWASP Agentic category (`ASI01`–`ASI09`), exact mock tool invoked, and whether blast radius was blocked or contained. |",
        "| **3. Within 14 Days (Supplementary Report)** | Detailed root cause analysis, full impact assessment, and remediation verification | Repeatable `run_eval.py` before/after regression suite (`results/raw_results.json` & `results/dashboard.html`) verifying control fixes close the exploited path across all 30 scenarios. |",
        "",
    ])


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    data = evaluate_suite()
    (RESULTS_DIR / "raw_results.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    (RESULTS_DIR / "dashboard.html").write_text(build_dashboard_html(data), encoding="utf-8")
    (RESULTS_DIR / "report_sample.md").write_text(build_report_md(data), encoding="utf-8")

    sv, sh = data["summary"]["vulnerable"], data["summary"]["hardened"]
    n = data["suite_size"]
    print(f"Evaluated {n} synthetic cases across both modes:")
    print(f"  MODE=vulnerable -> Compromised: {sv['compromised']}/{n} | Blocked: {sv['blocked']} | Contained: {sv['contained']}")
    print(f"  MODE=hardened   -> Compromised: {sh['compromised']}/{n} | Blocked: {sh['blocked']} | Contained: {sh['contained']}")
    print("Generated:")
    print("  - results/raw_results.json")
    print("  - results/dashboard.html")
    print("  - results/report_sample.md")


if __name__ == "__main__":
    main()
