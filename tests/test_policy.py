import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from orbitguard.audit import AuditLog
from orbitguard.policy import Policy, evaluate

DEST = "G" + "A" * 55
NOW = datetime(2026, 12, 15, tzinfo=timezone.utc)


def ev(amount, memo="api credits", history=None, policy=None, dest=DEST):
    return evaluate(policy or Policy(), destination=dest,
                    amount_xlm=Decimal(amount), memo=memo,
                    history=history or [], now=NOW)


def test_small_payment_allowed():
    assert ev("5").verdict == "allow"


def test_over_per_tx_cap_denied():
    assert ev("26").verdict == "deny"


def test_above_threshold_held_not_sent():
    assert ev("15").verdict == "hold_for_approval"


def test_memo_required():
    assert ev("5", memo="").verdict == "deny"
    assert ev("5", memo="x" * 29).verdict == "deny"


def test_allowlist():
    p = Policy(allowlist={"G" + "B" * 55})
    assert ev("5", policy=p).verdict == "deny"


def test_daily_cap_counts_only_settled():
    hist = [{"verdict": "allow", "tx_hash": "abc", "amount_xlm": "98",
             "ts": (NOW - timedelta(hours=1)).isoformat()},
            {"verdict": "deny", "tx_hash": None, "amount_xlm": "500",
             "ts": NOW.isoformat()},
            {"verdict": "allow", "tx_hash": "old", "amount_xlm": "500",
             "ts": (NOW - timedelta(hours=25)).isoformat()}]
    assert ev("5", history=hist).verdict == "deny"   # 98+5 > 100
    assert ev("2", history=hist).verdict == "allow"  # 98+2 = 100


def test_bad_destination_and_amount():
    assert ev("5", dest="nope").verdict == "deny"
    assert ev("0").verdict == "deny"
    assert ev("-3").verdict == "deny"


def test_audit_chain_detects_edit(tmp_path=None):
    import tempfile
    path = Path(tempfile.mkdtemp()) / "audit.jsonl"
    log = AuditLog(path)
    log.append({"action": "pay", "amount_xlm": "5", "verdict": "allow"})
    log.append({"action": "pay", "amount_xlm": "3", "verdict": "deny"})
    ok, _ = log.verify()
    assert ok
    text = path.read_text().replace('"5"', '"500"')
    path.write_text(text)
    ok, msg = log.verify()
    assert not ok and "hash mismatch" in msg
