"""Zero-dependency local dashboard: wallet, policy, audit trail."""
from __future__ import annotations

import html
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from . import stellar_client as sc
from .audit import AuditLog

STATE = Path(".orbitguard")


def render() -> str:
    w = json.loads((STATE / "wallet.json").read_text())
    policy = json.loads((STATE / "policy.json").read_text())
    audit = AuditLog(STATE / "audit.jsonl")
    ok, msg = audit.verify()
    try:
        bal = sc.balance_xlm(w["public_key"])
    except Exception:
        bal = "?"
    rows = "".join(
        f"<tr><td>#{e['seq']}</td><td>{html.escape(e['ts'][:19])}</td>"
        f"<td class='{e['verdict']}'>{e['verdict']}</td>"
        f"<td>{html.escape(str(e.get('amount_xlm')))} XLM</td>"
        f"<td>{html.escape(str(e.get('memo')))}</td>"
        f"<td>{('<a href=https://stellar.expert/explorer/testnet/tx/' + e['tx_hash'] + '>' + e['tx_hash'][:12] + '…</a>') if e.get('tx_hash') else '—'}</td></tr>"
        for e in reversed(audit.entries()))
    return f"""<!doctype html><meta charset=utf-8>
<title>OrbitGuard</title>
<style>body{{font-family:ui-monospace,monospace;background:#0b0e14;color:#d6deeb;
margin:40px auto;max-width:880px;padding:0 20px}}h1{{font-size:22px}}
.card{{background:#121826;border:1px solid #22304d;border-radius:10px;
padding:16px 20px;margin:14px 0}}table{{width:100%;border-collapse:collapse;
font-size:13px}}td,th{{padding:6px 8px;border-bottom:1px solid #22304d;
text-align:left}}.allow{{color:#7ee787}}.deny{{color:#ff7b72}}
.hold_for_approval{{color:#e3b341}}a{{color:#79c0ff}}code{{color:#a5d6ff}}</style>
<h1>🛰 OrbitGuard — policy-guarded agent payments on Stellar</h1>
<div class=card><b>Agent wallet</b> (testnet)<br><code>{w['public_key']}</code>
<br>Balance: <b>{bal} XLM</b></div>
<div class=card><b>Policy</b><pre>{html.escape(json.dumps(policy, indent=2))}</pre></div>
<div class=card><b>Audit log</b> — hash chain: {'✅' if ok else '❌'} {msg}
<table><tr><th>#</th><th>time (UTC)</th><th>verdict</th><th>amount</th>
<th>memo</th><th>tx</th></tr>{rows}</table></div>"""


def serve(port: int = 8765) -> None:
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            body = render().encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    print(f"dashboard: http://127.0.0.1:{port}")
    HTTPServer(("127.0.0.1", port), H).serve_forever()
