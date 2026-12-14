"""Tamper-evident audit log: append-only JSONL, each entry hash-chained
to the previous one. An agent's spending history that it cannot quietly
rewrite — verify() replays the chain and fails on any edit or deletion."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


class AuditLog:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def entries(self) -> list[dict]:
        if not self.path.exists():
            return []
        return [json.loads(line) for line in
                self.path.read_text().splitlines() if line.strip()]

    def append(self, entry: dict) -> dict:
        prev = self.entries()
        entry = dict(entry)
        entry["seq"] = len(prev)
        entry["ts"] = datetime.now(timezone.utc).isoformat()
        entry["prev_hash"] = prev[-1]["hash"] if prev else "GENESIS"
        entry["hash"] = self._hash(entry)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a") as f:
            f.write(json.dumps(entry, sort_keys=True) + "\n")
        return entry

    @staticmethod
    def _hash(entry: dict) -> str:
        body = {k: v for k, v in entry.items() if k != "hash"}
        return hashlib.sha256(
            json.dumps(body, sort_keys=True).encode()).hexdigest()

    def verify(self) -> tuple[bool, str]:
        prev_hash = "GENESIS"
        for i, e in enumerate(self.entries()):
            if e.get("seq") != i:
                return False, f"entry {i}: seq mismatch"
            if e.get("prev_hash") != prev_hash:
                return False, f"entry {i}: chain broken"
            if self._hash(e) != e.get("hash"):
                return False, f"entry {i}: hash mismatch (edited?)"
            prev_hash = e["hash"]
        return True, f"{len(self.entries())} entries, chain intact"
