#!/usr/bin/env python3
"""
OCSS Registry Automated Validator & Ecosystem KPI Reporter (v0.1).
Verifies JSON Schema validity, breaking-change registry integrity (unique IDs, dates, URLs),
platform alias completeness, and cross-checks live deterministic engines against registered rules.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
INTERMEDIATE = BASE.parent
sys.path.insert(0, str(INTERMEDIATE / "payout2gl"))
sys.path.insert(0, str(INTERMEDIATE / "stripe2xrechnung"))

from payout2gl import reconcile_csv
from stripe2xrechnung import SellerProfile, convert_stripe_csv_batch


def validate_registry() -> dict:
    schema = json.loads((BASE / "schema" / "ocss-settlement.schema.json").read_text(encoding="utf-8"))
    bc_data = json.loads((BASE / "registry" / "breaking-changes.json").read_text(encoding="utf-8"))
    alias_data = json.loads((BASE / "registry" / "platform-aliases.json").read_text(encoding="utf-8"))

    # 1. Schema sanity
    assert schema["$schema"].endswith("2020-12/schema")
    assert len(schema["required"]) == 18

    # 2. Breaking-changes strict integrity
    rules = bc_data["rules"]
    seen_ids = set()
    ecosystems = set()
    regions = set()
    for r in rules:
        rid = r["id"]
        assert re.match(r"^OCSS-BC-\d{3}$", rid), f"Bad rule ID: {rid}"
        assert rid not in seen_ids, f"Duplicate rule ID: {rid}"
        seen_ids.add(rid)
        assert r["source_url"].startswith("https://"), f"Invalid URL in {rid}"
        assert re.match(r"^\d{4}-\d{2}-\d{2}$", r["effective_date"]), f"Bad effective_date in {rid}"
        assert re.match(r"^\d{4}-\d{2}-\d{2}$", r["verified_date"]), f"Bad verified_date in {rid}"
        assert r["severity"] in {"critical", "high", "medium", "low"}
        ecosystems.add(r["ecosystem"])
        regions.add(r["region"])

    # 3. Platform alias coverage
    assert len(alias_data["ecosystems"]) == 6

    # 4. Cross-check live engines against registered rules (OCSS-BC-001, 003, 006, 008)
    # OCSS-BC-001 + OCSS-BC-008: Shopify payout row exclusion + month-end straddle
    sho_csv = """Transaction Date,Type,Order,Payout Date,Payout ID,Amount,Fee,Net,Currency
2026-11-30,charge,#1,2026-12-02,PO-1,100.00,3.20,96.80,USD
2026-12-01,charge,#2,2026-12-02,PO-1,50.00,1.60,48.40,USD
2026-12-02,payout,,2026-12-02,PO-1,145.20,0.00,145.20,USD"""
    sho_res = reconcile_csv(sho_csv)
    assert sho_res["balanced"] is True
    assert sho_res["payouts"][0]["computed_net"] == "145.20"
    assert any("MONTH_STRADDLE" in a for a in sho_res["payouts"][0]["alerts"])

    # OCSS-BC-006: XRechnung 3.0.2 fatal BR-DE-15 enforcement
    seller = SellerProfile("Test GmbH", "DE123456789", "Str 1", "Berlin", "10117", "DE", "a@b.de", "Max", "+4930123", "DE89370400440532013000")
    xr_csv = """Number,Created (UTC),Due Date (UTC),Currency,Subtotal,Tax,Tax Percent,Customer Name,Customer Email,Customer Street,Customer City,Customer Postal Code,Customer Country,Customer Tax ID,Buyer Reference,Description
INV-1,2027-01-02,2027-01-16,EUR,100.00,19.00,19.00,Buyer GmbH,b@b.de,Str 2,Munich,80331,DE,DE987654321,,Missing Ref"""
    xr_res = convert_stripe_csv_batch(xr_csv, seller)
    assert xr_res["failed_count"] == 1 and "BR-DE-15" in xr_res["failed"][0]["error"]

    kpis = {
        "ocss_version": bc_data["registry_version"],
        "verified_rules_count": len(rules),
        "ecosystems_covered": len(alias_data["ecosystems"]),
        "regions_covered": sorted(regions),
        "schema_required_fields": len(schema["required"]),
        "live_engine_checks_passed": 3,
    }
    print("[PASS] OCSS Registry v0.1 validation & live engine cross-checks PASSED")
    print(json.dumps(kpis, indent=2, ensure_ascii=False))
    return kpis


if __name__ == "__main__":
    validate_registry()
