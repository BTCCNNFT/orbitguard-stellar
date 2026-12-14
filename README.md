# 🛰 OrbitGuard — policy-guarded payments for AI agents on Stellar

**Built for Stellar Hacks: Full Orbit.**

AI agents are starting to pay for things — API credits, data feeds, compute.
Handing an agent an unrestricted wallet is how you wake up to an empty
account. OrbitGuard puts a **spending policy** between the agent's intent
and the Stellar transaction, and keeps a **tamper-evident audit log** of
every decision — allowed, held, or denied.

## What it does

Every payment request passes through the policy engine first:

| Rule | Default | Effect |
|---|---|---|
| Per-transaction cap | 25 XLM | bigger payments are **denied** |
| Rolling 24h cap | 100 XLM | counts only settled on-chain payments |
| Approval threshold | 10 XLM | above it, payment is **held for a human**, never auto-sent |
| Destination allowlist | empty = any | restrict who the agent may pay |
| Memo required | yes | every payment is self-describing on-chain (≤28 bytes) |

Denied/held payments never touch the network — but they *are* written to
the audit log, so you can see what your agent tried to do.

The audit log is append-only JSONL where each entry is SHA-256 hash-chained
to the previous one. Edit or delete an entry and `audit` verification fails.

## Proof it runs on Stellar (testnet)

Agent wallet: `GBA2LHUYUQKV5745NZDU3LIRNZP55BSHZDHIZJ63IU6CLGUH2AR5FYHG`

- Pay 5 XLM, memo `api credits: inference` —
  tx [`5d0e0217…d9bcd5c`](https://stellar.expert/explorer/testnet/tx/5d0e021711135f2e1b764eb17cdf952a91430ba118ca36afe67dc2b7dd9bcd5c), ledger 6248661
- Pay 3.5 XLM, memo `data: price feed` —
  tx [`e640c1e7…b5e5d67bf`](https://stellar.expert/explorer/testnet/tx/e640c1e7ad09e0f074a6c5ee474ab18260b6801050d2173fb197780b5e5d67bf), ledger 6248663
- Denied before sending: 50 XLM (over per-tx cap), empty memo.
  Held for approval: 15 XLM (above threshold). All three are in the
  hash-chained audit log; none reached the network.

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

.venv/bin/python -m orbitguard.cli init      # create + Friendbot-fund a testnet wallet
.venv/bin/python -m orbitguard.cli balance
.venv/bin/python -m orbitguard.cli pay <destination_G...> 5 "api credits"
.venv/bin/python -m orbitguard.cli pay <destination_G...> 50 "too big"   # denied by policy
.venv/bin/python -m orbitguard.cli verify <tx_hash>
.venv/bin/python -m orbitguard.cli audit     # show log + verify hash chain
.venv/bin/python -m orbitguard.cli serve     # dashboard at http://127.0.0.1:8765
```

Policy lives in `.orbitguard/policy.json` — edit caps/allowlist there.
State (wallet, policy, audit) is created by `init` in `.orbitguard/`
and is git-ignored; the wallet is testnet-only.

## Tests

```bash
.venv/bin/pip install pytest && .venv/bin/python -m pytest tests/ -q
```

8 tests cover the policy engine (caps, rolling window counting only settled
payments, allowlist, memo rules) and audit-chain tamper detection.

## Design notes / honest limits

- Policy + audit are pure local logic (no network), so they're fully
  unit-testable; only `pay`/`verify`/`balance` talk to Horizon testnet.
- This is a guardrail, not custody: whoever holds the secret key can bypass
  it. The production version of this idea is a Soroban smart account with
  the policy enforced on-chain (delegated auth / spending limits) — the
  policy model and audit format here are designed to carry over.
- XLM only for now; the policy layer is asset-agnostic.

## Layout

```
orbitguard/policy.py          policy engine (pure, tested)
orbitguard/audit.py           hash-chained append-only audit log
orbitguard/stellar_client.py  Horizon + Friendbot (testnet)
orbitguard/cli.py             init / balance / pay / verify / audit / serve
orbitguard/dashboard.py       zero-dependency local dashboard
tests/test_policy.py
```
