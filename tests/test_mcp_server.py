#!/usr/bin/env python3
"""Automated end-to-end JSON-RPC 2.0 pipe test for OCSS MCP Server v1.0.0 (5 tools)."""

import json
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent


def run_mcp_tests():
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "ocss_ecosystem_stats", "arguments": {}}},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "ocss_upcoming_cliffs", "arguments": {"as_of": "2026-12-19", "horizon_days": 730, "include_webhook_payload": True}}},
        {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "ocss_upcoming_cliffs", "arguments": {"as_of": "2026-12-19", "horizon_days": 365, "regions": ["DE", "BR", "UK"]}}},
    ]
    proc = subprocess.run(
        [sys.executable, str(BASE / "mcp" / "ocss_mcp_server.py")],
        input="\n".join(json.dumps(r) for r in requests) + "\n",
        text=True,
        capture_output=True,
        check=True,
    )
    responses = [json.loads(line) for line in proc.stdout.strip().splitlines()]
    assert len(responses) == 5
    assert responses[0]["result"]["serverInfo"]["version"] == "1.0.0"
    assert len(responses[1]["result"]["tools"]) == 5

    stats = json.loads(responses[2]["result"]["content"][0]["text"])
    assert stats["ocss_version"] == "1.0.0" and stats["structured_milestones_count"] == 24, stats

    full_cliffs = json.loads(responses[3]["result"]["content"][0]["text"])
    assert full_cliffs["imminent_count"] == 3, full_cliffs  # DE, BR, ES on 2027-01-01 (D-13)
    assert full_cliffs["total_upcoming"] >= 12, full_cliffs
    assert full_cliffs["webhook_payload"]["event"] == "ocss.compliance_cliff.digest"

    sub_cliffs = json.loads(responses[4]["result"]["content"][0]["text"])
    phases = [c["phase"] for c in sub_cliffs["cliffs"]]
    assert "DE_B2B_GT_800K" in phases and "BR_CBS_10_4_STEPUP" in phases and "UK_MTD_30K" in phases, phases

    print(f"[PASS] OCSS MCP JSON-RPC 2.0 v1.0.0: 5 tools, {full_cliffs['imminent_count']} imminent D-13 cliffs, {full_cliffs['total_upcoming']} multi-phase cliffs (730d), webhook batch {full_cliffs['webhook_payload']['alert_batch_id']} PASSED")


if __name__ == "__main__":
    run_mcp_tests()
