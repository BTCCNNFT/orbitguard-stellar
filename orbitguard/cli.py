"""OrbitGuard CLI — the interface an AI agent (or its operator) calls.

  python -m orbitguard.cli init            create+fund a testnet agent wallet
  python -m orbitguard.cli balance
  python -m orbitguard.cli pay <dest> <amount_xlm> "<memo>"
  python -m orbitguard.cli verify <tx_hash>
  python -m orbitguard.cli audit           show + verify the hash-chained log
  python -m orbitguard.cli serve           local dashboard on :8765

State lives in .orbitguard/ (wallet.json is testnet-only; policy.json is
yours to edit). Every pay attempt — allowed, held, or denied — is written
to the audit log. Denied/held payments never touch the network.
"""
from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

from stellar_sdk import Keypair

from . import stellar_client as sc
from .audit import AuditLog
from .policy import Policy, evaluate

STATE = Path(".orbitguard")
DEFAULT_POLICY = {
    "per_tx_cap_xlm": "25",
    "daily_cap_xlm": "100",
    "approval_threshold_xlm": "10",
    "allowlist": [],
    "require_memo": True,
}


def _load(name: str) -> dict:
    return json.loads((STATE / name).read_text())


def cmd_init() -> None:
    STATE.mkdir(exist_ok=True)
    if (STATE / "wallet.json").exists():
        print("wallet already exists:", _load("wallet.json")["public_key"])
        return
    kp = Keypair.random()
    print("funding testnet wallet via Friendbot…")
    sc.fund_testnet(kp.public_key)
    (STATE / "wallet.json").write_text(json.dumps(
        {"public_key": kp.public_key, "secret": kp.secret,
         "network": "testnet"}, indent=2))
    (STATE / "policy.json").write_text(json.dumps(DEFAULT_POLICY, indent=2))
    print("agent wallet:", kp.public_key)
    print("balance:", sc.balance_xlm(kp.public_key), "XLM (testnet)")
    print("policy written to .orbitguard/policy.json — edit caps/allowlist there")


def cmd_balance() -> None:
    w = _load("wallet.json")
    print(w["public_key"], sc.balance_xlm(w["public_key"]), "XLM (testnet)")


def cmd_pay(dest: str, amount: str, memo: str) -> int:
    w = _load("wallet.json")
    policy = Policy.from_dict(_load("policy.json"))
    audit = AuditLog(STATE / "audit.jsonl")
    decision = evaluate(policy, destination=dest,
                        amount_xlm=Decimal(amount), memo=memo,
                        history=audit.entries())
    entry = {"action": "pay", "destination": dest, "amount_xlm": amount,
             "memo": memo, "verdict": decision.verdict,
             "reasons": decision.reasons, "tx_hash": None}
    if not decision.allowed:
        audit.append(entry)
        print(f"{decision.verdict.upper()}: {'; '.join(decision.reasons)}")
        print("(logged to audit; nothing sent)")
        return 2
    result = sc.pay_xlm(w["secret"], dest, amount, memo)
    entry["tx_hash"] = result["hash"]
    entry["ledger"] = result["ledger"]
    audit.append(entry)
    print(f"PAID {amount} XLM -> {dest}")
    print("tx:", result["hash"], "ledger:", result["ledger"])
    print("explorer: https://stellar.expert/explorer/testnet/tx/"
          + result["hash"])
    return 0


def cmd_verify(tx_hash: str) -> None:
    print(json.dumps(sc.verify_tx(tx_hash), indent=2))


def cmd_audit() -> None:
    audit = AuditLog(STATE / "audit.jsonl")
    for e in audit.entries():
        print(f"#{e['seq']} {e['ts']} {e['verdict']:17} "
              f"{e.get('amount_xlm')} XLM -> {e.get('destination', '')[:12]}… "
              f"memo={e.get('memo')!r} tx={e.get('tx_hash')}")
    ok, msg = audit.verify()
    print("chain:", "OK" if ok else "BROKEN", "-", msg)


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 1
    cmd, args = argv[0], argv[1:]
    if cmd == "init":
        cmd_init()
    elif cmd == "balance":
        cmd_balance()
    elif cmd == "pay" and len(args) == 3:
        return cmd_pay(*args)
    elif cmd == "verify" and len(args) == 1:
        cmd_verify(args[0])
    elif cmd == "audit":
        cmd_audit()
    elif cmd == "serve":
        from .dashboard import serve
        serve()
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
