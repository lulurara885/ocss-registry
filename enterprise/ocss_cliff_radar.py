#!/usr/bin/env python3
"""
OCSS Enterprise D-Day Compliance Cliff Radar & Webhook Payload Builder (v0.9.0).
Scans both multi-phase `milestones[]` and single `effective_date` fields in
registry/breaking-changes.json to surface every upcoming regulatory cliff.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional

BASE = Path(__file__).resolve().parent.parent


def build_cliff_radar(
    as_of: str = "2026-12-19",
    horizon_days: int = 730,
    regions: Optional[List[str]] = None,
) -> Dict:
    ref = date.fromisoformat(as_of)
    region_filter = {r.upper() for r in regions} if regions else None
    reg = json.loads((BASE / "registry/breaking-changes.json").read_text(encoding="utf-8"))
    upcoming: List[Dict] = []

    for r in reg["rules"]:
        rule_regions = {x.upper() for x in r["region"].split("/")}
        if region_filter and not (rule_regions & region_filter):
            continue

        entries = r.get("milestones") or [
            {"date": r["effective_date"], "phase": r["id"], "label": r["title"]}
        ]
        for m in entries:
            eff = date.fromisoformat(m["date"])
            delta = (eff - ref).days
            if 0 <= delta <= horizon_days:
                tier = (
                    "IMMINENT_<=14D"
                    if delta <= 14
                    else ("Q1_<=90D" if delta <= 90 else ("YEAR_<=365D" if delta <= 365 else "HORIZON_>365D"))
                )
                upcoming.append({
                    "days_left": delta,
                    "tier": tier,
                    "effective_date": m["date"],
                    "phase": m["phase"],
                    "id": r["id"],
                    "region": r["region"],
                    "ecosystem": r["ecosystem"],
                    "severity": r["severity"],
                    "title": m["label"],
                    "source_url": r["source_url"],
                })

    upcoming.sort(key=lambda x: (x["days_left"], x["id"], x["phase"]))
    return {
        "ocss_version": reg["registry_version"],
        "as_of": as_of,
        "horizon_days": horizon_days,
        "imminent_count": sum(1 for u in upcoming if u["tier"] == "IMMINENT_<=14D"),
        "q1_count": sum(1 for u in upcoming if u["tier"] == "Q1_<=90D"),
        "year_count": sum(1 for u in upcoming if u["tier"] == "YEAR_<=365D"),
        "total_upcoming": len(upcoming),
        "cliffs": upcoming,
    }


def build_webhook_payload(radar: Dict) -> Dict:
    """Build deterministic Slack/Teams/Generic webhook alert payload for paid enterprise subscribers."""
    canonical = json.dumps(
        [(c["id"], c["phase"], c["effective_date"]) for c in radar["cliffs"]],
        sort_keys=True,
    ).encode("utf-8")
    batch_id = hashlib.sha256(canonical).hexdigest()[:16]
    imminent = [c for c in radar["cliffs"] if c["tier"] == "IMMINENT_<=14D"]
    q1 = [c for c in radar["cliffs"] if c["tier"] == "Q1_<=90D"]
    summary = (
        f"[OCSS v{radar['ocss_version']}] {radar['imminent_count']} imminent (<=14d) & "
        f"{radar['q1_count']} near-term (<=90d) global tax/e-invoicing cliffs as of {radar['as_of']}."
    )
    return {
        "event": "ocss.compliance_cliff.digest",
        "alert_batch_id": f"ocss-cliff-{batch_id}",
        "ocss_version": radar["ocss_version"],
        "as_of": radar["as_of"],
        "summary_text": summary,
        "imminent_cliffs": imminent,
        "near_term_cliffs": q1,
    }


def render_cliff_html(data: Dict) -> str:
    rows = []
    for c in data["cliffs"]:
        badge = (
            "#b91c1c" if c["tier"] == "IMMINENT_<=14D"
            else ("#b45309" if c["tier"] == "Q1_<=90D"
                  else ("#1d4ed8" if c["tier"] == "YEAR_<=365D" else "#475569"))
        )
        rows.append(
            f"<tr><td><span style='background:{badge};color:#fff;padding:2px 8px;border-radius:999px;font-weight:700;font-size:12px;white-space:nowrap'>D-{c['days_left']}</span></td>"
            f"<td style='white-space:nowrap'><strong>{c['effective_date']}</strong></td>"
            f"<td><code>{c['region']}</code></td>"
            f"<td><code>{c['phase']}</code></td>"
            f"<td>{c['title']}</td>"
            f"<td><a href='{c['source_url']}' target='_blank' rel='noopener'>Source</a></td></tr>"
        )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>OCSS v{data['ocss_version']} — Multi-Phase Compliance Cliff Radar ({data['as_of']})</title>
<style>
body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;max-width:1120px;margin:28px auto;padding:0 18px;color:#0f172a;background:#f8fafc}}
.card{{background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:22px;margin-bottom:18px;box-shadow:0 1px 2px rgba(0,0,0,.04)}}
.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:14px 0}}
.kpi{{background:#f1f5f9;border-radius:10px;padding:12px 14px}}
.kpi strong{{display:block;font-size:24px;color:#0f172a}}
table{{width:100%;border-collapse:collapse;font-size:14px}}
th,td{{text-align:left;padding:10px 8px;border-bottom:1px solid #e2e8f0;vertical-align:top}}
th{{font-size:12px;text-transform:uppercase;color:#475569;letter-spacing:.04em}}
code{{background:#f1f5f9;padding:2px 5px;border-radius:4px;font-size:12px}}
a{{color:#2563eb;text-decoration:none}}
</style></head><body>
<div class="card">
<h1 style="margin:0 0 6px">OCSS v{data['ocss_version']} &mdash; Multi-Phase Compliance Cliff Radar</h1>
<p style="margin:0;color:#475569">Reference date: <strong>{data['as_of']}</strong> &middot; Horizon: <strong>{data['horizon_days']} days</strong> &middot; Auto-generated from structured multi-phase OCSS Registry milestones</p>
<div class="kpis">
  <div class="kpi"><strong style="color:#b91c1c">{data['imminent_count']}</strong>Imminent (&le;14 days)</div>
  <div class="kpi"><strong style="color:#b45309">{data['q1_count']}</strong>Near-Term (&le;90 days)</div>
  <div class="kpi"><strong style="color:#1d4ed8">{data['year_count']}</strong>Within 1 Year (&le;365 days)</div>
  <div class="kpi"><strong>{data['total_upcoming']}</strong>Total Milestones Tracked</div>
</div>
<table><thead><tr><th>Countdown</th><th>Effective Date</th><th>Region</th><th>Phase Code</th><th>Regulatory Milestone</th><th>Primary Source</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>
</div></body></html>"""


if __name__ == "__main__":
    data = build_cliff_radar()
    print(json.dumps({"radar": data, "webhook": build_webhook_payload(data)}, indent=2, ensure_ascii=False))
