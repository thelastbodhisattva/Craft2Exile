"""External verification benchmark and adversarial legality test suite for Craft2Exile.

Gates every build on:
- Zero disconnected passive nodes, Ascendancy cap <= 8, Weapon Set split legality, Atlas isolation
- Zero illegal affixes, ilvl violations, >3 prefix/suffix caps, or ModGroup collisions
- Zero unsatisfied STR/DEX/INT, weapon-type, Spirit, or Lineage Support copy-limit rules
- Zero PoE 1 mechanic leakage
- 100% clean round-trip PathOfBuilding-PoE2 import with 0.0% numerical stat drift
- Scenario 2 Pareto branching producing measurably distinct verified builds
"""

from __future__ import annotations

import copy
from pathlib import Path
import pytest

from craft2exile.ingest.db import Craft2ExileDB
from craft2exile.ingest.manifest import check_manifest
from craft2exile.planner.exporter import export_verified_build
from craft2exile.planner.planner import Craft2ExilePlanner
from craft2exile.pob.client import Pob2Client
from craft2exile.schemas import GemGroupSpec, ModSelection, PobEvalResult, RejectionCritique
from craft2exile.solver.validator import validate_build


BENCHMARK_CASES = [
    ("mercenary_stat_stack_qstaff", "Mercenary stat-stacking with Quarterstaff", "too_squishy"),
    ("monk_weapon_swap_qstaff", "Monk dual weapon swap Quarterstaff lightning build", "different_ascendancy"),
    ("witch_spirit_meta_caster", "Witch Spirit-heavy persistent buff spellcaster", "different_skill"),
    ("mercenary_lineage_bossing", "Mercenary Quarterstaff Lineage Support bossing build", "too_expensive_gear"),
]


@pytest.fixture(scope="module")
def planner_env():
    with Craft2ExileDB() as db, Pob2Client() as pob:
        yield db, pob, Craft2ExilePlanner(db, pob)


def test_patch_manifest_watcher_reports_current_patch():
    status = check_manifest(offline=True)
    assert status.db_exists is True
    assert status.db_meta["tree_version"] == "0_5"
    assert status.db_meta["patch_version"]
    assert status.needs_rebuild is False


@pytest.mark.parametrize("case_id,prompt,reject_reason", BENCHMARK_CASES)
def test_benchmark_prompt_and_scenario2_branching(planner_env, tmp_path: Path, case_id: str, prompt: str, reject_reason: str):
    _, _, planner = planner_env

    # Scenario 1: primary recommendation + round-trip PoB2 verification + export
    primary = planner.recommend(prompt)
    assert primary.passed_verification, f"{case_id} primary violations: {primary.violations}"
    assert primary.max_stat_drift_pct == 0.0, f"{case_id} drift={primary.max_stat_drift_pct}"
    assert primary.eval_result.combined_dps > 0.0
    assert primary.eval_result.life > 0.0
    assert primary.eval_result.spirit_unreserved >= 0.0
    assert len(primary.conflict_audit.ablations) > 0
    assert len(primary.spec.atlas_profile.atlas_node_ids) > 0

    exported = export_verified_build(primary, tmp_path / case_id)
    assert Path(exported["pob_code_path"]).read_text(encoding="utf-8").strip() == primary.eval_result.pob_code
    assert Path(exported["json_report_path"]).exists()
    assert Path(exported["markdown_sheet_path"]).exists()

    # Scenario 2: rejection -> Pareto distinct alternative passing 100% of checks
    alt = planner.branch_alternative(
        prompt, primary, RejectionCritique(reason_code=reject_reason)  # type: ignore[arg-type]
    )
    assert alt.passed_verification, f"{case_id} Scenario 2 violations: {alt.violations}"
    assert alt.max_stat_drift_pct == 0.0
    assert alt.eval_result.combined_dps > 0.0
    assert alt.eval_result.spirit_unreserved >= 0.0

    # Verify measurable distinctness from rejected build
    primary_skill = primary.spec.gem_groups[0].active_gem.name
    alt_skill = alt.spec.gem_groups[0].active_gem.name
    primary_asc = primary.spec.passives.ascendancy_name
    alt_asc = alt.spec.passives.ascendancy_name
    primary_uniques = {i.name for i in primary.spec.items if i.rarity == "UNIQUE"}
    alt_uniques = {i.name for i in alt.spec.items if i.rarity == "UNIQUE"}
    assert (
        alt_skill != primary_skill
        or alt_asc != primary_asc
        or alt_uniques != primary_uniques
    ), f"{case_id}: Scenario 2 failed to branch to a distinct build vector"


def test_adversarial_negative_legality_gates(planner_env):
    db, _, planner = planner_env
    base_report = planner.recommend("Mercenary Quarterstaff Lineage Support bossing build")
    assert base_report.passed_verification

    # 1. Disconnected / orphan passive node
    bad_tree = copy.deepcopy(base_report.spec)
    # Pick a valid node far from Mercenary start (e.g. Witch start neighbor not in allocated)
    far_nodes = [
        nid
        for nid, nd in planner.passive_nodes.items()
        if not nd.get("ascendancy_name")
        and nd.get("node_type") == "Notable"
        and nid not in set(bad_tree.passives.node_ids)
    ]
    bad_tree.passives.node_ids.append(far_nodes[0])
    v_tree = validate_build(bad_tree, db, planner.tree_solver)
    assert any(v.category == "passive_tree" for v in v_tree), "Failed to reject orphan passive node"

    # 2. Atlas node mixed into character passives
    bad_atlas = copy.deepcopy(base_report.spec)
    bad_atlas.atlas_profile.atlas_node_ids.append(bad_atlas.passives.node_ids[0])
    v_atlas = validate_build(bad_atlas, db, planner.tree_solver)
    assert any(v.category == "passive_tree" for v in v_atlas), "Failed to reject Atlas/character overlap"

    # 3. Rare item with 4 prefixes (>3 cap)
    bad_prefix = copy.deepcopy(base_report.spec)
    rare_item = next(i for i in bad_prefix.items if i.rarity == "RARE" and len(i.prefixes) >= 1)
    rare_item.prefixes = [rare_item.prefixes[0]] * 4
    v_pref = validate_build(bad_prefix, db, planner.tree_solver)
    assert any(v.category == "item_affix" for v in v_pref), "Failed to reject >3 Rare prefixes"
    assert any(v.category == "mod_group" for v in v_pref), "Failed to reject ModGroup collision"

    # 4. Duplicate Lineage Support across two skills without Solus Ipse
    bad_lineage = copy.deepcopy(base_report.spec)
    lin_sup = next(s for s in bad_lineage.gem_groups[0].supports if s.kind == "lineage_support")
    extra_grp = copy.deepcopy(bad_lineage.gem_groups[0])
    extra_grp.label = "Second Skill With Duplicate Lineage"
    extra_grp.supports = [copy.deepcopy(lin_sup)]
    bad_lineage.gem_groups.append(extra_grp)
    v_lin = validate_build(bad_lineage, db, planner.tree_solver)
    assert any(v.category == "lineage_limit" for v in v_lin), "Failed to reject duplicate Lineage Support"

    # 5. Negative unreserved Spirit & unsatisfied STR requirement
    bad_eval = base_report.eval_result.model_copy(
        update={"spirit_unreserved": -30.0, "str_total": 50.0, "str_req": 180.0}
    )
    v_res = validate_build(base_report.spec, db, planner.tree_solver, eval_result=bad_eval)
    assert any(v.category == "spirit_budget" for v in v_res), "Failed to reject negative Spirit"
    assert any(v.category == "attributes" for v in v_res), "Failed to reject unsatisfied STR"

    # 6. PoE 1 mechanic leakage
    bad_poe1 = copy.deepcopy(base_report.spec)
    bad_poe1.archetype_summary += " Craft with Orb of Scouring on the Crafting Bench and a 6-link body armour."
    v_poe1 = validate_build(bad_poe1, db, planner.tree_solver)
    assert len([v for v in v_poe1 if v.category == "poe1_leakage"]) >= 3, "Failed to catch PoE 1 leakage"
