# OCSS Registry v1.0.0 — Release Notes (2026-12-19)

**Status:** Feature-frozen public release ready for GitHub publication. Zero external Python dependencies (stdlib only).

## Included Assets
- **27 source-verified breaking-change rules** (`OCSS-BC-001` .. `OCSS-BC-027`)
- **27/27 (100.0%) 1:1 golden test fixtures**
- **24 structured multi-phase regulatory milestones** (`milestones[]` across 9 multi-phase jurisdictions)
- **24 ecosystems across 21 regions** (EU, UK, US, CA, BR, MX, JP, KR, AU, SG, MY, IN, SA, GLOBAL)
- **18 executable pre-flight compliance validators** (`validator/ocss_preflight.py`) — 10,000 validations in ~13–14 ms
- **5-tool MCP JSON-RPC 2.0 stdio server** (`mcp/ocss_mcp_server.py`):
  1. `ocss_query_rules`
  2. `ocss_get_rule_fixture`
  3. `ocss_ecosystem_stats`
  4. `ocss_preflight_validate`
  5. `ocss_upcoming_cliffs` (with deterministic enterprise webhook payload digest)
- **SHA-256 immutable change ledger** (`registry/change-ledger.jsonl`, 6 entries from `v0.3.0` → `v1.0.0`)
- **Enterprise D-Day Compliance Cliff Radar** (`enterprise/ocss_cliff_radar.py`) & **Batch Audit Report** (`enterprise/ocss_audit_report.py`)
- **Offline Interactive Explorer** (`ocss_explorer.html`, zero CDN)
- **Standard Packaging & Discovery**: `pyproject.toml`, `server.json` (MCP manifest), `LICENSE` (Apache-2.0)

## Imminent Regulatory Cliffs Surfaced (as of 2026-12-19)
- **D-13 (2027-01-01):** Germany B2B e-invoice mandate (>EUR 800k), Brazil CBS 0.9%→10.4% step-up, Spain Veri*Factu corporate deadline (BOE delay watch)
- **D-44 (2027-02-01):** Saudi Arabia ZATCA Phase 2 Wave 25 (>SAR 187,500)
- **D-72 (2027-03-01):** Brazil IBS/CBS rollout for software, hosting & digital platforms

## Integrity & Verification
Run `sha256sum -c SHA256SUMS.txt` after extraction, then:
```bash
python3 tests/validate_registry.py
python3 tests/test_mcp_server.py
```

## Notes
Replace `<OWNER>` in `server.json` with your exact GitHub username/org before registering on external MCP directories.
