#!/usr/bin/env python3
"""
OCSS Query CLI (AI Agent / MCP-Ready JSON Interface) v0.2.
Allows any developer or AI agent to deterministically query breaking changes,
canonical aliases, and golden fixtures by ecosystem, region, or rule ID.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent


def main() -> None:
    parser = argparse.ArgumentParser(description="Query OCSS Open Commerce Settlement & E-Invoicing Registry")
    parser.add_argument("--ecosystem", help="Filter rules by ecosystem (e.g. shopify_payments, peppol_bis_be)")
    parser.add_argument("--region", help="Filter rules by region (e.g. DE, FR, BE, US, EU, GLOBAL)")
    parser.add_argument("--rule-id", help="Lookup a single rule + its golden fixture (e.g. OCSS-BC-010)")
    parser.add_argument("--stats", action="store_true", help="Return machine-readable ecosystem KPI summary")
    args = parser.parse_args()

    bc = json.loads((BASE / "registry" / "breaking-changes.json").read_text(encoding="utf-8"))
    corpus = json.loads((BASE / "corpus" / "golden-fixtures.json").read_text(encoding="utf-8"))
    fixtures_by_id = {f["rule_id"]: f for f in corpus["fixtures"]}
    rules = bc["rules"]

    if args.stats:
        ecosystems = sorted({r["ecosystem"] for r in rules})
        regions = sorted({r["region"] for r in rules})
        out = {
            "ocss_version": bc["registry_version"],
            "last_updated": bc["last_updated"],
            "verified_rules_count": len(rules),
            "golden_fixtures_count": len(corpus["fixtures"]),
            "fixture_coverage_pct": round(100.0 * sum(1 for r in rules if r["id"] in fixtures_by_id) / len(rules), 1),
            "ecosystems_count": len(ecosystems),
            "ecosystems": ecosystems,
            "regions_count": len(regions),
            "regions": regions,
        }
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return

    if args.rule_id:
        matches = [r for r in rules if r["id"].upper() == args.rule_id.upper()]
        res = {"rule": matches[0] if matches else None, "golden_fixture": fixtures_by_id.get(args.rule_id.upper())}
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return

    filtered = rules
    if args.ecosystem:
        filtered = [r for r in filtered if r["ecosystem"].lower() == args.ecosystem.lower()]
    if args.region:
        filtered = [r for r in filtered if args.region.upper() in r["region"].upper().split("/")]

    print(json.dumps({"count": len(filtered), "rules": filtered}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
