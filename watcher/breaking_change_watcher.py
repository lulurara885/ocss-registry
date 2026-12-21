#!/usr/bin/env python3
"""
OCSS Breaking-Change Hash-Diff Watcher & Immutable Change Ledger (v0.4.0).
Computes deterministic SHA-256 fingerprints per rule, diffs any two registry snapshots,
and appends auditable change records to registry/change-ledger.jsonl.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List


def rule_hash(rule: Dict) -> str:
    canonical = json.dumps(rule, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()[:16]


def snapshot_hashes(registry_data: Dict) -> Dict[str, str]:
    return {r["id"]: rule_hash(r) for r in registry_data.get("rules", [])}


def compute_diff(prev_data: Dict, curr_data: Dict) -> Dict:
    prev_h = snapshot_hashes(prev_data)
    curr_h = snapshot_hashes(curr_data)
    added: List[str] = sorted(set(curr_h) - set(prev_h))
    removed: List[str] = sorted(set(prev_h) - set(curr_h))
    modified: List[str] = sorted(rid for rid in (set(prev_h) & set(curr_h)) if prev_h[rid] != curr_h[rid])
    return {
        "from_version": prev_data.get("registry_version", "0.0.0"),
        "to_version": curr_data.get("registry_version", "0.0.0"),
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "added": added,
        "modified": modified,
        "removed": removed,
        "total_rules_after": len(curr_h),
        "registry_sha256": hashlib.sha256(
            json.dumps(curr_h, sort_keys=True).encode("utf-8")
        ).hexdigest()[:16],
    }


def append_ledger(ledger_path: Path, diff_entry: Dict) -> None:
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    with ledger_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(diff_entry, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    base = Path(__file__).resolve().parent.parent
    prev = json.loads((base / "registry" / "snapshot-v0.3.0.json").read_text(encoding="utf-8"))
    curr = json.loads((base / "registry" / "breaking-changes.json").read_text(encoding="utf-8"))
    diff = compute_diff(prev, curr)
    ledger = base / "registry" / "change-ledger.jsonl"
    append_ledger(ledger, diff)
    print(json.dumps(diff, indent=2, ensure_ascii=False))
