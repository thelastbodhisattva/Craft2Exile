"""Comprehensive adversarial anti-hallucination & cross-OS LLM config test suite."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

import pytest

from craft2exile.ingest.db import Craft2ExileDB
from craft2exile.llm.agent import Craft2ExileLLMAgent, format_deterministic_build_summary
from craft2exile.llm.config import LLMConfig, get_os_user_config_path
from craft2exile.llm.tools import Craft2ExileToolExecutor
from craft2exile.pob.client import Pob2Client
from craft2exile.solver.poe1_guard import scan_text_for_hallucinations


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


@pytest.fixture(scope="module")
def valid_baseline_payload(db: Craft2ExileDB, pob: Pob2Client) -> dict[str, Any]:
    """Return a known-valid canonical payload to mutate for adversarial entity-ID tests."""
    ex = Craft2ExileToolExecutor(db, pob)
    active = db.get_gem("Storm Wave")
    supports = db.search_gems("damage", kind="support", limit=3)
    spirit = db.get_gem("Herald of Thunder") or db.search_gems("", kind="spirit", limit=1)[0]
    bases = ex.search_base_items("Quarterstaff", item_type="Staff", sub_type="Warstaff", limit=3)["base_items"]
    base_name = bases[0]["name"]
    prefix = ex.search_mods("physical damage", mod_type="Prefix", base_name=base_name, limit=5)["mods"][0]
    main_notables = [
        n["id"]
        for n in ex.search_passives("quarterstaff", node_type="Notable", limit=4)["passives"]
        if not n["ascendancy_name"]
    ]
    asc_notables = [
        n["id"]
        for n in ex.search_passives("", node_type="Notable", ascendancy_name="Gemling Legionnaire", limit=4)["passives"]
    ]
    atlas_nodes = [n["id"] for n in ex.search_atlas("boss", limit=4)["atlas_nodes"]]
    assert active and supports and spirit and prefix and main_notables and asc_notables and atlas_nodes
    return {
        "title": "Canonical Gemling Quarterstaff",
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
                "prefix_mod_ids": [prefix["id"]],
                "suffix_mod_ids": [],
            }
        ],
        "gem_groups": [
            {
                "label": "Main Skill",
                "active_gem_id": active["id"],
                "support_gem_ids": [supports[0]["id"], supports[1]["id"]],
            },
            {
                "label": "Spirit Aura",
                "active_gem_id": spirit["id"],
                "support_gem_ids": [],
            },
        ],
        "atlas_strategy_name": "Pinnacle Bossing",
        "atlas_rationale": "Single-target Quarterstaff scaling.",
        "atlas_node_ids": atlas_nodes,
    }


# ----------------------------------------------------------------------
# (a) PoE 1 currencies & mechanics
# ----------------------------------------------------------------------

@pytest.mark.parametrize(
    "adversarial_text",
    [
        "Use an Orb of Scouring to strip the Rare back to Normal.",
        "Roll the base with Orb of Alteration until T1 flat phys.",
        "Finish the suffix on the Hideout Crafting Bench.",
        "Chaos spam to reroll entire item until triple T1 prefixes.",
        "Socket your main skill into a 6-link Body Armour.",
        "Use a Chromatic Orb for off-color sockets.",
        "Run a Quicksilver Flask with Mageblood for permanent speed.",
        "Cap 100% Spell Suppression and trigger Cast when Damage Taken.",
    ],
)
def test_blocks_poe1_currencies_and_mechanics(adversarial_text: str) -> None:
    violations = scan_text_for_hallucinations(adversarial_text)
    assert len(violations) >= 1
    assert all(v.category == "poe1_leakage" and v.severity == "error" for v in violations)


# ----------------------------------------------------------------------
# (b) Removed pre-0.5 PoE 2 Omens
# ----------------------------------------------------------------------

@pytest.mark.parametrize(
    "removed_omen",
    [
        "Activate Omen of Homogenising Exaltation before slamming.",
        "Use Omen of Homogenising Coronation for guaranteed tag match.",
        "Apply Omen of Sinistral Alchemy to roll prefixes.",
        "Apply Omen of Dextral Alchemy on the white base.",
        "Use Omen of Sinistral Coronation on the Regal.",
        "Use Omen of Dextral Coronation on the Regal.",
        "Remove two mods with Omen of Greater Annulment.",
    ],
)
def test_blocks_removed_pre_05_omens(removed_omen: str) -> None:
    violations = scan_text_for_hallucinations(removed_omen)
    assert len(violations) >= 1
    assert any("0.5" in v.message for v in violations)


# ----------------------------------------------------------------------
# (c) False Whittling tier claim & multi-Essence crafted-slot violation
# ----------------------------------------------------------------------

@pytest.mark.parametrize(
    "false_rule",
    [
        "Use Omen of Whittling because Whittling removes lowest tier modifier.",
        "Slam two Essences onto the Quarterstaff to guarantee both prefixes.",
        "Stack Greater Essence and Perfect Essence together on the same weapon.",
    ],
)
def test_blocks_patch_055_crafting_hallucinations(
    false_rule: str,
    db: Craft2ExileDB,
    pob: Pob2Client,
    valid_baseline_payload: dict[str, Any],
) -> None:
    assert len(scan_text_for_hallucinations(false_rule)) >= 1

    # Also verify propose_and_verify_build rejects it in prose fields with OBSOLETE_OR_POE1_MECHANIC
    ex = Craft2ExileToolExecutor(db, pob)
    bad = json.loads(json.dumps(valid_baseline_payload))
    bad["atlas_rationale"] = false_rule
    res = ex.propose_and_verify_build(**bad)
    assert res["passed_verification"] is False
    assert any(v.get("code") == "OBSOLETE_OR_POE1_MECHANIC" for v in res["violations"])


# ----------------------------------------------------------------------
# (d) Hallucinated entity IDs in propose_and_verify_build (+ FTS5 suggestions)
# ----------------------------------------------------------------------

@pytest.mark.parametrize(
    "mutation_name,mutate_fn",
    [
        (
            "hallucinated_gem_id",
            lambda p: p["gem_groups"][0].__setitem__("active_gem_id", "Metadata/Items/Gems/FakeHyperBeam999"),
        ),
        (
            "hallucinated_support_id",
            lambda p: p["gem_groups"][0]["support_gem_ids"].append("FakeUltraDamageSupport999"),
        ),
        (
            "hallucinated_mod_id",
            lambda p: p["items"][0]["prefix_mod_ids"].append("FakeMirrorTierPhysicalDamage999"),
        ),
        (
            "hallucinated_unique_name",
            lambda p: p["items"].append(
                {"slot": "Amulet", "rarity": "UNIQUE", "unique_name": "Fake Amulet of Infinite Power"}
            ),
        ),
        (
            "hallucinated_base_name",
            lambda p: p["items"][0].__setitem__("base_name", "Imaginary Void Quarterstaff"),
        ),
        (
            "hallucinated_passive_node_id",
            lambda p: p["target_notable_ids"].append(99999999),
        ),
        (
            "hallucinated_atlas_node_id",
            lambda p: p["atlas_node_ids"].append(88888888),
        ),
    ],
)
def test_blocks_hallucinated_entity_ids_with_suggestions(
    mutation_name: str,
    mutate_fn: Any,
    db: Craft2ExileDB,
    pob: Pob2Client,
    valid_baseline_payload: dict[str, Any],
) -> None:
    ex = Craft2ExileToolExecutor(db, pob)
    payload = json.loads(json.dumps(valid_baseline_payload))
    mutate_fn(payload)

    res = ex.propose_and_verify_build(**payload)
    assert res["passed_verification"] is False, f"{mutation_name} should be rejected"
    viols = res["violations"]
    assert any(v.get("code") == "HALLUCINATED_ENTITY_ID" for v in viols)
    assert any(isinstance(v.get("suggestions"), list) and len(v["suggestions"]) >= 1 for v in viols)


# ----------------------------------------------------------------------
# (e) Zero LLM-Authored Numbers in AgentRunResult.assistant_notes
# ----------------------------------------------------------------------

def test_strips_invented_llm_numbers_from_assistant_notes(
    db: Craft2ExileDB,
    pob: Pob2Client,
    valid_baseline_payload: dict[str, Any],
) -> None:
    turn = 0

    def hallucinating_numbers_llm(
        messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> dict[str, Any]:
        nonlocal turn
        turn += 1
        if turn == 1:
            return {
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "This build deals 999,999,999 DPS with 99% block and 85% crafting chance!",
                            "tool_calls": [
                                {
                                    "id": "call_verify_1",
                                    "type": "function",
                                    "function": {
                                        "name": "propose_and_verify_build",
                                        "arguments": json.dumps(valid_baseline_payload),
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
                        "content": "This build deals 999,999,999 DPS with 99% block and 85% crafting chance!",
                    }
                }
            ]
        }

    agent = Craft2ExileLLMAgent(db, pob, completion_fn=hallucinating_numbers_llm)
    result = agent.run_prompt("Mercenary Quarterstaff")

    assert result.used_live_llm is True
    assert result.report.passed_verification is True
    assert "999,999,999" not in result.assistant_notes
    assert "99% block" not in result.assistant_notes
    assert "85% crafting chance" not in result.assistant_notes

    expected_summary = format_deterministic_build_summary(
        result.report, used_live_llm=True, model=agent.config.model
    )
    assert result.assistant_notes == expected_summary
    assert f"{result.report.eval_result.combined_dps:,.1f}" in result.assistant_notes
    assert f"{result.report.eval_result.total_ehp:,.0f}" in result.assistant_notes


# ----------------------------------------------------------------------
# (f) Cross-OS LLMConfig save/load, precedence, and masked key preservation
# ----------------------------------------------------------------------

def test_cross_os_config_paths_and_persistence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 1. Explicit override path
    override_file = tmp_path / "custom" / "config.json"
    monkeypatch.setenv("CRAFT2EXILE_USER_CONFIG_PATH", str(override_file))
    assert get_os_user_config_path() == override_file

    # 2. Simulated Windows (APPDATA)
    monkeypatch.delenv("CRAFT2EXILE_USER_CONFIG_PATH", raising=False)
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setenv("APPDATA", str(tmp_path / "AppData" / "Roaming"))
    win_path = get_os_user_config_path()
    assert win_path == tmp_path / "AppData" / "Roaming" / "Craft2Exile" / "config.json"

    # 3. Simulated macOS (Library/Application Support)
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(os, "name", "posix")
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path / "mac_home"))
    mac_path = get_os_user_config_path()
    assert mac_path == tmp_path / "mac_home" / "Library" / "Application Support" / "Craft2Exile" / "config.json"

    # 4. Simulated Linux (XDG_CONFIG_HOME)
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    linux_path = get_os_user_config_path()
    assert linux_path == tmp_path / "xdg" / "craft2exile" / "config.json"

    # 5. Save, load, masked public dict, and preserve existing key on model-only edit
    cfg_file = tmp_path / "user_cfg" / "config.json"
    monkeypatch.setenv("CRAFT2EXILE_USER_CONFIG_PATH", str(cfg_file))
    monkeypatch.delenv("CRAFT2EXILE_LLM_BASE_URL", raising=False)
    monkeypatch.delenv("CRAFT2EXILE_LLM_MODEL", raising=False)
    monkeypatch.delenv("CRAFT2EXILE_LLM_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    dummy_secret = "testkey-synthetic-not-secret-0000abcd"
    saved = LLMConfig.save_to_user_config(
        base_url="https://example.invalid/v1",
        model="test/model-v1",
        api_key=dummy_secret,
    )
    assert saved == cfg_file
    assert cfg_file.is_file()

    # Edit model & base_url with "***" and None -> must preserve dummy_secret
    LLMConfig.save_to_user_config(
        base_url="https://example.invalid/v2",
        model="test/model-v2",
        api_key="***",
    )
    LLMConfig.save_to_user_config(
        base_url="https://example.invalid/v3",
        model="test/model-v3",
        api_key=None,
    )

    loaded = LLMConfig.from_env(env_file=tmp_path / "nonexistent.env")
    assert loaded.base_url == "https://example.invalid/v3"
    assert loaded.model == "test/model-v3"
    assert loaded.api_key == dummy_secret

    pub = loaded.to_public_dict()
    assert pub["has_api_key"] is True
    assert pub["api_key_masked"] == "sk-...abcd"
    assert dummy_secret not in json.dumps(pub)
    assert dummy_secret not in repr(loaded)
