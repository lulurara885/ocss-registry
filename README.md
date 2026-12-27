# OCSS — Open Commerce Settlement & E-Invoicing Standard Registry (v1.0.0)
[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-lulurara885-ocss-registry-a35dc257/badge.svg)](https://www.tensorblock.co/mcp/servers/github-lulurara885-ocss-registry-a35dc257)


Machine-readable, source-verified breaking-change rules, platform column aliases, 1:1 golden test fixtures, an executable 12-region pre-flight compliance validator, a SHA-256 immutable change ledger, and a zero-dependency **MCP (Model Context Protocol) JSON-RPC 2.0 server** for global e-commerce payouts and B2B e-invoicing compliance.

## Coverage (v0.6.0 — 2026-12-19)
- **27 source-verified breaking-change rules** (`OCSS-BC-001` .. `OCSS-BC-027`)
- **27/27 (100%) 1:1 golden test fixtures**
- **24 ecosystems across 21 regions**: Shopify Payments, Amazon Flat File V2 / Date Range, TikTok Shop (5-sheet `.xlsx`), Stripe Balance, PayPal, Etsy, Xero Manual Journal, IRS 1099-K, Germany XRechnung 3.0.2/4.0, France Factur-X 1.09, Belgium Peppol `0208`, Poland KSeF `FA(3)`, UK HMRC MTD ITSA, South Korea NTS Hometax, Japan QIS FY2026 (70% / JPY 100M), Australia ATO BAS, Italy FatturaPA v1.9.1, Singapore IRAS GST InvoiceNow, Malaysia LHDN MyInvois, Brazil NF-e IBS/CBS (NT 2025.002-RTC), Mexico SAT CFDI 4.0 (2026 Reform), Canada CRA GST/HST (NS 14%), India GST e-Invoice IRP (30-day rule), Saudi Arabia ZATCA Phase 2 Wave 25, Spain AEAT Veri*Factu.
- **18 executable pre-flight compliance validators** (`JP, DE, BE, FR, PL, IT, KR, UK, AU, SG, MY, BR, MX, CA, IN, SA, ES, GLOBAL`) — zero external dependencies, 10,000 validations in ~12 ms.
- **SHA-256 breaking-change watcher & append-only ledger** (`registry/change-ledger.jsonl`).
- **Interactive static explorer**: `ocss_explorer.html` (100% offline, zero CDN).

## Quick Start (Zero External Dependencies)
```bash
# 1. Query rules via CLI
python3 cli/ocss_query.py --stats
python3 cli/ocss_query.py --region KR

# 2. Run executable 12-region pre-flight validator
python3 validator/ocss_preflight.py

# 3. Run MCP JSON-RPC 2.0 server (Claude Desktop / Gemini CLI / Cursor)
python3 mcp/ocss_mcp_server.py

# 4. Generate enterprise multi-country batch audit report (JSON + HTML)
python3 enterprise/ocss_audit_report.py --self-test

# 5. Run full automated test suite
python3 tests/validate_registry.py
python3 tests/test_mcp_server.py
```

## MCP Client Configuration Example
```json
{
  "mcpServers": {
    "ocss-registry": {
      "command": "python3",
      "args": ["mcp/ocss_mcp_server.py"]
    }
  }
}
```

## Exposed MCP Tools
1. `ocss_query_rules` — Filter verified breaking-change rules by region, ecosystem, or severity.
2. `ocss_get_rule_fixture` — Retrieve the 1:1 golden test fixture and expected invariant for any rule ID.
3. `ocss_ecosystem_stats` — Return live coverage counts across rules, fixtures, ecosystems, and regions.
4. `ocss_preflight_validate` — Execute deterministic compliance validation across 18 regions.
5. `ocss_upcoming_cliffs` — Scan structured multi-phase regulatory milestones (`milestones[]`) and emit D-Day compliance cliffs + enterprise webhook alert digests.

## Release Status
**v1.0.0 — Feature-Frozen Production Release (2026-12-19).** Ready for immediate GitHub public release. See `RELEASE_NOTES.md`, `server.json`, and `SHA256SUMS.txt`.

## License
Apache-2.0 — see `LICENSE`.
