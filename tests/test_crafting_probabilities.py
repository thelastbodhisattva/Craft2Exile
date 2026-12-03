"""50,000-trial Monte Carlo verification and Patch 0.5.5 rule tests for Craft2Exile's crafting solver."""

from __future__ import annotations

import math
import pytest

from craft2exile.crafting import (
    CraftingProbabilitySolver,
    exact_without_replacement_hit_prob,
    simulate_crafting_step,
)
from craft2exile.ingest import Craft2ExileDB
from craft2exile.schemas import ItemSpec, ModSelection


@pytest.fixture(scope="module")
def db() -> Craft2ExileDB:
    instance = Craft2ExileDB()
    yield instance
    instance.close()


@pytest.fixture(scope="module")
def solver(db: Craft2ExileDB) -> CraftingProbabilitySolver:
    return CraftingProbabilitySolver(db)


def _sample_rare_crafts() -> list[ItemSpec]:
    """Four canonical PoE 2 Patch 0.5.5 Rare crafts across Warstaff, Body Armour, Ring, Amulet."""
    return [
        # 1. Quarterstaff (Warstaff): Essence opener + high-ilvl slams + low-req_level suffix
        ItemSpec(
            slot="Weapon 1",
            rarity="RARE",
            name="Tempest Pillar",
            base_name="Bolting Quarterstaff",
            item_level=82,
            quality=20,
            prefixes=[
                ModSelection(mod_id="LocalAddedPhysicalDamageTwoHand7"),  # Greater Essence of Abrasion
                ModSelection(mod_id="LocalIncreasedPhysicalDamagePercent8"),  # req_level=82
                ModSelection(mod_id="LocalAddedColdDamageTwoHand10"),  # req_level=81
            ],
            suffixes=[
                ModSelection(mod_id="GlobalMeleeSkillGemLevelTwoHand5"),  # req_level=81
                ModSelection(mod_id="LocalIncreasedAttackSpeed8"),  # req_level=77
            ],
        ),
        # 2. Body Armour: Verisium-eligible Altar Robe with all-high req_level affixes (Whittling-safe)
        ItemSpec(
            slot="Body Armour",
            rarity="RARE",
            name="Aegis Shroud",
            base_name="Altar Robe",
            item_level=82,
            quality=20,
            prefixes=[
                ModSelection(mod_id="IncreasedLife13"),  # req_level=80
                ModSelection(mod_id="LocalIncreasedEnergyShield11"),  # req_level=79
                ModSelection(mod_id="IncreasedSpirit8"),  # req_level=78
            ],
            suffixes=[
                ModSelection(mod_id="FireResist8"),  # req_level=82
                ModSelection(mod_id="ColdResist8"),  # req_level=82
            ],
        ),
        # 3. Ring: multiple Essence-eligible mods to test single-crafted-slot enforcement
        ItemSpec(
            slot="Ring 1",
            rarity="RARE",
            name="Storm Loop",
            base_name="Biostatic Ring",
            item_level=82,
            quality=20,
            prefixes=[
                ModSelection(mod_id="SpellDamageRing8"),  # req_level=82
                ModSelection(mod_id="ArcaneSurgeEffect4"),  # req_level=79
            ],
            suffixes=[
                ModSelection(mod_id="FireResist6"),  # Matches Greater Essence of Insulation
                ModSelection(mod_id="ColdResist6"),  # Matches Greater Essence of Thawing (must NOT schedule 2nd essence!)
                ModSelection(mod_id="LightningResist8"),  # req_level=82
            ],
        ),
        # 4. Amulet: Liquid Emotion Instillation + low-req_level mod (Whittling vulnerability test)
        ItemSpec(
            slot="Amulet",
            rarity="RARE",
            name="Astral Talisman",
            base_name="Absent Amulet",
            item_level=82,
            quality=20,
            prefixes=[
                ModSelection(mod_id="IncreasedMana13"),  # req_level=82
                ModSelection(mod_id="IncreasedEnergyShield10"),  # req_level=80
            ],
            suffixes=[
                ModSelection(mod_id="AllAttributes9_"),  # req_level=82
                ModSelection(mod_id="Dexterity1"),  # req_level=1 -> vulnerable to Omen of Whittling!
            ],
        ),
    ]


def test_monte_carlo_50k_matches_analytical_probabilities(
    db: Craft2ExileDB, solver: CraftingProbabilitySolver
):
    """Verify every probabilistic step across 4 Rare crafts matches 50,000-trial MC within <= 0.005."""
    crafts = _sample_rare_crafts()
    max_abs_err = 0.0
    checked_steps = 0

    for idx, item in enumerate(crafts):
        plan = solver.plan_item(item, include_desecration_step=(idx == 0))
        assert plan is not None
        assert len(plan.steps) > 0

        # Replay excluded_groups along the exact sequence of steps
        excluded_groups: set[str] = set()
        for step in plan.steps:
            # Verify P90 and expected attempts formulas
            assert step.expected_attempts >= 1.0
            assert step.p90_attempts >= 1
            if step.success_prob < 1.0:
                expected_p90 = max(1, math.ceil(math.log(0.10) / math.log(1.0 - step.success_prob)))
                assert step.p90_attempts == expected_p90

            if step.phase == "opener_essence":
                assert step.success_prob == 1.0
                if step.target_mod_id:
                    m = db.get_mod(step.target_mod_id)
                    if m and m.get("mod_group"):
                        excluded_groups.add(m["mod_group"])
            elif step.phase == "fracture_lock":
                # 1-in-4 uniform lock
                frac_pool = [(f"mod_{k}", f"grp_{k}", 1) for k in range(4)]
                mc_p = simulate_crafting_step(
                    frac_pool, {"mod_0"}, n_trials=50_000, draws_without_replacement=1, seed=100 + idx
                )
                err = abs(step.success_prob - mc_p)
                max_abs_err = max(max_abs_err, err)
                checked_steps += 1
                assert err <= 0.005, f"Fracture MC mismatch: analytical={step.success_prob}, mc={mc_p}"
            elif step.phase in ("omen_exalt", "omen_whittle_chaos", "omen_erasure_chaos"):
                assert step.target_mod_id is not None
                tmod = db.get_mod(step.target_mod_id)
                assert tmod is not None
                side = tmod["mod_type"]
                assert side in ("Prefix", "Suffix")

                if "Perfect Exalted Orb" in step.currencies_used:
                    min_lvl = 50
                elif "Greater Exalted Orb" in step.currencies_used:
                    min_lvl = 35
                else:
                    min_lvl = 1

                pool = db.get_legal_mod_pool(
                    base_name=item.base_name,
                    affix_side=side,
                    item_level=item.item_level,
                    min_mod_level=min_lvl,
                    excluded_groups=excluded_groups,
                )
                pool_weights = [(m["id"], m["mod_group"], int(m["weight"])) for m in pool]
                mc_p = simulate_crafting_step(
                    pool_weights,
                    {step.target_mod_id},
                    n_trials=50_000,
                    draws_without_replacement=1,
                    seed=1000 + idx * 100 + step.step_num,
                )
                err = abs(step.success_prob - mc_p)
                max_abs_err = max(max_abs_err, err)
                checked_steps += 1
                assert err <= 0.005, (
                    f"{item.base_name} step {step.step_num} ({step.target_mod_id}): "
                    f"analytical={step.success_prob:.6f}, mc={mc_p:.6f}, err={err:.6f}"
                )
                if tmod.get("mod_group"):
                    excluded_groups.add(tmod["mod_group"])
            elif step.phase == "desecration_reveal":
                assert step.target_mod_id is not None
                desec_pool = db.get_desecration_mods(
                    base_name=item.base_name,
                    item_level=item.item_level,
                    excluded_groups=excluded_groups,
                ) or db.get_desecration_mods(
                    base_name=None,
                    item_level=item.item_level,
                    excluded_groups=excluded_groups,
                )
                pool_weights = [(m["id"], m["mod_group"], int(m["weight"])) for m in desec_pool]
                mc_p = simulate_crafting_step(
                    pool_weights,
                    {step.target_mod_id},
                    n_trials=50_000,
                    draws_without_replacement=3,
                    seed=5555 + idx,
                )
                err = abs(step.success_prob - mc_p)
                max_abs_err = max(max_abs_err, err)
                checked_steps += 1
                assert err <= 0.005, (
                    f"Desecration 3-choice MC mismatch: analytical={step.success_prob:.6f}, "
                    f"mc={mc_p:.6f}, err={err:.6f}"
                )

    assert checked_steps >= 15
    assert max_abs_err <= 0.005


def test_patch_055_single_crafted_slot_rule(solver: CraftingProbabilitySolver):
    """Patch 0.5 single crafted-modifier-slot rule prevents scheduling >1 Essence/Alloy."""
    ring = _sample_rare_crafts()[2]  # Has both FireResist6 & ColdResist6 (both match Greater Essences)
    plan = solver.plan_item(ring)
    assert plan is not None
    assert plan.crafted_slot_used is True
    essence_steps = [
        s for s in plan.steps if s.phase in ("opener_essence", "perfect_essence_crystallise")
    ]
    assert len(essence_steps) == 1, f"Expected strictly 1 Essence step, got {len(essence_steps)}"


def test_omen_of_whittling_req_level_vulnerability(solver: CraftingProbabilitySolver):
    """Verify Omen of Whittling detects low req_level vulnerability vs high-req_level safe items."""
    # Amulet has Dexterity1 (req_level=1) alongside req_level=82 mods -> vulnerable!
    amulet = _sample_rare_crafts()[3]
    amulet_plan = solver.plan_item(amulet)
    assert amulet_plan is not None
    assert amulet_plan.whittling_lowest_req_level == 1
    assert amulet_plan.whittling_warning is not None
    assert "req_level" in amulet_plan.whittling_warning
    assert "accidentally delete" in amulet_plan.whittling_warning
    # Must fall back to Sinistral/Dextral Erasure instead of Omen of Whittling
    assert any(s.phase == "omen_erasure_chaos" for s in amulet_plan.steps)
    assert not any(s.phase == "omen_whittle_chaos" for s in amulet_plan.steps)

    # Body Armour has all target mods >= req_level 78 (wait: Greater Essence opener may match Life/Res)
    # Construct a pure high-req_level craft with equal max req_level=82 across all mods -> safe!
    safe_body = ItemSpec(
        slot="Body Armour",
        rarity="RARE",
        name="Pinnacle Robe",
        base_name="Altar Robe",
        item_level=82,
        prefixes=[
            ModSelection(mod_id="IncreasedLife13"),  # req_level=80
            ModSelection(mod_id="LocalIncreasedEnergyShield11"),  # req_level=79
        ],
        suffixes=[
            ModSelection(mod_id="FireResist8"),  # req_level=82
            ModSelection(mod_id="ColdResist8"),  # req_level=82
        ],
    )
    safe_plan = solver.plan_item(safe_body)
    assert safe_plan is not None
    assert safe_plan.whittling_lowest_req_level == 79
    assert safe_plan.whittling_warning is not None
    assert "req_level" in safe_plan.whittling_warning


def test_greater_and_perfect_exalted_orb_strictly_increase_probability(
    db: Craft2ExileDB, solver: CraftingProbabilitySolver
):
    """Greater (min_lvl=35) and Perfect (min_lvl=50) Exalted Orbs strictly raise hit prob on high-ilvl mods."""
    base_name = "Bolting Quarterstaff"
    target_id = "LocalIncreasedPhysicalDamagePercent8"  # req_level=82
    p1 = db.get_legal_mod_pool(base_name, "Prefix", 82, min_mod_level=1)
    p35 = db.get_legal_mod_pool(base_name, "Prefix", 82, min_mod_level=35)
    p50 = db.get_legal_mod_pool(base_name, "Prefix", 82, min_mod_level=50)

    prob1 = sum(m["weight"] for m in p1 if m["id"] == target_id) / sum(m["weight"] for m in p1)
    prob35 = sum(m["weight"] for m in p35 if m["id"] == target_id) / sum(m["weight"] for m in p35)
    prob50 = sum(m["weight"] for m in p50 if m["id"] == target_id) / sum(m["weight"] for m in p50)

    assert prob50 > prob35 > prob1, f"Expected prob50 ({prob50}) > prob35 ({prob35}) > prob1 ({prob1})"

    # Verify solver automatically chooses Perfect Exalted Orb for this mod
    qstaff = _sample_rare_crafts()[0]
    plan = solver.plan_item(qstaff)
    assert plan is not None
    phys_step = next(
        s for s in plan.steps if s.phase == "omen_exalt" and s.target_mod_id == target_id
    )
    assert "Perfect Exalted Orb" in phys_step.currencies_used
    assert phys_step.omen_used == "Omen of Sinistral Exaltation"


def test_active_vs_obsolete_omens_and_endgame_finishes(
    db: Craft2ExileDB, solver: CraftingProbabilitySolver
):
    """Verify Patch 0.5.5 active/obsolete Omen separation and Verisium/Emotion/Rune finishes."""
    all_omens = db.get_crafting_omens(active_only=False)
    active_ids = {o["id"] for o in all_omens if o["is_active_055"] == 1}
    obsolete_ids = {o["id"] for o in all_omens if o["is_active_055"] == 0}

    assert "omen_sinistral_exaltation" in active_ids
    assert "omen_whittling" in active_ids
    assert "omen_light" in active_ids
    assert "omen_homogenising_exaltation" in obsolete_ids
    assert "omen_sinistral_alchemy" in obsolete_ids
    assert "omen_greater_annulment" in obsolete_ids

    obsolete_names = {o["name"] for o in all_omens if o["is_active_055"] == 0}
    for item in _sample_rare_crafts():
        plan = solver.plan_item(item)
        assert plan is not None
        for step in plan.steps:
            assert step.omen_used not in obsolete_names

    # Body Armour Verisium + Runes
    body_plan = solver.plan_item(_sample_rare_crafts()[1])
    assert body_plan is not None
    assert body_plan.verisium_option is not None
    assert "Altar Robe" in body_plan.verisium_option
    assert len(body_plan.recommended_runes) > 0

    # Amulet Liquid Emotion Instillation
    amulet_plan = solver.plan_item(_sample_rare_crafts()[3])
    assert amulet_plan is not None
    assert amulet_plan.emotion_instill_option is not None
    assert "Instill Amulet" in amulet_plan.emotion_instill_option


def test_unequal_weight_without_replacement_exact_vs_mc():
    """Verify exact 3-choice without-replacement math even on synthetic unequal integer weights."""
    pool = [
        ("target_a", "g1", 250),
        ("target_b", "g2", 150),
        ("junk_1", "g3", 1000),
        ("junk_2", "g4", 1000),
        ("junk_3", "g5", 500),
        ("junk_4", "g6", 500),
        ("junk_5", "g7", 200),
    ]
    exact_p = exact_without_replacement_hit_prob(pool, {"target_a", "target_b"}, draws_without_replacement=3)
    mc_p = simulate_crafting_step(
        pool, {"target_a", "target_b"}, n_trials=50_000, draws_without_replacement=3, seed=777
    )
    assert abs(exact_p - mc_p) <= 0.005, f"Unequal weight 3-draw mismatch: exact={exact_p}, mc={mc_p}"
