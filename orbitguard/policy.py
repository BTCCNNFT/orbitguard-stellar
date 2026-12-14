"""Spending policy engine. Pure logic, no network — fully unit-testable.

An AI agent should never hold an unrestricted wallet. OrbitGuard puts a
policy between the agent's intent ("pay 5 XLM to X for Y") and the Stellar
transaction: per-transaction cap, rolling daily cap, destination allowlist,
mandatory memo (so every payment is self-describing on-chain), and a
human-approval threshold above which the payment is held, not sent.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal


@dataclass
class Policy:
    per_tx_cap_xlm: Decimal = Decimal("25")
    daily_cap_xlm: Decimal = Decimal("100")
    approval_threshold_xlm: Decimal = Decimal("10")
    allowlist: set[str] = field(default_factory=set)  # empty = any destination
    require_memo: bool = True
    max_memo_len: int = 28  # Stellar text memo limit (bytes)

    @classmethod
    def from_dict(cls, d: dict) -> "Policy":
        return cls(
            per_tx_cap_xlm=Decimal(str(d.get("per_tx_cap_xlm", "25"))),
            daily_cap_xlm=Decimal(str(d.get("daily_cap_xlm", "100"))),
            approval_threshold_xlm=Decimal(str(d.get("approval_threshold_xlm", "10"))),
            allowlist=set(d.get("allowlist", [])),
            require_memo=bool(d.get("require_memo", True)),
        )


@dataclass
class Decision:
    verdict: str  # "allow" | "hold_for_approval" | "deny"
    reasons: list[str]

    @property
    def allowed(self) -> bool:
        return self.verdict == "allow"


def evaluate(policy: Policy, *, destination: str, amount_xlm: Decimal,
             memo: str | None, history: list[dict],
             now: datetime | None = None) -> Decision:
    """history: past audit entries with keys amount_xlm, ts (ISO), verdict."""
    now = now or datetime.now(timezone.utc)
    reasons: list[str] = []

    if amount_xlm <= 0:
        return Decision("deny", ["amount must be positive"])
    if not destination or len(destination) != 56 or not destination.startswith("G"):
        return Decision("deny", ["destination is not a valid Stellar public key"])
    if policy.allowlist and destination not in policy.allowlist:
        return Decision("deny", ["destination not on allowlist"])
    if policy.require_memo and not (memo and memo.strip()):
        return Decision("deny", ["memo is required by policy"])
    if memo and len(memo.encode()) > policy.max_memo_len:
        return Decision("deny", [f"memo exceeds {policy.max_memo_len} bytes"])
    if amount_xlm > policy.per_tx_cap_xlm:
        return Decision("deny", [
            f"{amount_xlm} XLM exceeds per-transaction cap {policy.per_tx_cap_xlm} XLM"])

    since = now - timedelta(hours=24)
    spent = Decimal("0")
    for h in history:
        if h.get("verdict") != "allow" or not h.get("tx_hash"):
            continue
        ts = datetime.fromisoformat(h["ts"])
        if ts >= since:
            spent += Decimal(str(h["amount_xlm"]))
    if spent + amount_xlm > policy.daily_cap_xlm:
        return Decision("deny", [
            f"rolling 24h spend {spent} + {amount_xlm} XLM exceeds daily cap "
            f"{policy.daily_cap_xlm} XLM"])

    if amount_xlm > policy.approval_threshold_xlm:
        reasons.append(
            f"{amount_xlm} XLM is above approval threshold "
            f"{policy.approval_threshold_xlm} XLM — held for a human")
        return Decision("hold_for_approval", reasons)

    reasons.append(f"within caps (24h spent {spent}/{policy.daily_cap_xlm} XLM)")
    return Decision("allow", reasons)
