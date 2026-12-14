"""Thin Stellar testnet client (Horizon + Friendbot)."""
from __future__ import annotations

import json
import urllib.request

from stellar_sdk import Asset, Keypair, Network, Server, TransactionBuilder

HORIZON = "https://horizon-testnet.stellar.org"
FRIENDBOT = "https://friendbot.stellar.org"


def fund_testnet(public_key: str) -> dict:
    req = urllib.request.Request(
        f"{FRIENDBOT}/?addr={public_key}",
        headers={"User-Agent": "orbitguard/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def balance_xlm(public_key: str) -> str:
    server = Server(HORIZON)
    acct = server.accounts().account_id(public_key).call()
    for b in acct["balances"]:
        if b["asset_type"] == "native":
            return b["balance"]
    return "0"


def pay_xlm(secret: str, destination: str, amount_xlm: str, memo: str) -> dict:
    """Submit a real payment. Returns {hash, ledger, successful}."""
    server = Server(HORIZON)
    source = Keypair.from_secret(secret)
    account = server.load_account(source.public_key)
    tx = (
        TransactionBuilder(account, Network.TESTNET_NETWORK_PASSPHRASE,
                           base_fee=100)
        .append_payment_op(destination=destination, amount=amount_xlm,
                           asset=Asset.native())
        .add_text_memo(memo)
        .set_timeout(60)
        .build()
    )
    tx.sign(source)
    resp = server.submit_transaction(tx)
    return {"hash": resp["hash"], "ledger": resp["ledger"],
            "successful": resp["successful"]}


def verify_tx(tx_hash: str) -> dict:
    server = Server(HORIZON)
    tx = server.transactions().transaction(tx_hash).call()
    ops = server.operations().for_transaction(tx_hash).call()
    payments = [{
        "from": o.get("from"), "to": o.get("to"),
        "amount": o.get("amount"), "asset": o.get("asset_type"),
    } for o in ops["_embedded"]["records"] if o["type"] == "payment"]
    return {"hash": tx["hash"], "ledger": tx["ledger"],
            "successful": tx["successful"], "memo": tx.get("memo"),
            "created_at": tx["created_at"], "payments": payments,
            "explorer": f"https://stellar.expert/explorer/testnet/tx/{tx_hash}"}
