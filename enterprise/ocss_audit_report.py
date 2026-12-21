#!/usr/bin/env python3
"""
OCSS Enterprise Batch Compliance Audit Report Generator (2순위 Monetization Layer Prototype v0.6.0).
Executes deterministic OCSS pre-flight validation across multi-country invoice/payout batches
and produces an auditable JSON + self-contained HTML Compliance Audit Report.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "validator"))
from ocss_preflight import preflight_validate


def run_batch_audit(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    total = len(records)
    passed = 0
    failed = 0
    by_region: Counter = Counter()
    errors_by_code: Counter = Counter()
    failed_samples: List[Dict[str, Any]] = []

    for idx, rec in enumerate(records, start=1):
        reg = rec.get("region", "GLOBAL")
        by_region[reg] += 1
        res = preflight_validate(reg, rec.get("payload") or {})
        if res["valid"]:
            passed += 1
        else:
            failed += 1
            for e in res["errors"]:
                errors_by_code[f"{e['rule_id']}:{e['code']}"] += 1
            if len(failed_samples) < 25:
                failed_samples.append({
                    "record_index": idx,
                    "doc_id": rec.get("doc_id", f"DOC-{idx}"),
                    "region": reg,
                    "errors": res["errors"],
                })

    pass_rate = round(100.0 * passed / total, 2) if total else 100.0
    return {
        "report_version": "0.6.0",
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": {
            "total_records": total,
            "passed": passed,
            "failed": failed,
            "pass_rate_pct": pass_rate,
            "regions_audited": dict(sorted(by_region.items())),
            "top_violations": dict(errors_by_code.most_common(10)),
        },
        "failed_samples": failed_samples,
    }


def render_audit_html(report: Dict[str, Any]) -> str:
    s = report["summary"]
    rows = "".join(
        f"<tr><td><code>{k}</code></td><td>{v}</td></tr>"
        for k, v in s["top_violations"].items()
    ) or "<tr><td colspan='2'>No violations detected</td></tr>"
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">
<title>OCSS Enterprise Compliance Audit Report</title>
<style>body{{font-family:-apple-system,sans-serif;background:#0f172a;color:#f1f5f9;margin:0;padding:32px}}
.wrap{{max-width:860px;margin:0 auto}}.grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:18px 0}}
.card{{background:#1e293b;border:1px solid #334155;border-radius:10px;padding:14px}}
.card strong{{display:block;font-size:1.4rem;color:#38bdf8}}table{{width:100%;border-collapse:collapse;margin-top:16px}}
th,td{{padding:10px;border-bottom:1px solid #334155;text-align:left}}th{{color:#94a3b8}}</style></head>
<body><div class="wrap">
<h1>OCSS Enterprise Compliance Audit Report (v{report['report_version']})</h1>
<p style="color:#94a3b8">Generated: {report['generated_at_utc']} &middot; Zero-upload deterministic pre-flight audit</p>
<div class="grid">
  <div class="card"><strong>{s['total_records']:,}</strong>Records Audited</div>
  <div class="card"><strong>{s['passed']:,}</strong>Passed</div>
  <div class="card"><strong style="color:#f87171">{s['failed']:,}</strong>Failed</div>
  <div class="card"><strong>{s['pass_rate_pct']}%</strong>Pass Rate</div>
</div>
<h2>Violations by OCSS Rule Code</h2>
<table><thead><tr><th>Rule ID : Error Code</th><th>Count</th></tr></thead><tbody>{rows}</tbody></table>
</div></body></html>"""
