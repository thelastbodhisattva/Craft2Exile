"""Tests for Craft2Exile's schema-locked LLM tool-calling agent and JSON-RPC 2.0 server."""

from __future__ import annotations

import json
import subprocess
import sys
from typing import Any

import pytest

from craft2exile.ingest.db import Craft2ExileDB
from craft2exile.llm.agent import Craft2ExileLLMAgent, ToolCallTraceEvent
from craft2exile.llm.config import LLMConfig
from craft2exile.llm.tools import Craft2ExileToolExecutor
from craft2exile.pob.client import Pob2Client


@pytest.fixture(scope="module")
def db() -> Craft2ExileDB:
    inst = Craft2ExileDB()
    yield inst
    inst.close()


@pytest.fixture(scope="module")
def pob() -> Pob2Client:
    client = Pob2Client()
    client.start()
    yield client
    client.close()


def test_scripted_multiturn_self_correction(db: Craft2ExileDB, pob: Pob2Client) -> None:
    """Turn 1 submits illegal duplicate Lineage Support + ModGroup collision; Turn 2 fixes both and verifies at 0.0% drift."""
    # Look up real canonical IDs from the pinned SQLite DB
    active_1 = db.get_gem("Storm Wave")
    active_2 = db.get_gem("Falling Thunder")
    lineage = db.search_gems("", kind="lineage_support", is_lineage=True, limit=1)[0]
    supports = db.search_gems("damage", kind="support", limit=5)
    assert len(supports) >= 2
    sup_1, sup_2 = supports[0], supports[1]
    spirit_1 = db.get_gem("Herald of Thunder") or db.search_gems("", kind="spirit", limit=1)[0]
    assert active_1 and active_2 and lineage and sup_1 and sup_2 and spirit_1

    # Find two Prefix mods with the SAME mod_group on a Warstaff base to trigger a ModGroup collision
    executor = Craft2ExileToolExecutor(db, pob)
    bases = executor.search_base_items("Quarterstaff", item_type="Staff", sub_type="Warstaff", limit=5)["base_items"]
    assert bases
    base_name = bases[0]["name"]

    prefix_mods = executor.search_mods("physical damage", mod_type="Prefix", base_name=base_name, limit=25)["mods"]
    by_group: dict[str, list[dict[str, Any]]] = {}
    for m in prefix_mods:
        grp = m["mod_group"]
        if grp:
            by_group.setdefault(grp, []).append(m)
    colliding_pair = next((v[:2] for v in by_group.values() if len(v) >= 2), None)
    assert colliding_pair is not None, "Expected at least two tiers in one physical damage ModGroup"

    asc_notables = [
        n["id"]
        for n in executor.search_passives("", node_type="Notable", ascendancy_name="Gemling Legionnaire", limit=4)[
            "passives"
        ]
    ]
    main_notables = [
        n["id"]
        for n in executor.search_passives("quarterstaff", node_type="Notable", limit=4)["passives"]
        if not n["ascendancy_name"]
    ]
    atlas_nodes = [n["id"] for n in executor.search_atlas("boss", limit=4)["atlas_nodes"]]

    turn_idx = 0
    seen_violations: list[dict[str, Any]] = []

    def scripted_completion(messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> dict[str, Any]:
        nonlocal turn_idx
        turn_idx += 1

        if turn_idx == 1:
            # Turn 1: Intentionally illegal build (ModGroup collision + duplicate Lineage Support across 2 skills)
            bad_args = {
                "title": "Self-Correcting Gemling Quarterstaff",
                "class_name": "Mercenary",
                "ascendancy_name": "Gemling Legionnaire",
                "target_notable_ids": main_notables,
                "ascendancy_notable_ids": asc_notables,
                "weapon_set_swap": False,
                "items": [
                    {
                        "slot": "Weapon 1",
                        "rarity": "RARE",
                        "base_name": base_name,
                        "prefix_mod_ids": [colliding_pair[0]["id"], colliding_pair[1]["id"]],
                        "suffix_mod_ids": [],
                    }
                ],
                "gem_groups": [
                    {
                        "label": "Main Skill",
                        "active_gem_id": active_1["id"],
                        "support_gem_ids": [lineage["id"], sup_1["id"], sup_2["id"]],
                    },
                    {
                        "label": "Secondary Skill",
                        "active_gem_id": active_2["id"],
                        "support_gem_ids": [lineage["id"], sup_1["id"]],
                    },
                    {
                        "label": "Spirit Aura",
                        "active_gem_id": spirit_1["id"],
                        "support_gem_ids": [],
                    },
                ],
                "atlas_strategy_name": "Pinnacle Bossing",
                "atlas_rationale": "Single-target Quarterstaff bossing.",
                "atlas_node_ids": atlas_nodes,
            }
            return {
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "",
                            "tool_calls": [
                                {
                                    "id": "call_bad_1",
                                    "type": "function",
                                    "function": {
                                        "name": "propose_and_verify_build",
                                        "arguments": json.dumps(bad_args),
                                    },
                                }
                            ],
                        }
                    }
                ]
            }

        if turn_idx == 2:
            # Inspect the tool response from Turn 1 to verify structured violations were fed back
            last_tool_msg = next(m for m in reversed(messages) if m.get("role") == "tool")
            tool_payload = json.loads(last_tool_msg["content"])
            assert tool_payload["passed_verification"] is False
            seen_violations.extend(tool_payload["violations"])
            cats = {v["category"] for v in seen_violations}
            assert "mod_group" in cats
            assert "lineage_limit" in cats
            assert tool_payload.get("fix_instructions")

            # Turn 2: Submit corrected hypothesis (no ModGroup collision, 1 Lineage copy)
            good_args = {
                "title": "Self-Correcting Gemling Quarterstaff",
                "class_name": "Mercenary",
                "ascendancy_name": "Gemling Legionnaire",
                "target_notable_ids": main_notables,
                "ascendancy_notable_ids": asc_notables,
                "weapon_set_swap": False,
                "items": [
                    {
                        "slot": "Weapon 1",
                        "rarity": "RARE",
                        "base_name": base_name,
                        "prefix_mod_ids": [colliding_pair[0]["id"]],
                        "suffix_mod_ids": [],
                    }
                ],
                "gem_groups": [
                    {
                        "label": "Main Skill",
                        "active_gem_id": active_1["id"],
                        "support_gem_ids": [lineage["id"], sup_1["id"], sup_2["id"]],
                    },
                    {
                        "label": "Spirit Aura",
                        "active_gem_id": spirit_1["id"],
                        "support_gem_ids": [],
                    },
                ],
                "atlas_strategy_name": "Pinnacle Bossing",
                "atlas_rationale": "Single-target Quarterstaff bossing.",
                "atlas_node_ids": atlas_nodes,
            }
            return {
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "",
                            "tool_calls": [
                                {
                                    "id": "call_good_2",
                                    "type": "function",
                                    "function": {
                                        "name": "propose_and_verify_build",
                                        "arguments": json.dumps(good_args),
                                    },
                                }
                            ],
                        }
                    }
                ]
            }

        return {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": "Corrected the ModGroup collision and duplicate Lineage Support; build verified.",
                    }
                }
            ]
        }

    events: list[ToolCallTraceEvent] = []
    agent = Craft2ExileLLMAgent(db, pob, completion_fn=scripted_completion)
    result = agent.run_prompt("Mercenary Quarterstaff test", on_event=events.append)

    assert result.used_live_llm is True
    assert len(result.tool_trace) == 2
    assert len(events) == 2
    assert events[0].ok is False
    assert events[1].ok is True
    assert result.report.passed_verification is True
    assert result.report.max_stat_drift_pct == 0.0
    assert result.report.eval_result.combined_dps > 0


def test_live_llm_end_to_end_quarterstaff(db: Craft2ExileDB, pob: Pob2Client) -> None:
    """Live end-to-end call against configured OpenAI-compatible provider (deepseek-v4.1-flash:free)."""
    cfg = LLMConfig.from_env()
    if not cfg.is_configured:
        pytest.skip("CRAFT2EXILE_LLM_API_KEY not configured in environment/.env")

    events: list[ToolCallTraceEvent] = []
    agent = Craft2ExileLLMAgent(db, pob, config=cfg)
    result = agent.run_prompt(
        "Mercenary stat-stacking with Quarterstaff",
        on_event=events.append,
    )

    assert result.used_live_llm is True, f"Expected live LLM verification, got notes: {result.assistant_notes}"
    assert len(result.tool_trace) >= 2
    assert len(events) == len(result.tool_trace)
    assert result.report.passed_verification is True
    assert result.report.max_stat_drift_pct == 0.0
    assert result.report.eval_result.combined_dps > 0
    assert result.report.eval_result.total_ehp > 0


def test_jsonrpc_server_subprocess_roundtrip() -> None:
    """Verify craft2exile.server stdio JSON-RPC 2.0 ping and get_graph_bundle."""
    proc = subprocess.Popen(
        [sys.executable, "-m", "craft2exile.server"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert proc.stdin and proc.stdout

    try:
        # 1. ping
        proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping", "params": {}}) + "\n")
        proc.stdin.flush()
        ping_line = proc.stdout.readline()
        assert ping_line, "No response from ping"
        ping_resp = json.loads(ping_line)
        assert ping_resp["id"] == 1
        assert "result" in ping_resp
        res = ping_resp["result"]
        assert res["ready"] is True
        assert res["tree_version"] == "0_5"
        assert isinstance(res["llm_configured"], bool)

        # 2. get_graph_bundle
        proc.stdin.write(
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "get_graph_bundle", "params": {}}) + "\n"
        )
        proc.stdin.flush()
        bundle_line = proc.stdout.readline()
        assert bundle_line, "No response from get_graph_bundle"
        bundle_resp = json.loads(bundle_line)
        assert bundle_resp["id"] == 2
        bundle = bundle_resp["result"]

        assert len(bundle["passive_nodes"]) > 4000
        assert len(bundle["passive_edges"]) > 4000
        assert any(n["x"] != 0.0 or n["y"] != 0.0 for n in bundle["passive_nodes"])

        assert len(bundle["atlas_nodes"]) > 500
        assert len(bundle["atlas_edges"]) > 500
        # Verify orbit geometry produced real non-zero Atlas coordinates
        nonzero_atlas = [n for n in bundle["atlas_nodes"] if n["x"] != 0.0 or n["y"] != 0.0]
        assert len(nonzero_atlas) > 500

        assert len(bundle["initial_reports"]) >= 8
    finally:
        proc.stdin.close()
        proc.wait(timeout=10)
