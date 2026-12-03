"""Offensive/defensive conflict auditor driven by real headless PoB2 ablation deltas."""

from __future__ import annotations

from craft2exile.schemas import AblationDelta, BuildSpec, ConflictAudit, PobEvalResult


def build_conflict_audit(
    spec: BuildSpec,
    eval_result: PobEvalResult,
    ablations: list[AblationDelta],
) -> ConflictAudit:
    """Synthesize verified synergies, offensive/defensive conflicts, and bottlenecks from PoB2 output."""
    synergies: list[str] = []
    conflicts: list[str] = []
    bottlenecks: list[str] = []

    # 1. Surface top measured synergies from real PoB2 single-slot ablations
    sorted_dps = sorted(ablations, key=lambda a: a.dps_delta_pct)
    for ab in sorted_dps[:3]:
        if ab.dps_delta_pct <= -3.0:
            synergies.append(
                f"Removing {ab.target_type.replace('_', ' ')} '{ab.target_name}' drops pinnacle DPS by "
                f"{abs(ab.dps_delta_pct):.1f}% (EHP delta {ab.ehp_delta_pct:+.1f}%)."
            )

    sorted_ehp = sorted(ablations, key=lambda a: a.ehp_delta_pct)
    for ab in sorted_ehp[:2]:
        if ab.ehp_delta_pct <= -4.0:
            synergies.append(
                f"Defensive anchor '{ab.target_name}' contributes {abs(ab.ehp_delta_pct):.1f}% "
                f"of pinnacle EHP (Life {ab.life_delta:+.0f}, ES {ab.es_delta:+.0f})."
            )

    # Flag dead / low-impact components measured by engine ablation
    for ab in ablations:
        if abs(ab.dps_delta_pct) < 0.5 and abs(ab.ehp_delta_pct) < 0.5:
            conflicts.append(
                f"Zero-impact slot detected: '{ab.target_name}' ({ab.target_type}) shows "
                f"{ab.dps_delta_pct:+.2f}% DPS and {ab.ehp_delta_pct:+.2f}% EHP delta in PoB2."
            )

    # 2. Resistance & suffix pressure audit
    elem_res = {
        "Fire": eval_result.fire_res,
        "Cold": eval_result.cold_res,
        "Lightning": eval_result.lightning_res,
    }
    uncapped = [f"{k} ({v:.0f}%)" for k, v in elem_res.items() if v < 75.0]
    if uncapped:
        conflicts.append(
            f"Suffix pressure: elemental resistances below 75% cap ({', '.join(uncapped)}) "
            "compete with attribute/crit suffixes on rings, belt, and armour."
        )
        bottlenecks.append("Elemental resistance cap")

    if eval_result.chaos_res < 30.0:
        conflicts.append(
            f"Chaos mitigation gap: Chaos Resistance is {eval_result.chaos_res:.0f}% "
            f"(Chaos max hit {eval_result.chaos_max_hit:,.0f})."
        )
        bottlenecks.append("Chaos resistance / Chaos max hit")

    # 3. Spirit reservation margin audit
    if eval_result.spirit_total > 0:
        slack = eval_result.spirit_unreserved
        if slack < 30.0:
            conflicts.append(
                f"Tight Spirit budget: only {slack:.0f} of {eval_result.spirit_total:.0f} Spirit unreserved, "
                "limiting additional persistent buffs or meta-gem triggers."
            )
            bottlenecks.append("Spirit reservation ceiling")

    # 4. Attribute head-room audit (especially relevant for stat-stacking & Gemling Legionnaire)
    margins = {
        "STR": eval_result.str_total - eval_result.str_req,
        "DEX": eval_result.dex_total - eval_result.dex_req,
        "INT": eval_result.int_total - eval_result.int_req,
    }
    tight_attrs = [f"{k} (+{v:.0f} margin)" for k, v in margins.items() if v < 15.0]
    if tight_attrs:
        conflicts.append(
            f"Tight attribute requirements ({', '.join(tight_attrs)}): gear swaps can disable gems or equipment."
        )
        bottlenecks.append("Attribute requirement headroom")

    # 5. Offence vs Defence balance audit (pinnacle max-hit check)
    if eval_result.phys_max_hit < 6000.0:
        conflicts.append(
            f"Physical max-hit vulnerability ({eval_result.phys_max_hit:,.0f} under pinnacle boss hits) "
            f"compared to Life+ES pool ({eval_result.life + eval_result.energy_shield:,.0f})."
        )
        bottlenecks.append("Physical max hit mitigation")

    if not synergies:
        synergies.append(
            f"Verified pinnacle-boss baseline: {eval_result.combined_dps:,.1f} Combined DPS, "
            f"{eval_result.total_ehp:,.0f} Total EHP, {eval_result.spirit_unreserved:.0f} unreserved Spirit."
        )
    if not conflicts:
        conflicts.append(
            "No hard resource deficit detected under clean pinnacle-boss config; main trade-off is "
            "scaling ceiling vs. rare affix accessibility."
        )

    return ConflictAudit(
        synergies=synergies,
        conflicts=conflicts,
        bottlenecks=bottlenecks,
        ablations=ablations,
    )
