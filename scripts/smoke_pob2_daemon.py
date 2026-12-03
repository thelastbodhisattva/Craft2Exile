"""Standalone smoke test for Craft2Exile's persistent PoB2 LuaJIT daemon.

Builds a real PoE 2 Mercenary (Gemling Legionnaire) Quarterstaff BuildSpec,
evaluates it in headless PathOfBuilding-PoE2 (tree 0_5), verifies non-zero
DPS/Life/Spirit/Attributes, round-trips the deflate+base64 build code with
0.0% stat drift, and runs real engine-measured ablations.
"""

from __future__ import annotations

import asyncio
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from craft2exile.pob import Pob2Client, decode_pob_code
from craft2exile.schemas import (
    AtlasProfile,
    BuildSpec,
    GemGroupSpec,
    GemSelection,
    ItemSpec,
    ModSelection,
    PassiveAllocation,
)


def make_mercenary_quarterstaff_spec() -> BuildSpec:
    return BuildSpec(
        build_id="smoke-merc-gemling-qstaff-001",
        title="Gemling Ice Strike Quarterstaff",
        patch_version="0_5",
        archetype_summary="Mercenary Gemling Legionnaire cold Quarterstaff melee build.",
        level=90,
        passives=PassiveAllocation(
            class_name="Mercenary",
            ascendancy_name="Gemling Legionnaire",
            node_ids=[
                59779,  # Armour and Evasion
                59915,  # Projectile Damage
                11311,  # Armour and Evasion
                42350,  # Attribute
                97,     # Attack Speed
                7741,   # Attribute
                38057,  # Armour and Evasion
                52442,  # Attack Speed
                14254,  # Attack Speed
            ],
            ascendancy_node_ids=[
                34882,  # Skill Gem Quality
                11641,  # Essence of Virtue
                1442,   # Attributes
                53108,  # Adaptive Capability
            ],
        ),
        items=[
            ItemSpec(
                slot="Weapon 1",
                rarity="RARE",
                name="Tempest Pillar",
                base_name="Gothic Quarterstaff",
                item_level=82,
                quality=20,
                prefixes=[
                    ModSelection(
                        mod_id="local_phys_pct",
                        rendered_text="140% increased Physical Damage",
                    ),
                    ModSelection(
                        mod_id="local_flat_cold",
                        rendered_text="Adds 45 to 85 Cold Damage",
                    ),
                ],
                suffixes=[
                    ModSelection(
                        mod_id="local_attack_speed",
                        rendered_text="22% increased Attack Speed",
                    ),
                    ModSelection(
                        mod_id="local_crit_chance",
                        rendered_text="+3.5% to Critical Hit Chance",
                    ),
                ],
            ),
            ItemSpec(
                slot="Amulet",
                rarity="RARE",
                name="Vortex Heart",
                base_name="Solar Amulet",
                item_level=82,
                quality=0,
                implicits=["+15 to Spirit"],
                prefixes=[
                    ModSelection(
                        mod_id="flat_life",
                        rendered_text="+95 to maximum Life",
                    ),
                    ModSelection(
                        mod_id="flat_spirit",
                        rendered_text="+35 to Spirit",
                    ),
                ],
                suffixes=[
                    ModSelection(
                        mod_id="all_attributes",
                        rendered_text="+20 to all Attributes",
                    ),
                    ModSelection(
                        mod_id="fire_res",
                        rendered_text="+35% to Fire Resistance",
                    ),
                ],
            ),
        ],
        gem_groups=[
            GemGroupSpec(
                label="Main Skill",
                active_gem=GemSelection(
                    gem_id="Metadata/Items/Gems/SkillGemIceStrike",
                    name="Ice Strike",
                    kind="skill",
                    level=20,
                    quality=20,
                ),
                supports=[
                    GemSelection(
                        gem_id="Metadata/Items/Gems/SupportGemMartialTempoTwo",
                        name="Rapid Attacks II",
                        kind="support",
                        level=20,
                        quality=0,
                    ),
                    GemSelection(
                        gem_id="Metadata/Items/Gems/SupportGemPrimalArmamentTwo",
                        name="Elemental Armament II",
                        kind="support",
                        level=20,
                        quality=0,
                    ),
                    GemSelection(
                        gem_id="Metadata/Items/Gems/SupportGemCloseCombatTwo",
                        name="Close Combat II",
                        kind="support",
                        level=20,
                        quality=0,
                    ),
                ],
            ),
            GemGroupSpec(
                label="Spirit Buff",
                active_gem=GemSelection(
                    gem_id="Metadata/Items/Gems/SkillGemHeraldOfIce",
                    name="Herald of Ice",
                    kind="spirit",
                    level=20,
                    quality=20,
                ),
                supports=[],
            ),
        ],
        main_socket_group=1,
        atlas_profile=AtlasProfile(
            strategy_name="Breach & Boss Rush",
            rationale="High melee cold burst with Herald of Ice clear.",
        ),
        config_profile="pinnacle_boss_clean",
    )


def main() -> None:
    spec = make_mercenary_quarterstaff_spec()

    t0 = time.perf_counter()
    with Pob2Client() as client:
        boot_ms = (time.perf_counter() - t0) * 1000.0
        ping = client.ping()
        print(f"[PING] {ping} (boot={boot_ms:.1f} ms)")
        assert ping["ready"] is True
        assert ping["latestTreeVersion"] == "0_5"

        # 1. Evaluate build and round-trip verify
        t1 = time.perf_counter()
        eval1, eval2, drift_pct = client.round_trip_verify(spec)
        rt_ms = (time.perf_counter() - t1) * 1000.0

        # Verify unmet_requirements reporting from eval_xml_raw
        raw_res = client.evaluate_xml_raw(decode_pob_code(eval1.pob_code), name=spec.title)
        unmet = raw_res.get("unmet_requirements", [])
        allocated_nodes = raw_res.get("allocated_nodes", 0)
        print(f"[META] allocated_nodes={allocated_nodes} | unmet_requirements={unmet}")
        assert allocated_nodes >= 13, f"Expected >=13 allocated nodes, got {allocated_nodes}"
        assert any("Dexterity" in w for w in unmet), f"Expected Dexterity warning in {unmet}"

        print(
            f"[EVAL] CombinedDPS={eval1.combined_dps:.2f} | TotalDPS={eval1.total_dps:.2f} | "
            f"AvgDmg={eval1.average_damage:.2f} | Speed={eval1.speed:.2f} | "
            f"Crit={eval1.crit_chance:.2f}% / {eval1.crit_multiplier:.2f}x"
        )
        print(
            f"[DEF]  Life={eval1.life:.1f} | ES={eval1.energy_shield:.1f} | "
            f"Mana={eval1.mana:.1f} | EHP={eval1.total_ehp:.1f} | "
            f"Spirit={eval1.spirit_total:.1f} (unreserved={eval1.spirit_unreserved:.1f})"
        )
        print(
            f"[ATTR] Str={eval1.str_total:.0f}/{eval1.str_req:.0f} | "
            f"Dex={eval1.dex_total:.0f}/{eval1.dex_req:.0f} | "
            f"Int={eval1.int_total:.0f}/{eval1.int_req:.0f}"
        )
        print(
            f"[RT]   code_len={len(eval1.pob_code)} | max_stat_drift_pct={drift_pct:.6f}% "
            f"(2 evals + codec in {rt_ms:.1f} ms)"
        )

        # Assertions on real non-zero PoE 2 stats
        assert eval1.combined_dps > 0, f"Expected non-zero CombinedDPS, got {eval1.combined_dps}"
        assert eval1.life > 0, f"Expected non-zero Life, got {eval1.life}"
        assert eval1.spirit_total > 0, f"Expected non-zero Spirit, got {eval1.spirit_total}"
        assert eval1.str_total > 0 and eval1.dex_total > 0 and eval1.int_total > 0
        assert len(eval1.pob_code) > 50
        decoded = decode_pob_code(eval1.pob_code)
        assert "<PathOfBuilding2>" in decoded
        assert drift_pct == 0.0, f"Expected 0.0% round-trip drift, got {drift_pct}%"

        # 2. Run ablations in the same warm LuaJIT daemon
        t2 = time.perf_counter()
        ablations = client.run_ablations(
            spec,
            passive_node_names={
                52442: "Attack Speed (52442)",
                14254: "Attack Speed (14254)",
                11641: "Essence of Virtue",
                53108: "Adaptive Capability",
            },
            max_passive_ablations=4,
        )
        abl_ms = (time.perf_counter() - t2) * 1000.0
        print(f"[ABLATIONS] {len(ablations)} variants evaluated in {abl_ms:.1f} ms:")
        for d in ablations:
            print(
                f"  - [{d.target_type}] {d.target_name}: "
                f"DPS={d.dps_delta_pct:+.2f}%, EHP={d.ehp_delta_pct:+.2f}%, "
                f"Life={d.life_delta:+.1f}, Spirit={d.spirit_delta:+.1f}"
            )
        assert len(ablations) >= 3
        assert any(abs(d.dps_delta_pct) > 1.0 for d in ablations), (
            "Expected at least one ablation with >1% DPS delta"
        )

    print("SMOKE TEST PASSED!")


if __name__ == "__main__":
    main()
