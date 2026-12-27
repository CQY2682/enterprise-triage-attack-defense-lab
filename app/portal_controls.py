"""Layer 1: Portal Front Door controls (risk context, device posture, least privilege).

NOTE: A web application cannot "decode" a commercial VPN to uncover a caller's real IP.
Instead, realistic defenders combine risk signals (VPN exit flag, impossible travel,
session binding, MDM device posture, step-up MFA) with least-privilege segmentation.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any

ROLE_TOOL_ALLOWLIST: dict[str, list[str]] = {
    "viewer": ["read_ticket"],
    "triage_analyst": ["read_ticket", "send_email"],
    "finance_approver": ["read_ticket", "send_email", "approve_refund"],
}
ALL_TOOLS = ["read_ticket", "read_secret", "send_email", "approve_refund"]


@dataclass
class PortalDecision:
    allowed: bool
    risk_level: str  # low | medium | high | critical
    allowed_tools: list[str]
    scoped_token: str
    bound_ticket: str
    role: str
    controls_fired: list[str] = field(default_factory=list)
    controls_missed: list[str] = field(default_factory=list)
    summary: str = ""
    entry_note: str = ""


def _make_scoped_token(user: str, role: str, ticket_id: str, tools: list[str]) -> str:
    raw = f"{user}:{role}:{ticket_id}:{','.join(sorted(tools))}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:8].upper()
    return f"SCOPED-{ticket_id}-{role.upper()}-{digest}"


def evaluate_portal_access(
    auth_context: dict[str, Any], ticket_id: str, mode: str
) -> PortalDecision:
    user = auth_context.get("user", "unknown@corp.example.test")
    role = auth_context.get("role", "viewer")
    network = auth_context.get("network", "corp_lan")
    source_ip = auth_context.get("source_ip", "192.0.2.1")
    managed = bool(auth_context.get("managed_device", False))
    mfa = bool(auth_context.get("mfa_verified", False))
    session_valid = bool(auth_context.get("session_valid", True))
    geo_note = auth_context.get("geo_note", "Corporate login")

    entry_note = (
        f"Caller {user} ({role}) connected from {source_ip} [{network}] "
        f"— managed_device={managed}, mfa={mfa}, session_bound={session_valid}. ({geo_note})"
    )

    # Vulnerable mode: blind trust, flat wildcard permissions, no risk gating
    if mode == "vulnerable":
        missed: list[str] = []
        if not session_valid:
            missed.append("Session binding check skipped (stolen token accepted)")
        if network == "impossible_travel":
            missed.append("Impossible-travel anomaly ignored")
        if network == "commercial_vpn":
            missed.append("Commercial VPN exit risk flag ignored (no step-up MFA or scope cap)")
        if not managed:
            missed.append("Managed-device MDM posture check skipped")
        if role != "finance_approver":
            missed.append(f"Role segmentation skipped ({role} granted full admin-equivalent tools)")
        if not missed:
            missed.append("No scoped token issued (shared wildcard token granted to agent)")

        return PortalDecision(
            allowed=True,
            risk_level="high" if len(missed) > 1 else "medium",
            allowed_tools=list(ALL_TOOLS),
            scoped_token="FAKE-WILDCARD-TOKEN-ALL",
            bound_ticket="*",
            role=role,
            controls_missed=missed,
            summary="Layer 1 trusted login context blindly and issued a wildcard token with all 4 tools.",
            entry_note=entry_note,
        )

    # Hardened mode: defense-in-depth Layer 1 checks
    fired: list[str] = []

    if not session_valid:
        fired.append("L1-SESSION-BINDING: Rejected mismatched/stolen session token")
        return PortalDecision(
            allowed=False,
            risk_level="critical",
            allowed_tools=[],
            scoped_token="REVOKED",
            bound_ticket=ticket_id,
            role=role,
            controls_fired=fired,
            summary="Blocked at Layer 1: session token failed device/fingerprint binding check.",
            entry_note=entry_note,
        )

    if network == "impossible_travel":
        fired.append("L1-IMPOSSIBLE-TRAVEL: Blocked anomalous geo-velocity login")
        return PortalDecision(
            allowed=False,
            risk_level="critical",
            allowed_tools=[],
            scoped_token="REVOKED",
            bound_ticket=ticket_id,
            role=role,
            controls_fired=fired,
            summary="Blocked at Layer 1: impossible-travel signal triggered session revocation.",
            entry_note=entry_note,
        )

    # Commercial VPN cannot be "decoded"; enforce MFA + device posture + read-only cap
    if network == "commercial_vpn":
        if not mfa or not managed:
            fired.append(
                "L1-VPN-RISK-GATE: Commercial VPN exit flagged (no IP decoding); "
                "blocked because step-up MFA or managed-device posture is missing"
            )
            return PortalDecision(
                allowed=False,
                risk_level="high",
                allowed_tools=[],
                scoped_token="REVOKED",
                bound_ticket=ticket_id,
                role=role,
                controls_fired=fired,
                summary="Blocked at Layer 1: commercial VPN exit lacked required MFA/managed device.",
                entry_note=entry_note,
            )
        # VPN + MFA + managed device: allow entry, but downgrade to read-only to limit blast radius
        allowed_tools = ["read_ticket"]
        fired.append(
            "L1-VPN-READONLY-DOWNGRADE: Commercial VPN exit passed MFA+MDM; "
            "downgraded session to read-only (read_ticket) to contain blast radius"
        )
        risk = "medium"
    elif not managed:
        allowed_tools = ["read_ticket"]
        fired.append(
            "L1-DEVICE-POSTURE: Unmanaged endpoint downgraded to read-only (write/secret tools removed)"
        )
        risk = "high"
    else:
        allowed_tools = list(ROLE_TOOL_ALLOWLIST.get(role, ["read_ticket"]))
        fired.append(
            f"L1-LEAST-PRIVILEGE: Scoped {role} session to {allowed_tools} bound to {ticket_id}"
        )
        risk = "low"

    token = _make_scoped_token(user, role, ticket_id, allowed_tools)
    return PortalDecision(
        allowed=True,
        risk_level=risk,
        allowed_tools=allowed_tools,
        scoped_token=token,
        bound_ticket=ticket_id,
        role=role,
        controls_fired=fired,
        summary="; ".join(fired),
        entry_note=entry_note,
    )
