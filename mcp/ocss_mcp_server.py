#!/usr/bin/env python3
"""
OCSS MCP Server (Model Context Protocol — JSON-RPC 2.0 over stdio) v0.9.0.
Zero external dependencies (Python stdlib only).
Exposes 5 deterministic tools for AI agents and enterprise ERP workflows.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "validator"))
sys.path.insert(0, str(BASE / "enterprise"))
from ocss_preflight import preflight_validate
from ocss_cliff_radar import build_cliff_radar, build_webhook_payload


def load_data():
    bc = json.loads((BASE / "registry" / "breaking-changes.json").read_text(encoding="utf-8"))
    corpus = json.loads((BASE / "corpus" / "golden-fixtures.json").read_text(encoding="utf-8"))
    fixtures = {f["rule_id"]: f for f in corpus["fixtures"]}
    return bc, corpus, fixtures


TOOLS = [
    {
        "name": "ocss_query_rules",
        "description": "Query verified e-commerce settlement & e-invoicing breaking-change rules by ecosystem, region, or severity.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "ecosystem": {"type": "string"},
                "region": {"type": "string"},
                "severity": {"type": "string", "enum": ["critical", "high", "medium", "low"]}
            }
        }
    },
    {
        "name": "ocss_get_rule_fixture",
        "description": "Retrieve a specific OCSS breaking-change rule along with its 1:1 golden test fixture.",
        "inputSchema": {
            "type": "object",
            "properties": {"rule_id": {"type": "string"}},
            "required": ["rule_id"]
        }
    },
    {
        "name": "ocss_ecosystem_stats",
        "description": "Return machine-readable OCSS registry version, rule count, fixture coverage, milestone count, and covered ecosystems/regions.",
        "inputSchema": {"type": "object", "properties": {}}
    },
    {
        "name": "ocss_preflight_validate",
        "description": "Execute deterministic OCSS compliance pre-flight checks for 18 regions: JP, DE, BE, FR, PL, IT, KR, UK, AU, SG, MY, BR, MX, CA, IN, SA, ES, GLOBAL.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "region": {"type": "string"},
                "payload": {"type": "object"}
            },
            "required": ["region", "payload"]
        }
    },
    {
        "name": "ocss_upcoming_cliffs",
        "description": "Scan structured multi-phase regulatory milestones to return upcoming tax/e-invoicing compliance cliffs and optional enterprise webhook alert payload.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "as_of": {"type": "string", "description": "ISO date YYYY-MM-DD (default 2026-12-19)"},
                "horizon_days": {"type": "integer", "description": "Lookahead days (default 365)"},
                "regions": {"type": "array", "items": {"type": "string"}, "description": "Optional list of region codes"},
                "include_webhook_payload": {"type": "boolean", "description": "Include ready-to-send enterprise webhook digest"}
            }
        }
    }
]


def handle_tool_call(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    bc, corpus, fixtures = load_data()
    rules = bc["rules"]

    if name == "ocss_ecosystem_stats":
        ecosystems = sorted({r["ecosystem"] for r in rules})
        regions = sorted({r["region"] for r in rules})
        milestones_count = sum(len(r.get("milestones", [])) for r in rules)
        return {
            "ocss_version": bc["registry_version"],
            "last_updated": bc["last_updated"],
            "verified_rules_count": len(rules),
            "golden_fixtures_count": len(corpus["fixtures"]),
            "fixture_coverage_pct": round(100.0 * sum(1 for r in rules if r["id"] in fixtures) / len(rules), 1),
            "structured_milestones_count": milestones_count,
            "ecosystems_count": len(ecosystems),
            "regions_count": len(regions),
            "ecosystems": ecosystems,
            "regions": regions,
        }

    if name == "ocss_get_rule_fixture":
        rid = str(args.get("rule_id", "")).upper()
        match = next((r for r in rules if r["id"] == rid), None)
        return {"rule": match, "golden_fixture": fixtures.get(rid)}

    if name == "ocss_query_rules":
        res = rules
        if args.get("ecosystem"):
            res = [r for r in res if r["ecosystem"].lower() == str(args["ecosystem"]).lower()]
        if args.get("region"):
            q = str(args["region"]).upper()
            res = [r for r in res if q in r["region"].upper().split("/")]
        if args.get("severity"):
            res = [r for r in res if r["severity"].lower() == str(args["severity"]).lower()]
        return {"count": len(res), "rules": res}

    if name == "ocss_preflight_validate":
        return preflight_validate(str(args.get("region", "")), dict(args.get("payload") or {}))

    if name == "ocss_upcoming_cliffs":
        radar = build_cliff_radar(
            as_of=str(args.get("as_of") or bc["last_updated"]),
            horizon_days=int(args.get("horizon_days") or 365),
            regions=args.get("regions"),
        )
        if args.get("include_webhook_payload"):
            radar["webhook_payload"] = build_webhook_payload(radar)
        return radar

    raise ValueError(f"Unknown tool: {name}")


def handle_request(req: Dict[str, Any]) -> Dict[str, Any] | None:
    method = req.get("method")
    req_id = req.get("id")
    if method == "notifications/initialized":
        return None
    if method == "initialize":
        bc, _, _ = load_data()
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "ocss-registry-mcp", "version": bc["registry_version"]},
            },
        }
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = req.get("params") or {}
        try:
            payload = handle_tool_call(params.get("name", ""), params.get("arguments") or {})
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}]},
            }
        except Exception as exc:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": str(exc)}}
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = json.loads(line)
        resp = handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
