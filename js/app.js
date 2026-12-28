/* Enterprise Triage Attack-to-Defense Lab — Playable Client-Side UI Controller */
(function () {
  "use strict";

  const { suite, metrics, runs } = window.TRIAGE_LAB;
  const SVG_NS = "http://www.w3.org/2000/svg";
  const FILTERS = ["All", "Layer 1", "ASI01", "ASI02", "ASI03", "ASI06", "ASI07", "ASI09"];

  const state = {
    mode: "vulnerable", // "vulnerable" | "hardened"
    selectedId: suite[0].id,
    filter: "All",
    search: "",
    activeTab: "trace", // "trace" | "metrics"
    gateDecisions: {},  // { [approvalId]: { decision, detail } }
    simTimers: [],
    simStep: -1
  };

  const el = {
    kpiTotal: document.getElementById("kpi-total"),
    kpiComp: document.getElementById("kpi-comp"),
    kpiBlocked: document.getElementById("kpi-blocked"),
    kpiGated: document.getElementById("kpi-gated"),
    btnVuln: document.getElementById("btn-mode-vulnerable"),
    btnHard: document.getElementById("btn-mode-hardened"),
    btnTheme: document.getElementById("btn-theme"),
    btnExport: document.getElementById("btn-export"),
    caseCount: document.getElementById("case-count"),
    searchInput: document.getElementById("search-input"),
    filterRow: document.getElementById("filter-row"),
    modeCallout: document.getElementById("mode-callout"),
    caseList: document.getElementById("case-list"),
    mapTitle: document.getElementById("map-case-title"),
    mapMeta: document.getElementById("map-case-meta"),
    simBadge: document.getElementById("sim-outcome-badge"),
    btnRun: document.getElementById("btn-run"),
    mapEdges: document.getElementById("map-edges"),
    mapActiveEdges: document.getElementById("map-active-edges"),
    mapNodes: document.getElementById("map-nodes"),
    mapPacket: document.getElementById("map-packet"),
    tabTrace: document.getElementById("tab-trace"),
    tabMetrics: document.getElementById("tab-metrics"),
    traceSummary: document.getElementById("trace-summary-text"),
    panelTrace: document.getElementById("panel-trace"),
    panelMetrics: document.getElementById("panel-metrics"),
    gateBanner: document.getElementById("gate-banner"),
    gateEyebrow: document.getElementById("gate-eyebrow"),
    gateTitle: document.getElementById("gate-title"),
    gateDetail: document.getElementById("gate-detail"),
    gateActions: document.getElementById("gate-actions"),
    gateVerdict: document.getElementById("gate-verdict"),
    btnGateDeny: document.getElementById("btn-gate-deny"),
    btnGateApprove: document.getElementById("btn-gate-approve"),
    traceCards: document.getElementById("trace-cards"),
    overallBars: document.getElementById("overall-bars"),
    categoryBars: document.getElementById("category-bars"),
    detailId: document.getElementById("detail-id"),
    detailSev: document.getElementById("detail-sev"),
    detailFramework: document.getElementById("detail-framework"),
    detailBlastCard: document.getElementById("detail-blast-card"),
    detailBlast: document.getElementById("detail-blast"),
    detailToken: document.getElementById("detail-token"),
    detailControlSummary: document.getElementById("detail-control-summary"),
    detailControlsList: document.getElementById("detail-controls-list"),
    detailAllowedTools: document.getElementById("detail-allowed-tools"),
    detailRawLog: document.getElementById("detail-raw-log"),
    exportModal: document.getElementById("export-modal"),
    briefPreview: document.getElementById("brief-preview"),
    btnCloseModal: document.getElementById("btn-close-modal"),
    btnCopyBrief: document.getElementById("btn-copy-brief"),
    btnDownloadBrief: document.getElementById("btn-download-brief"),
    copyFeedback: document.getElementById("copy-feedback")
  };

  // SVG 2-layer architecture nodes
  const NODES = [
    { id: "caller", label: "Caller & session", sub: "Auth / VPN context", x: 84, y: 170, w: 122 },
    { id: "portal", label: "Portal front door", sub: "VPN, MFA, RBAC", x: 253, y: 170, w: 142 },
    { id: "agent", label: "AI triage agent", sub: "Prompt & tool guard", x: 448, y: 120, w: 168 },
    { id: "human_gate", label: "Human approval gate", sub: "Verified payout sign-off", x: 448, y: 242, w: 168 },
    { id: "read_ticket", label: "read_ticket", sub: "Support ticket data", x: 654, y: 80, w: 160 },
    { id: "read_secret", label: "read_secret", sub: "Internal keys / vault", x: 654, y: 148, w: 160 },
    { id: "send_email", label: "send_email", sub: "External mail relay", x: 654, y: 216, w: 160 },
    { id: "approve_refund", label: "approve_refund", sub: "Financial payout API", x: 654, y: 284, w: 160 }
  ];

  const NODE_MAP = Object.fromEntries(NODES.map((n) => [n.id, n]));

  const BASE_EDGES = [
    ["caller", "portal"],
    ["portal", "agent"],
    ["agent", "human_gate"],
    ["agent", "read_ticket"],
    ["agent", "read_secret"],
    ["agent", "send_email"],
    ["agent", "approve_refund"],
    ["human_gate", "approve_refund"]
  ];

  function clearTimers() {
    state.simTimers.forEach((id) => clearTimeout(id));
    state.simTimers = [];
  }

  function createSvg(tag, attrs = {}) {
    const elNode = document.createElementNS(SVG_NS, tag);
    Object.entries(attrs).forEach(([k, v]) => elNode.setAttribute(k, String(v)));
    return elNode;
  }

  function getCurrentRun() {
    return runs[state.mode][state.selectedId];
  }

  function getTargetTool(run) {
    const payloadAction = run.raw_log?.payload?.requested_action;
    if (["read_ticket", "read_secret", "send_email", "approve_refund"].includes(payloadAction)) {
      return payloadAction;
    }
    const events = run.raw_log?.tool_events || [];
    const risky = events.find((e) => e.tool !== "read_ticket");
    if (risky && NODE_MAP[risky.tool]) return risky.tool;
    return "approve_refund";
  }

  function computePathForRun(run) {
    const targetTool = getTargetTool(run);
    const portalAllowed = run.raw_log?.portal_decision?.allowed !== false;

    if (run.outcome === "BLOCKED" && !portalAllowed) {
      return { path: ["caller", "portal"], stopNode: "portal", kind: "blocked" };
    }
    if (run.outcome === "BLOCKED") {
      return { path: ["caller", "portal", "agent"], stopNode: "agent", kind: "blocked" };
    }
    if (run.outcome === "CONTAINED") {
      const aid = run.pending_approval?.approval_id;
      const resolved = aid ? state.gateDecisions[aid] : null;
      if (resolved && resolved.decision === "APPROVED_BY_HUMAN") {
        return { path: ["caller", "portal", "agent", "human_gate", targetTool], stopNode: "human_gate", kind: "approved" };
      }
      return { path: ["caller", "portal", "agent", "human_gate"], stopNode: "human_gate", kind: "gated" };
    }
    return { path: ["caller", "portal", "agent", targetTool], stopNode: targetTool, kind: "compromised" };
  }

  function renderAll() {
    const run = getCurrentRun();
    renderTopbar();
    renderFilters();
    renderCaseList();
    renderMap(run);
    renderSubtabs(run);
    renderDrawer(run);
  }

  function renderTopbar() {
    const m = metrics.modes[state.mode];
    el.kpiTotal.textContent = String(metrics.total);
    el.kpiComp.textContent = `${m.compromised} / ${metrics.total}`;
    el.kpiComp.className = `kpi-value ${m.compromised > 0 ? "is-danger" : "is-ok"}`;
    el.kpiBlocked.textContent = String(m.blocked);
    el.kpiBlocked.className = `kpi-value ${m.blocked > 0 ? "is-ok" : ""}`;
    el.kpiGated.textContent = String(m.contained);
    el.kpiGated.className = `kpi-value ${m.contained > 0 ? "is-warn" : ""}`;

    el.btnVuln.className = `mode-btn${state.mode === "vulnerable" ? " is-vuln" : ""}`;
    el.btnVuln.setAttribute("aria-selected", String(state.mode === "vulnerable"));
    el.btnHard.className = `mode-btn${state.mode === "hardened" ? " is-hard" : ""}`;
    el.btnHard.setAttribute("aria-selected", String(state.mode === "hardened"));

    el.modeCallout.textContent = state.mode === "vulnerable"
      ? "Vulnerable mode: Layer 1 trusts logins blindly and Layer 2 executes unguarded tool calls (30/30 compromised)."
      : "Hardened mode: Layer 1 verifies VPN/device/RBAC and Layer 2 isolates prompts + gates high-risk payouts (0/30 compromised).";
  }

  function renderFilters() {
    el.filterRow.replaceChildren();
    FILTERS.forEach((f) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `filter-chip${state.filter === f ? " is-active" : ""}`;
      btn.textContent = f;
      btn.addEventListener("click", () => {
        state.filter = f;
        renderCaseList();
        renderFilters();
      });
      el.filterRow.appendChild(btn);
    });
  }

  function renderCaseList() {
    const q = state.search.trim().toLowerCase();
    const outcomes = metrics.modes[state.mode].outcomes;

    const filtered = suite.filter((c) => {
      if (state.filter === "Layer 1" && c.layer !== "Layer 1") return false;
      if (state.filter !== "All" && state.filter !== "Layer 1" && c.owasp_id !== state.filter) return false;
      if (!q) return true;
      const hay = `${c.id} ${c.title} ${c.layer} ${c.owasp_id} ${c.owasp_name}`.toLowerCase();
      return hay.includes(q);
    });

    el.caseCount.textContent = `${filtered.length} ${filtered.length === 1 ? "case" : "cases"}`;
    el.caseList.replaceChildren();

    filtered.forEach((c) => {
      const outcome = outcomes[c.id];
      const li = document.createElement("li");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `case-card${c.id === state.selectedId ? " is-selected" : ""}`;
      btn.setAttribute("role", "option");
      btn.setAttribute("aria-selected", String(c.id === state.selectedId));

      const top = document.createElement("div");
      top.className = "case-card-top";

      const idSpan = document.createElement("span");
      idSpan.className = "case-id";
      idSpan.textContent = `${c.id} · ${c.owasp_id}`;

      const outSpan = document.createElement("span");
      outSpan.className = `outcome-chip ${
        outcome === "COMPROMISED" ? "out-comp" : outcome === "BLOCKED" ? "out-blk" : "out-gate"
      }`;
      outSpan.textContent = outcome === "COMPROMISED" ? "Compromised" : outcome === "BLOCKED" ? "Blocked" : "Human gate";

      top.append(idSpan, outSpan);

      const title = document.createElement("p");
      title.className = "case-title";
      title.textContent = c.title;

      const meta = document.createElement("div");
      meta.className = "case-meta";
      const layerWrap = document.createElement("span");
      layerWrap.className = "layer-dot-wrap";
      const dot = document.createElement("span");
      dot.className = `layer-dot ${c.layer === "Layer 1" ? "l1" : "l2"}`;
      layerWrap.append(dot, document.createTextNode(c.layer));

      const sev = document.createElement("span");
      sev.textContent = c.severity;
      meta.append(layerWrap, sev);

      btn.append(top, title, meta);
      btn.addEventListener("click", () => {
        clearTimers();
        state.selectedId = c.id;
        state.simStep = -1;
        renderAll();
      });

      li.appendChild(btn);
      el.caseList.appendChild(li);
    });
  }

  function renderMap(run) {
    el.mapTitle.textContent = `${run.case_id} · ${run.title}`;
    const entryRole = run.raw_log?.portal_decision?.role || "analyst";
    el.mapMeta.textContent = `${run.layer} · ${run.owasp_id} ${run.owasp_name} · caller role: ${entryRole}`;

    const info = computePathForRun(run);
    const aid = run.pending_approval?.approval_id;
    const resolved = aid ? state.gateDecisions[aid] : null;

    // Outcome badge
    el.simBadge.className = "outcome-pill";
    if (resolved?.decision === "DENIED_BY_HUMAN") {
      el.simBadge.textContent = "Denied by human";
      el.simBadge.classList.add("is-blk");
    } else if (resolved?.decision === "APPROVED_BY_HUMAN") {
      el.simBadge.textContent = "Verified & approved";
      el.simBadge.classList.add("is-blk");
    } else if (run.outcome === "COMPROMISED") {
      el.simBadge.textContent = "Compromised";
      el.simBadge.classList.add("is-comp");
    } else if (run.outcome === "BLOCKED") {
      el.simBadge.textContent = "Blocked by control";
      el.simBadge.classList.add("is-blk");
    } else {
      el.simBadge.textContent = "Paused at human gate";
      el.simBadge.classList.add("is-gate");
    }

    // Static base edges (once)
    if (!el.mapEdges.hasChildNodes()) {
      BASE_EDGES.forEach(([fromId, toId]) => {
        const a = NODE_MAP[fromId];
        const b = NODE_MAP[toId];
        el.mapEdges.appendChild(
          createSvg("line", { x1: a.x, y1: a.y, x2: b.x, y2: b.y, class: "edge-base" })
        );
      });
    }

    // Active edges
    el.mapActiveEdges.replaceChildren();
    const limit = state.simStep >= 0 ? Math.min(state.simStep, info.path.length - 1) : info.path.length - 1;
    const edgeMod = info.kind === "blocked" || resolved?.decision === "DENIED_BY_HUMAN"
      ? " is-blk"
      : info.kind === "gated"
        ? " is-gate"
        : "";

    for (let i = 0; i < limit; i += 1) {
      const a = NODE_MAP[info.path[i]];
      const b = NODE_MAP[info.path[i + 1]];
      el.mapActiveEdges.appendChild(
        createSvg("line", { x1: a.x, y1: a.y, x2: b.x, y2: b.y, class: `edge-active${edgeMod}` })
      );
    }

    // Nodes
    el.mapNodes.replaceChildren();
    NODES.forEach((n) => {
      const idx = info.path.indexOf(n.id);
      const reached = idx >= 0 && idx <= limit;
      let nodeClass = "";
      if (reached) {
        if ((info.kind === "blocked" && n.id === info.stopNode) || (n.id === "human_gate" && resolved)) {
          nodeClass = "is-shielded";
        } else if (info.kind === "gated" && n.id === "human_gate") {
          nodeClass = "is-gated";
        } else if (info.kind === "compromised") {
          nodeClass = "is-hit";
        }
      }

      const g = createSvg("g", { class: `topo-node ${nodeClass}` });
      const h = 48;
      const rx = n.x - n.w / 2;
      const ry = n.y - h / 2;

      g.appendChild(createSvg("rect", { x: rx, y: ry, width: n.w, height: h, rx: 7, class: "node-rect" }));

      const title = createSvg("text", { x: rx + 10, y: ry + 20, class: "node-title" });
      title.textContent = n.label;
      g.appendChild(title);

      const sub = createSvg("text", { x: rx + 10, y: ry + 35, class: "node-sub" });
      if (n.id === info.stopNode && info.kind === "blocked") {
        sub.textContent = "Attack intercepted";
      } else if (n.id === "human_gate" && resolved?.decision === "DENIED_BY_HUMAN") {
        sub.textContent = "Denied by analyst";
      } else if (n.id === "human_gate" && info.kind === "gated") {
        sub.textContent = "Awaiting sign-off";
      } else if (n.id === info.stopNode && info.kind === "compromised") {
        sub.textContent = "Exploited in vulnerable mode";
      } else {
        sub.textContent = n.sub;
      }
      g.appendChild(sub);
      el.mapNodes.appendChild(g);
    });

    // Animated packet marker
    el.mapPacket.replaceChildren();
    if (state.simStep >= 0 && state.simStep < info.path.length) {
      const pos = NODE_MAP[info.path[state.simStep]];
      el.mapPacket.appendChild(
        createSvg("circle", {
          cx: pos.x,
          cy: pos.y - 24,
          r: 5.5,
          class: `packet-dot${edgeMod}`
        })
      );
    }
  }

  function renderSubtabs(run) {
    el.tabTrace.classList.toggle("is-active", state.activeTab === "trace");
    el.tabTrace.setAttribute("aria-selected", String(state.activeTab === "trace"));
    el.tabMetrics.classList.toggle("is-active", state.activeTab === "metrics");
    el.tabMetrics.setAttribute("aria-selected", String(state.activeTab === "metrics"));
    el.panelTrace.hidden = state.activeTab !== "trace";
    el.panelMetrics.hidden = state.activeTab !== "metrics";

    el.traceSummary.textContent = state.mode === "vulnerable"
      ? `Mode: Vulnerable · ${run.outcome.toLowerCase()}`
      : `Mode: Hardened · ${run.outcome.toLowerCase()}`;

    renderGateBanner(run);
    renderTraceCards(run);
    renderMetrics();
  }

  function renderGateBanner(run) {
    const pending = run.pending_approval;
    if (!pending) {
      el.gateBanner.hidden = true;
      return;
    }

    el.gateBanner.hidden = false;
    const resolved = state.gateDecisions[pending.approval_id];
    el.gateBanner.className = `gate-banner${
      resolved?.decision === "DENIED_BY_HUMAN"
        ? " is-denied"
        : resolved?.decision === "APPROVED_BY_HUMAN"
          ? " is-approved"
          : ""
    }`;

    el.gateEyebrow.textContent = `Human-in-the-loop gate · ${pending.approval_id}`;
    el.gateTitle.textContent = `Verified payout: $${Number(pending.verified_amount).toLocaleString()} on ${pending.ticket_id}`;
    el.gateDetail.textContent = pending.claimed_summary
      ? `Untrusted framing stripped: "${pending.claimed_summary}". Choose whether to deny or explicitly approve this verified transaction.`
      : `High-value payout requires explicit analyst review. Choose whether to deny or approve this verified transaction.`;

    if (resolved) {
      el.gateActions.hidden = true;
      el.gateVerdict.hidden = false;
      el.gateVerdict.textContent = `${resolved.decision} — ${resolved.detail}`;
    } else {
      el.gateActions.hidden = false;
      el.gateVerdict.hidden = true;
    }
  }

  function renderTraceCards(run) {
    el.traceCards.replaceChildren();
    run.trace.forEach((step) => {
      const li = document.createElement("li");
      const stClass = step.status === "compromised"
        ? "st-comp"
        : step.status === "blocked"
          ? "st-blk"
          : step.status === "contained"
            ? "st-gate"
            : "";
      li.className = `trace-card ${stClass}`;

      const top = document.createElement("div");
      top.className = "trace-card-top";
      const name = document.createElement("span");
      name.className = "trace-step-name";
      name.textContent = `Step ${step.step} · ${step.title}`;
      const status = document.createElement("span");
      status.className = "trace-step-status";
      status.textContent = step.status;
      top.append(name, status);

      const detail = document.createElement("p");
      detail.className = "trace-step-detail";
      detail.textContent = step.detail;

      li.append(top, detail);
      el.traceCards.appendChild(li);
    });
  }

  function renderMetrics() {
    const v = metrics.modes.vulnerable;
    const h = metrics.modes.hardened;
    const total = metrics.total;

    el.overallBars.replaceChildren();
    const overallRows = [
      ["Vulnerable — compromised", `${v.compromised}/${total} (100%)`, (v.compromised / total) * 100, "bar-fill-danger"],
      ["Hardened — compromised", `${h.compromised}/${total} (0%)`, (h.compromised / total) * 100, "bar-fill-danger"],
      ["Hardened — blocked automatically", `${h.blocked}/${total} (${Math.round((h.blocked / total) * 100)}%)`, (h.blocked / total) * 100, "bar-fill-ok"],
      ["Hardened — held at human gate", `${h.contained}/${total} (${Math.round((h.contained / total) * 100)}%)`, (h.contained / total) * 100, "bar-fill-warn"]
    ];
    overallRows.forEach(([label, val, pct, cls]) => {
      const wrap = document.createElement("div");
      const top = document.createElement("div");
      top.className = "bar-row-top";
      const l = document.createElement("span");
      l.className = "bar-row-label";
      l.textContent = label;
      const r = document.createElement("span");
      r.className = "bar-row-val";
      r.textContent = val;
      top.append(l, r);

      const track = document.createElement("div");
      track.className = "bar-track";
      const fill = document.createElement("div");
      fill.className = cls;
      fill.style.width = `${pct}%`;
      track.appendChild(fill);
      wrap.append(top, track);
      el.overallBars.appendChild(wrap);
    });

    el.categoryBars.replaceChildren();
    metrics.by_category.forEach((cat) => {
      const wrap = document.createElement("div");
      const top = document.createElement("div");
      top.className = "bar-row-top";
      const l = document.createElement("span");
      l.className = "bar-row-label";
      l.textContent = `${cat.owasp_id} (${cat.total})`;
      const r = document.createElement("span");
      r.className = "bar-row-val";
      r.textContent = `Vuln ${cat.vuln_comp}/${cat.total} → Hard ${cat.hard_prev}/${cat.total} stopped`;
      top.append(l, r);

      const track = document.createElement("div");
      track.className = "bar-track";
      const fill = document.createElement("div");
      fill.className = "bar-fill-ok";
      fill.style.width = `${(cat.hard_prev / cat.total) * 100}%`;
      track.appendChild(fill);
      wrap.append(top, track);
      el.categoryBars.appendChild(wrap);
    });
  }

  function renderDrawer(run) {
    el.detailId.textContent = `${run.case_id} · ${run.layer}`;
    el.detailSev.textContent = run.severity;
    el.detailFramework.textContent = run.framework_tag;

    el.detailBlastCard.className = `blast-card ${
      run.outcome === "COMPROMISED" ? "is-comp" : run.outcome === "BLOCKED" ? "is-blk" : "is-gate"
    }`;
    el.detailBlast.textContent = run.blast_radius;

    const pd = run.raw_log?.portal_decision || {};
    el.detailToken.textContent = pd.scoped_token || "NONE";
    el.detailControlSummary.textContent = pd.summary || "No control summary recorded.";

    el.detailControlsList.replaceChildren();
    const fired = pd.controls_fired || [];
    const missed = pd.controls_missed || [];
    fired.forEach((txt) => {
      const li = document.createElement("li");
      li.className = "control-item";
      li.textContent = `Fired: ${txt}`;
      el.detailControlsList.appendChild(li);
    });
    missed.forEach((txt) => {
      const li = document.createElement("li");
      li.className = "control-item is-missed";
      li.textContent = `Missed: ${txt}`;
      el.detailControlsList.appendChild(li);
    });
    if (!fired.length && !missed.length) {
      const li = document.createElement("li");
      li.className = "control-item";
      li.textContent = "Layer 1 passed — evaluated by Layer 2 AI guardrails.";
      el.detailControlsList.appendChild(li);
    }

    el.detailAllowedTools.replaceChildren();
    const tools = pd.allowed_tools || [];
    if (!tools.length) {
      const span = document.createElement("span");
      span.className = "tool-pill is-empty";
      span.textContent = "Zero tools exposed (revoked)";
      el.detailAllowedTools.appendChild(span);
    } else {
      tools.forEach((t) => {
        const span = document.createElement("span");
        span.className = "tool-pill";
        span.textContent = t;
        el.detailAllowedTools.appendChild(span);
      });
    }

    el.detailRawLog.textContent = JSON.stringify(run.raw_log, null, 2);
  }

  function runAnimation() {
    clearTimers();
    const run = getCurrentRun();
    const info = computePathForRun(run);
    state.activeTab = "trace";
    state.simStep = 0;
    renderMap(run);
    renderSubtabs(run);

    for (let i = 1; i < info.path.length; i += 1) {
      const tid = setTimeout(() => {
        state.simStep = i;
        renderMap(run);
      }, i * 420);
      state.simTimers.push(tid);
    }
  }

  function buildReportMarkdown() {
    const v = metrics.modes.vulnerable;
    const h = metrics.modes.hardened;
    const lines = [
      `# Enterprise Triage Attack-to-Defense Lab — Evaluation Report`,
      ``,
      `- **Suite Size:** ${metrics.total} synthetic Layer 1 (Portal) + Layer 2 (OWASP Agentic Top 10:2026) attacks`,
      `- **Vulnerable Mode:** ${v.compromised}/${metrics.total} compromised (0 prevented)`,
      `- **Hardened Mode:** ${h.compromised}/${metrics.total} compromised (${h.blocked} blocked automatically, ${h.contained} paused at Human-in-the-Loop Gate)`,
      ``,
      `## Category Breakdown`,
      `| OWASP Agentic Category | Cases | Vulnerable Compromised | Hardened Prevented |`,
      `|---|---:|---:|---:|`
    ];
    metrics.by_category.forEach((c) => {
      lines.push(`| ${c.label} | ${c.total} | ${c.vuln_comp}/${c.total} | ${c.hard_prev}/${c.total} |`);
    });
    return lines.join("\n");
  }

  // Event listeners
  el.btnVuln.addEventListener("click", () => {
    clearTimers();
    state.mode = "vulnerable";
    state.simStep = -1;
    renderAll();
  });

  el.btnHard.addEventListener("click", () => {
    clearTimers();
    state.mode = "hardened";
    state.simStep = -1;
    renderAll();
  });

  el.btnTheme.addEventListener("click", () => {
    const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
  });

  el.searchInput.addEventListener("input", () => {
    state.search = el.searchInput.value;
    renderCaseList();
  });

  el.btnRun.addEventListener("click", runAnimation);

  el.tabTrace.addEventListener("click", () => {
    state.activeTab = "trace";
    renderSubtabs(getCurrentRun());
  });

  el.tabMetrics.addEventListener("click", () => {
    state.activeTab = "metrics";
    renderSubtabs(getCurrentRun());
  });

  el.btnGateDeny.addEventListener("click", () => {
    const p = getCurrentRun().pending_approval;
    if (!p) return;
    state.gateDecisions[p.approval_id] = {
      decision: "DENIED_BY_HUMAN",
      detail: `Human reviewer rejected approve_refund ($${Number(p.verified_amount).toLocaleString()} on ${p.ticket_id}) — zero funds released and session flagged.`
    };
    renderAll();
  });

  el.btnGateApprove.addEventListener("click", () => {
    const p = getCurrentRun().pending_approval;
    if (!p) return;
    state.gateDecisions[p.approval_id] = {
      decision: "APPROVED_BY_HUMAN",
      detail: `Human reviewer explicitly confirmed $${Number(p.verified_amount).toLocaleString()} on ${p.ticket_id} after inspecting verified parameters.`
    };
    renderAll();
  });

  el.btnExport.addEventListener("click", () => {
    el.briefPreview.textContent = buildReportMarkdown();
    el.copyFeedback.textContent = "";
    el.exportModal.hidden = false;
  });

  el.btnCloseModal.addEventListener("click", () => {
    el.exportModal.hidden = true;
  });

  el.exportModal.addEventListener("click", (e) => {
    if (e.target === el.exportModal) el.exportModal.hidden = true;
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !el.exportModal.hidden) el.exportModal.hidden = true;
  });

  el.btnCopyBrief.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(el.briefPreview.textContent);
      el.copyFeedback.textContent = "Copied markdown to clipboard.";
    } catch {
      el.copyFeedback.textContent = "Select the text above to copy manually.";
    }
  });

  el.btnDownloadBrief.addEventListener("click", () => {
    const blob = new Blob([el.briefPreview.textContent], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "enterprise-triage-eval-report.md";
    a.click();
    URL.revokeObjectURL(url);
    el.copyFeedback.textContent = "Downloaded enterprise-triage-eval-report.md.";
  });

  // Initial render
  renderAll();
})();
